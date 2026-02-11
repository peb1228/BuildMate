# app/services/recommend_service.py
from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple
import time

from app.services.filters import apply_constraints
from app.services.scorer.select import score_topk_candidates
from app.services.scorer import score_build
from app.services.rules_engine.rules_builtin import (
    rule_cpu_mb, rule_ram_mb, rule_gpu_mb,
    rule_gpu_case, rule_cooler_case, rule_mb_case, rule_psu_power,
)

from app.services.utils.common import (
    safe_price,
    min_price,
    get,
    case_limit_from_slots,
    budget_from_slots,
)

from app.services.utils.hdd import should_include_hdd
from app.services.utils.band_caps import apply_band_caps_to_candidates

from app.services.repo_file import FileCatalogRepo
from app.services.budget import (
    BudgetBand,
    adjust_purpose_for_budget,
    find_budget_band,
)

# ---------- 유틸 ----------

def _price_breakdown_for_build(build: Dict[str, dict]) -> Dict[str, Any]:
    KRW = "KRW"
    items = []
    subtotal = 0
    for category, comp in build.items():
        name = (comp.get("name") if isinstance(comp, dict) else str(comp)) or "UNKNOWN"
        price = safe_price(comp) if isinstance(comp, dict) else None
        items.append({"category": category, "name": name, "price": price, "currency": KRW})
        if isinstance(price, int):
            subtotal += price
    return {"items": items, "subtotal": subtotal, "total": subtotal, "currency": KRW}

def _build_total_price(build: Dict[str, dict]) -> int:
    return _price_breakdown_for_build(build)["subtotal"]

# ---------- 호환성 체크 ----------

def _compat_ok_partial(build: Dict[str, dict]) -> bool:
    """
    부분 조립 상태에서도 가능한 규칙만 체크.
    (CPU,MB) (RAM,MB) (GPU,MB) (MB,CASE) (GPU,CASE) (COOLER,CASE) (PSU,CPU,GPU)
    누락 부품은 건너뜀.
    """
    cpu = build.get("cpu")
    mb = build.get("mb")
    ram = build.get("ram")
    gpu = build.get("gpu")
    case = build.get("case")
    cooler = build.get("cooler")
    psu = build.get("psu")

    if cpu and mb and not rule_cpu_mb(cpu, mb):
        return False
    if ram and mb and not rule_ram_mb(ram, mb):
        return False
    if gpu and mb and not rule_gpu_mb(gpu, mb):
        return False
    if mb and case and not rule_mb_case(mb, case):
        return False
    if gpu and case and not rule_gpu_case(gpu, case):
        return False
    if cooler and case and not rule_cooler_case(cooler, case):
        return False
    if psu and cpu and gpu and not rule_psu_power(psu, cpu, gpu):
        return False
    return True


# ---------- 기존 빔서치 (fallback 용) ----------

def _beam_order(candidates: Dict[str, List[dict]]) -> List[str]:
    """
    조합 순서. 호환성 제약이 강한 순서로 배치.
    (기존 전체 탐색용)
    """
    order = ["cpu", "mb", "ram", "gpu", "case", "cooler", "psu", "ssd", "hdd"]
    return [c for c in order if candidates.get(c)]

def _beam_search(
    candidates: Dict[str, List[dict]],
    purpose: str,
    budget: Optional[int],
    soft_budget_pct: int,
    beam_size: int = 30,
    case_limit_mm: Optional[int] = None,
) -> List[Dict[str, dict]]:
    order = _beam_order(candidates)
    if not order:
        return []

    budget_hi = int(budget * (1 + soft_budget_pct / 100.0)) if isinstance(budget, int) else None

    min_cost = {cat: min_price(candidates.get(cat, [])) for cat in order}

    if isinstance(budget_hi, int):
        optimistic_total_min = sum(min_cost.values())
        if optimistic_total_min > budget_hi:
            print(f"[BUDGET CUT] initial, {optimistic_total_min} > {budget_hi}")
            return []

    beam: List[Tuple[Dict[str, dict], float, int]] = [({}, 0.0, 0)]  # (build, partial_score, cost)

    for step, cat in enumerate(order):
        next_beam: List[Tuple[Dict[str, dict], float, int]] = []
        items = candidates[cat]

        remaining_cats = order[step + 1:]
        rem_min_sum = sum(min_cost[c] for c in remaining_cats) if remaining_cats else 0

        for build, part_score, cost in beam:
            for it in items:
                price = safe_price(it) or 0
                new_cost = cost + price

                if isinstance(budget_hi, int):
                    optimistic_total = new_cost + rem_min_sum
                    if optimistic_total > budget_hi:
                        continue

                new_build = dict(build)
                new_build[cat] = it

                if not _compat_ok_partial(new_build):
                    continue

                it_score = float(it.get("_score", 0.0))
                new_score = part_score + it_score

                next_beam.append((new_build, new_score, new_cost))

        next_beam.sort(key=lambda x: (x[1], -x[2]), reverse=True)
        beam = next_beam[:beam_size]
        if not beam:
            break

    return [b for (b, _, _) in beam]


# ---------- 새 구조: core pair + 나머지 빔서치 ----------

def _select_core_pairs(
    topk: Dict[str, List[dict]],
    band: BudgetBand,
    budget: Optional[int],
    priorities: List[str],
    pair_limit: int,
) -> List[Dict[str, Any]]:
    """
    CPU/GPU core pair 선정.
    - topk['cpu'], topk['gpu']에서 band 가격 상한 기반 필터
    - _score(카테고리 스코어)를 활용해서 pair score 계산
    """
    cpus_all = topk.get("cpu") or []
    gpus_all = topk.get("gpu") or []
    if not cpus_all or not gpus_all:
        return []

    # CPU/GPU 각각 스코어 기준으로 내림차순 정렬 (이미 _score 붙어 있지만 한 번 더 정리)
    cpus_sorted = sorted(cpus_all, key=lambda c: float(c.get("_score", 0.0)), reverse=True)
    gpus_sorted = sorted(gpus_all, key=lambda g: float(g.get("_score", 0.0)), reverse=True)

    # 너무 조합이 많아지지 않도록 k 제한 (20*20=400 정도)
    cpu_k = min(len(cpus_sorted), 20)
    gpu_k = min(len(gpus_sorted), 20)
    cpus_sorted = cpus_sorted[:cpu_k]
    gpus_sorted = gpus_sorted[:gpu_k]

    # priorities 에 따라 GPU/CPU 가중 조정
    w_gpu = 1.0
    w_cpu = 0.6
    if any("작업" in p for p in priorities):
        w_gpu = 0.8
        w_cpu = 1.0

    pair_list: List[Tuple[float, dict, dict, int]] = []
    min_budget = band.min_budget
    for cpu in cpus_sorted:
        cpu_score = float(cpu.get("_score", 0.0))
        for gpu in gpus_sorted:
            gpu_score = float(gpu.get("_score", 0.0))
            price_cpu = safe_price(cpu) or 0
            price_gpu = safe_price(gpu) or 0
            pair_price = price_cpu + price_gpu

            if isinstance(budget, int) and pair_price > budget * 0.75:
                # CPU+GPU가 예산의 75% 넘으면 너무 과함 → 스킵
                continue

            perf_score = w_gpu * gpu_score + w_cpu * cpu_score

            # band 기준 "적절한 가격대"에 있을수록 + 점수
            price_ratio = pair_price / max(min_budget, 1)
            price_fit = 1.0 - abs(price_ratio - 1.0)  # 1.0 근처면 좋음

            total_pair_score = perf_score + price_fit
            pair_list.append((total_pair_score, cpu, gpu, pair_price))

    if not pair_list:
        return []

    pair_list.sort(key=lambda t: t[0], reverse=True)

    # GPU 모델 다양성 약간 보장
    result: List[Dict[str, Any]] = []
    seen_gpu_names: set[str] = set()
    for score, cpu, gpu, pair_price in pair_list:
        if len(result) >= pair_limit:
            break
        gpu_name = gpu.get("name", "")
        if gpu_name in seen_gpu_names and len(result) < pair_limit // 2:
            # 초반에는 다른 GPU 모델들 먼저 섞이도록
            continue
        seen_gpu_names.add(gpu_name)
        result.append(
            {
                "build": {"cpu": cpu, "gpu": gpu},
                "core_score": float(score),
                "core_price": int(pair_price),
            }
        )

    return result


def _beam_search_with_core_pairs(
    core_pairs: List[Dict[str, Any]],
    topk: Dict[str, List[dict]],
    band: BudgetBand,  # 현재는 시그니처만 유지, 내부에서는 사용하지 않음
    purpose: str,
    budget: Optional[int],
    soft_budget_pct: int,
    beam_size: int,
    case_limit_mm: Optional[int] = None,
) -> List[Dict[str, dict]]:
    """
    CPU/GPU가 이미 결정된 core_pairs를 seed로:
    MB → RAM → SSD → PSU → CASE → COOLER → HDD 순서로 빔서치.

    * BudgetBand 기반 가격/스펙 필터는 이미 Step2.5(apply_band_caps_to_candidates)에서
      적용되었다고 가정하고, 여기서는 Top-K 후보(topk) 위에서
      예산(new_cost) + 호환성만 보고 조합을 만든다.
    """

    # full order에서 cpu/gpu를 빼고 "나머지 카테고리"만 사용
    full_order = _beam_order(topk)   # ["cpu","mb","ram","gpu","case","cooler","psu","ssd","hdd"] 중 존재하는 것들
    categories = [c for c in full_order if c not in ("cpu", "gpu")]

    if not categories:
        # 남은 카테고리가 없으면 core_pairs의 빌드만 리턴
        return [cp["build"] for cp in core_pairs]

    budget_hi = int(budget * (1 + soft_budget_pct / 100.0)) if isinstance(budget, int) else None

    # band 기반 필터는 이미 끝났으므로, topk를 그대로 pool로 사용
    pools: Dict[str, List[dict]] = {cat: (topk.get(cat) or []) for cat in categories}

    # 카테고리별 최소 가격 (디버깅용 & bound 참고용)
    def _min_price(items: List[dict]) -> int:
        m = None
        for it in items:
            p = safe_price(it)
            if isinstance(p, int):
                m = p if m is None else min(m, p)
        return m if isinstance(m, int) else 0

    min_cost = {cat: _min_price(pools.get(cat, [])) for cat in categories}
    print("[DEBUG] _beam_with_core_pairs pools:", {c: len(pools[c]) for c in categories})
    print("[DEBUG] _beam_with_core_pairs min_cost:", min_cost)

    # Step 1: 초기 beam = core pair 빌드
    beams: List[Tuple[Dict[str, dict], float, int]] = []

    for cp in core_pairs:
        # cp["build"]는 {"cpu":..., "gpu":...} 형태라고 가정
        build = dict(cp["build"])
        # CPU/GPU 가격 합
        cost = 0
        for cat, it in build.items():
            price = safe_price(it)
            if isinstance(price, int):
                cost += price

        core_score = float(cp.get("core_score", 0.0))

        # CPU+GPU만으로 예산 상한을 넘으면 이 코어 페어는 버림
        if isinstance(budget_hi, int) and cost > budget_hi:
            continue

        beams.append((build, core_score, cost))

    print("[DEBUG] initial core beams:", len(beams))
    if not beams:
        return []

    # Step 2: 카테고리 순서대로 확장
    for step, cat in enumerate(categories):
        items = pools.get(cat, [])
        if not items:
            continue

        next_beams: List[Tuple[Dict[str, dict], float, int]] = []
        remaining_cats = categories[step + 1:]
        # rem_min_sum은 참고용으로만 남겨둠 (너무 공격적으로 쓰지 않음)
        rem_min_sum = sum(min_cost[c] for c in remaining_cats) if remaining_cats else 0

        print(f"[DEBUG] expand cat={cat}, beams={len(beams)}, items={len(items)}, rem_min_sum={rem_min_sum}")

        for build, part_score, cost in beams:
            for it in items:
                price = safe_price(it) or 0
                new_cost = cost + price

                # 예산 컷: "현재까지 조합 비용"이 상한을 넘는 경우만 컷
                if isinstance(budget_hi, int) and new_cost > budget_hi:
                    continue

                new_build = dict(build)
                new_build[cat] = it

                # 부분 호환성 체크
                if not _compat_ok_partial(new_build):
                    continue

                it_score = float(it.get("_score", 0.0))
                new_score = part_score + it_score

                next_beams.append((new_build, new_score, new_cost))

        # 빔 정리: 부분 점수 우선, 그 다음 낮은 비용 선호
        next_beams.sort(key=lambda x: (x[1], -x[2]), reverse=True)
        beams = next_beams[:beam_size]

        print(f"[DEBUG] after cat={cat}, beams={len(beams)}")
        if not beams:
            break

    final_builds = [b for (b, _, _) in beams]
    print("[DEBUG] _beam_with_core_pairs final builds:", len(final_builds))
    return final_builds


# ---------- 퍼사드: RecommendService ----------

class RecommendService:
    """
    슬롯(dict) → 추천 조합(Top-N) 반환 파이프라인
      1) slots → raw_purpose, budget → effective_purpose, BudgetBand
      2) apply_constraints()
      3) score_topk_candidates() (카테고리 스코어 + Top-K)
      4) _select_core_pairs()로 CPU/GPU 조합(core_pairs) 선택
      5) _beam_search_with_core_pairs()로 나머지 카테고리 탐색
      6) score_build() + 가격 breakdown + base/value/performance 파생
    """
    def __init__(
        self,
        catalog_path: str = "data/gold/catalog.jsonl",
        topk_map: Optional[Dict[str, int]] = None,
        beam_size: int = 30,
        topn: int = 3,
        core_pair_k: int = 10,
    ):
        self.repo = FileCatalogRepo(catalog_path)
        self.catalog = self.repo.load()
        self.topk_map = topk_map or {
            "cpu": 20, "mb": 20, "ram": 20, "gpu": 20,
            "ssd": 15, "psu": 15, "case": 15, "cooler": 15, "hdd": 10, "*": 15,
        }
        self.beam_size = beam_size
        self.topn = topn
        self.core_pair_k = core_pair_k

    def recommend(self, slots: dict) -> Dict[str, Any]:
        t0 = time.perf_counter()
        print("\n===== RECOMMEND START =====")

        print({k: len(v) for k, v in self.catalog.items()})
        t1 = time.perf_counter()
        print(f"[TIME] catalog ready: {(t1 - t0)*1000:.1f} ms")

        # ---- Step 1: purpose/budget → effective_purpose, band ----
        raw_purpose = (slots.get("purpose") or "office_basic").lower()
        budget, soft_pct = budget_from_slots(slots)
        effective_purpose = adjust_purpose_for_budget(raw_purpose, budget)
        band = find_budget_band(effective_purpose, budget)

        slots["raw_purpose"] = raw_purpose          # 원본 보존
        slots["effective_purpose"] = effective_purpose
        slots["purpose"] = effective_purpose        # 이후 파이프라인은 전부 여기만 참고
        print(f"[DEBUG] raw_purpose={raw_purpose}, effective_purpose={effective_purpose}, budget={budget}")
        
        include_hdd = should_include_hdd(slots) # hdd 포함 여부

        # ---- Step 2: 프리필터 ----
        candidates = apply_constraints(self.catalog, slots)
        t2 = time.perf_counter()
        print({"cands": {k: len(v) for k, v in candidates.items()}})
        print(f"[TIME] apply_constraints: {(t2 - t1)*1000:.1f} ms")

        """
        # mid 게이밍 최소 스펙 필터 (effective_purpose 기준)
        purpose_for_filter = effective_purpose
        if purpose_for_filter.startswith("gaming_mid"):
            from app.services.scorer.requirements import cpu_meets_mid_gaming, gpu_meets_mid_gaming

            filtered = {}
            for cat, items in candidates.items():
                if cat == "cpu":
                    filtered[cat] = [c for c in items if cpu_meets_mid_gaming(c)]
                elif cat == "gpu":
                    filtered[cat] = [g for g in items if gpu_meets_mid_gaming(g)]
                else:
                    filtered[cat] = items
            print({"after_mid_gaming_filter": {k: len(v) for k, v in filtered.items()}})
            candidates = filtered
        """

        # ---- Step 2.5: BudgetBand 기반 가격/스펙 컷 ----
        if band is not None:
            before_band_counts = {k: len(v) for k, v in candidates.items()}
            candidates, upper_candidates = apply_band_caps_to_candidates(candidates, band, effective_purpose)
            after_band_counts = {k: len(v) for k, v in candidates.items()}
            print({"cands_before_band": before_band_counts})
            print({"cands_after_band": after_band_counts})
            
        if not include_hdd and "hdd" in candidates:
            print("[DEBUG] HDD excluded by default (no explicit HDD requirement).")
            candidates["hdd"] = []

        # ---- Step 3: 카테고리 스코어링 + Top-K ----
        topk = score_topk_candidates(
            candidates,
            upper_candidates,
            slots,
            k_map=self.topk_map,
            attach_score_key="_score",
        )
        t3 = time.perf_counter()
        print(f"[TIME] score_topk_candidates: {(t3 - t2)*1000:.1f} ms")

        # cheap5 merge 유지
        for cat, items in topk.items():
            cheap5 = sorted(
                items,
                key=lambda x: safe_price(x) or 10**12
            )[:5]
            idset = set(id(it) for it in items)
            for it in cheap5:
                if id(it) not in idset:
                    items.append(it)
                    idset.add(id(it))
        t3_5 = time.perf_counter()
        print(f"[TIME] cheap5 merge: {(t3_5 - t3)*1000:.1f} ms")

        print("=== TOPK DEBUG ===")
        for cat, items in topk.items():
            print(f"[{cat}] {len(items)} candidates")
            for it in items[:3]:
                name = it.get("name")
                price = safe_price(it)
                score = it.get("_score")
                print(f"  - {name} | {price}원 | score={score}")
            print()

        case_limit = case_limit_from_slots(slots)

        # ---- Step 4: 빔서치 ------
        if band is not None:
            print(f"[DEBUG] using core-pair pipeline with band={band}")
            priorities: List[str] = slots.get("priorities") or []
            core_pairs = _select_core_pairs(
                topk=topk,
                band=band,
                budget=budget,
                priorities=priorities,
                pair_limit=self.core_pair_k,
            )
            print(f"[DEBUG] core_pairs count: {len(core_pairs)}")

            if not core_pairs:
                print("[WARN] no core_pairs, fallback to legacy _beam_search")
                beam_builds = _beam_search(
                    topk,
                    purpose=effective_purpose,
                    budget=budget,
                    soft_budget_pct=soft_pct,
                    beam_size=self.beam_size,
                    case_limit_mm=case_limit,
                )
            else:
                t4_start = time.perf_counter()
                beam_builds = _beam_search_with_core_pairs(
                    core_pairs=core_pairs,
                    topk=topk,
                    band=band,
                    purpose=effective_purpose,
                    budget=budget,
                    soft_budget_pct=soft_pct,
                    beam_size=self.beam_size,
                    case_limit_mm=case_limit,
                )
                t4_end = time.perf_counter()
                print(f"[TIME] _beam_search_with_core_pairs: {(t4_end - t3_5)*1000:.1f} ms")
        else:
            print("[DEBUG] using legacy _beam_search (non-gaming or no band)")
            t4_start = time.perf_counter()
            beam_builds = _beam_search(
                topk,
                purpose=effective_purpose,
                budget=budget,
                soft_budget_pct=soft_pct,
                beam_size=self.beam_size,
                case_limit_mm=case_limit,
            )
            t4_end = time.perf_counter()
            print(f"[TIME] _beam_search: {(t4_end - t3_5)*1000:.1f} ms")

        print(f"[DEBUG] beam_builds count: {len(beam_builds)}")

        if not beam_builds:
            print("[TIME] early return(no builds):", (time.perf_counter() - t0)*1000, "ms")
            return {
                "builds": [],
                "message": "조건에 맞는 조합을 찾지 못했습니다.",
            }

        # ---- Step 5: 최종 스코어 + 가격 breakdown ----
        t5_start = time.perf_counter()
        scored: List[Dict[str, Any]] = []
        for i, b in enumerate(beam_builds):
            total_score = score_build(b, slots=slots)
            billed = _price_breakdown_for_build(b)
            scored.append(
                {
                    "build": b,
                    "score": float(total_score),
                    "price": billed,
                }
            )
            if i < 3:
                print(f"[DEBUG] scored build {i}: score={total_score}, subtotal={billed['subtotal']}")

        t5_end = time.perf_counter()
        print(f"[TIME] score_build loop: {(t5_end - t5_start)*1000:.1f} ms")

        scored.sort(key=lambda x: x["score"], reverse=True)

        effective_topn = self.topn
        builds_result: List[Dict[str, Any]] = []
        profiles: List[str] = []

        if len(scored) == 0:
            t_end = time.perf_counter()
            print(f"[TIME] TOTAL recommend(): {(t_end - t0)*1000:.1f} ms")
            print("===== RECOMMEND END =====\n")
            return {
                "builds": [],
                "meta": {
                    "purpose": effective_purpose,
                    "raw_purpose": raw_purpose,
                    "budget": budget,
                    "soft_budget_pct": soft_pct,
                    "beam_candidates": len(beam_builds),
                    "profiles": [],
                },
            }

        base_item = scored[0]
        builds_result.append(base_item)
        profiles.append("base")
        print("base 생성 완료")

        # cost(가성비) 빌드: CPU/GPU는 그대로, 나머지 부품을 더 저렴하게
        cost_item = self._make_cost_build(
            base_item=base_item,
            scored=scored,
            slots=slots,
            budget=budget,
            soft_budget_pct=soft_pct,
        )
        if cost_item is not None:
            builds_result.append(cost_item)
            profiles.append("cost")
        print("cost 생성 완료")

        # upgrade 빌드: CPU/GPU는 그대로, MB/PSU/CASE를 상위 티어로
        upgrade_item = self._make_upgrade_build(
            base_item=base_item,
            scored=scored,
            slots=slots,
            budget=budget,
            soft_budget_pct=soft_pct,
        )
        if upgrade_item is not None:
            builds_result.append(upgrade_item)
            profiles.append("upgrade")
        print("upgrade 생성 완료")

        if len(builds_result) < effective_topn:
            used_ids = {id(b) for b in builds_result}
            for item in scored:
                if len(builds_result) >= effective_topn:
                    break
                if id(item) not in used_ids:
                    builds_result.append(item)
                    profiles.append("extra")
                    used_ids.add(id(item))

        builds_result = builds_result[:effective_topn]
        profiles = profiles[:len(builds_result)]

        t_end = time.perf_counter()
        print(f"[TIME] TOTAL recommend(): {(t_end - t0)*1000:.1f} ms")
        print("===== RECOMMEND END =====\n")

        return {
            "builds": builds_result,
            "meta": {
                "purpose": effective_purpose,
                "raw_purpose": raw_purpose,
                "budget": budget,
                "soft_budget_pct": soft_pct,
                "beam_candidates": len(beam_builds),
                "profiles": profiles,
            },
        }

    # ---------- 아래는 기존 단일부품/파생 빌드 로직 그대로 ----------

    def recommend_single_component(
        self,
        target_category: str,
        fixed_build: Dict[str, dict],
        slots: dict,
        topk: Optional[int] = None,
        topn: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        특정 카테고리(target_category)만 교체/추천하는 용도.
        - fixed_build: 이미 확정된 나머지 부품들 (cpu/gpu 비어있으면 키 자체를 안 넣어도 됨)
        - slots: 기존 recommend_chat에서 쓰는 slots와 동일한 형태 (purpose, budget, constraints 등 포함)
        - topk: 이 카테고리에서 스코어링 후 상위 몇 개까지 후보 풀로 볼지 (없으면 self.topk_map 사용)
        - topn: 최종으로 몇 개를 반환할지 (없으면 self.topn 사용)
        """
        t0 = time.perf_counter()
        print("\n===== RECOMMEND_SINGLE_COMPONENT START =====")
        print(f"[DEBUG] target_category={target_category}")
        print(f"[DEBUG] fixed_build keys={list((fixed_build or {}).keys())}")

        slots = slots or {}
        purpose = (slots.get("purpose") or "office_basic").lower()
        print(f"[DEBUG] purpose in recommend_single_component(): {purpose}")

        # ---- 1) 예산/남은예산 계산 ----
        budget, soft_pct = budget_from_slots(slots)
        subtotal_fixed = _price_breakdown_for_build(fixed_build or {})["subtotal"]

        budget_hi = None
        if isinstance(budget, int):
            budget_hi = int(budget * (1 + soft_pct / 100.0))

        remaining_budget = None
        if isinstance(budget_hi, int):
            remaining_budget = budget_hi - subtotal_fixed
            if remaining_budget < 0:
                remaining_budget = 0

        print(f"[DEBUG] budget={budget}, soft_pct={soft_pct}, "
              f"budget_hi={budget_hi}, subtotal_fixed={subtotal_fixed}, "
              f"remaining_budget={remaining_budget}")

        # ---- 2) 카탈로그에서 대상 카테고리 후보 가져오기 + constraints 적용 ----
        base_pool = {target_category: self.catalog.get(target_category, [])}
        print(f"[DEBUG] raw pool size for {target_category}: {len(base_pool[target_category])}")

        # 기존과 동일하게 constraints를 한 번 태워 줌
        constrained = apply_constraints(base_pool, slots)
        pool = constrained.get(target_category, [])
        print(f"[DEBUG] after apply_constraints: {len(pool)}")

        # ---- 3) 카테고리 단위 스코어링 + Top-K ----
        effective_topk = topk or self.topk_map.get(
            target_category,
            self.topk_map.get("*", 15),
        )
        k_map = {target_category: effective_topk}

        print(slots)

        scored_dict = score_topk_candidates(
            {target_category: pool},
            {},
            slots,
            k_map=k_map,
            attach_score_key="_score",
        )
        scored_pool = scored_dict.get(target_category, [])
        print(f"[DEBUG] after score_topk_candidates: {len(scored_pool)} candidates")

        # ---- 4) 고정 빌드와의 호환성 + 남은 예산 필터 ----
        compatible: List[dict] = []
        for comp in scored_pool:
            # 가격 필터 (남은 예산 기준)
            price = safe_price(comp)
            if isinstance(remaining_budget, int) and isinstance(price, int):
                if price > remaining_budget:
                    continue

            # 고정 빌드와의 부분 호환성 체크
            new_build = dict(fixed_build or {})
            new_build[target_category] = comp
            if not _compat_ok_partial(new_build):
                continue

            compatible.append(comp)

        print(f"[DEBUG] after compat/budget filter: {len(compatible)} candidates")

        if not compatible:
            print("[INFO] recommend_single_component: no compatible candidates")
            t_end = time.perf_counter()
            print(f"[TIME] TOTAL recommend_single_component(): {(t_end - t0)*1000:.1f} ms")
            return {
                "target_category": target_category,
                "remaining_budget": remaining_budget,
                "candidates": [],
                "message": "조건에 맞는 부품을 찾지 못했습니다.",
            }

        # ---- 5) 스코어 기준 정렬 후 Top-N ----
        compatible.sort(
            key=lambda c: (
                float(c.get("_score", 0.0)),
                -(safe_price(c) or 0),  # 점수 동일 시 가격 높은 것/낮은 것 선호는 여기서 조절
            ),
            reverse=True,
        )

        effective_topn = topn or self.topn
        top_list = compatible[:effective_topn]

        candidates = []
        for rank, comp in enumerate(top_list, start=1):
            price = safe_price(comp)
            candidates.append(
                {
                    "rank": rank,
                    "score": float(comp.get("_score", 0.0)),
                    "component": comp,
                    "price": price,
                }
            )

        t_end = time.perf_counter()
        print(f"[TIME] TOTAL recommend_single_component(): {(t_end - t0)*1000:.1f} ms")
        print("===== RECOMMEND_SINGLE_COMPONENT END =====\n")

        return {
            "target_category": target_category,
            "remaining_budget": remaining_budget,
            "candidates": candidates,
            "meta": {
                "purpose": purpose,
                "budget": budget,
                "soft_budget_pct": soft_pct,
                "fixed_subtotal": subtotal_fixed,
            },
        }

    def _same_core(self, build_a: Dict[str, dict], build_b: Dict[str, dict]) -> bool:
        """CPU/GPU 조합이 같은지 비교."""
        def _key(comp: Optional[dict]):
            if not isinstance(comp, dict):
                return None
            return comp.get("id") or comp.get("name")

        return (
            _key(build_a.get("cpu")) == _key(build_b.get("cpu"))
            and _key(build_a.get("gpu")) == _key(build_b.get("gpu"))
        )

    def _make_cost_build(
        self,
        base_item: Dict[str, Any],
        scored: List[Dict[str, Any]],
        slots: dict,
        budget: Optional[int],
        soft_budget_pct: int,
    ) -> Optional[Dict[str, Any]]:
        """
        cost(가성비) 빌드:
        - CPU/GPU는 base와 동일
        - 나머지 부품을 더 저렴한 걸로 바꾼 조합
        - 총 가격이 base보다 충분히 낮아야 의미 있음
        """
        base_build = base_item["build"]
        base_total = base_item["price"]["subtotal"]
        if not isinstance(base_total, int):
            base_total = _build_total_price(base_build)

        # 최소 절감 금액 (예: 5만원 이상)
        min_saving = 50_000

        # 후보 채집
        candidates: List[Tuple[int, float, Dict[str, Any]]] = []
        for item in scored[1:]:
            build = item["build"]
            if not self._same_core(base_build, build):
                continue

            total = item["price"]["subtotal"]
            if not isinstance(total, int):
                total = _build_total_price(build)

            # base보다 충분히 저렴해야 의미 있는 cost 빌드
            if total > base_total - min_saving:
                continue

            # 최소 하나의 부품이라도 더 저렴해야 함 (CPU/GPU 제외)
            cheaper_exists = False
            for cat, comp in build.items():
                if cat in ("cpu", "gpu"):
                    continue
                base_comp = base_build.get(cat)
                p_base = safe_price(base_comp) or 0
                p_cand = safe_price(comp) or 0
                if p_cand < p_base:
                    cheaper_exists = True
                    break

            if not cheaper_exists:
                continue

            score = float(item.get("score", 0.0))
            # 우선 순위: total(더 싸게) → score(그 중 점수 높은 것)
            candidates.append((total, -score, item))

        if not candidates:
            return None

        candidates.sort(key=lambda t: (t[0], t[1]))
        best = candidates[0][2]
        return best

    def _make_upgrade_build(
        self,
        base_item: Dict[str, Any],
        scored: List[Dict[str, Any]],
        slots: dict,
        budget: Optional[int],
        soft_budget_pct: int,
    ) -> Optional[Dict[str, Any]]:
        """
        upgrade 빌드:
        - CPU/GPU는 base와 동일
        - MB/PSU/CASE 중 최소 하나 이상 상위 티어(더 비싼) 부품 사용
        - 예산 상한(budget_hi) 안에서, base보다 조금 더 비싸도 괜찮음
        """
        base_build = base_item["build"]
        base_total = base_item["price"]["subtotal"]
        if not isinstance(base_total, int):
            base_total = _build_total_price(base_build)

        budget_hi = None
        if isinstance(budget, int):
            budget_hi = int(budget * (1 + soft_budget_pct / 100.0))

        min_extra = 50_000  # base보다 최소 이 정도는 더 써야 "업그레이드" 느낌

        upgrade_targets = ("mb", "psu", "case")

        candidates: List[Tuple[float, int, Dict[str, Any]]] = []
        for item in scored[1:]:
            build = item["build"]
            if not self._same_core(base_build, build):
                continue

            total = item["price"]["subtotal"]
            if not isinstance(total, int):
                total = _build_total_price(build)

            # base보다 너무 싸면 업그레이드라고 보기 어려움
            if total < base_total + min_extra:
                continue

            # 예산 상한 초과면 제외
            if isinstance(budget_hi, int) and total > budget_hi:
                continue

            # MB/PSU/CASE 중 하나 이상 더 비싼 부품인지 확인
            upgraded = False
            for cat in upgrade_targets:
                cand_comp = build.get(cat)
                base_comp = base_build.get(cat)
                p_base = safe_price(base_comp) or 0
                p_cand = safe_price(cand_comp) or 0
                if p_cand > p_base:
                    upgraded = True
                    break

            if not upgraded:
                continue

            score = float(item.get("score", 0.0))
            # 우선 순위: score(높을수록 좋음) → total(너무 비싸지 않은 것)
            candidates.append((-score, total, item))

        if not candidates:
            return None

        candidates.sort(key=lambda t: (t[0], t[1]))
        best = candidates[0][2]
        return best


# 전역 service / 헬퍼 함수들도 기존 그대로 유지
_service = None

def _get_service():
    global _service
    if _service is None:
        _service = RecommendService("data/gold/catalog.jsonl", topn=3)
    return _service

def set_topk_map(kmap: dict):
    svc = _get_service()
    if isinstance(kmap, dict):
        svc.topk_map.update(kmap)

def set_topn(n: int):
    svc = _get_service()
    if isinstance(n, int) and n > 0:
        svc.topn = n

def recommend_chat(slots: dict):
    return _get_service().recommend(slots)