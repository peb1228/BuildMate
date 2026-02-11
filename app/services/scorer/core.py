from typing import List, Dict
import math
import json
from pathlib import Path

from .profiles import PROFILES, resolve_purpose
from .features import get_spec, perf_proxy_gpu, cpu_value, price_perf
from .penalties import penalty_tdp, penalty_length_over, penalty_budget
from app.services.rules_engine.rules_builtin import estimate_peak_power

_GPU_BENCH: Dict[str, Dict[str, float]] | None = None


def _load_gpu_bench() -> Dict[str, Dict[str, float]]:
    """
    gpu_bench.jsonl 파일을 읽어서
    { "RTX 3090 Ti": {"fhd": 86.2, "qhd": 86.0, "4k": 88.4}, ... } 형태로 반환
    """
    global _GPU_BENCH
    if _GPU_BENCH is not None:
        return _GPU_BENCH

    bench: Dict[str, Dict[str, float]] = {}
    path = Path(__file__).with_name("gpu_bench.jsonl")

    try:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue

                chipset = (obj.get("chipset") or "").strip()
                if not chipset:
                    continue

                bench[chipset] = {
                    "fhd": obj.get("perf_fhd_pct"),
                    "qhd": obj.get("perf_qhd_pct"),
                    "4k": obj.get("perf_4k_pct"),
                }
    except FileNotFoundError:
        bench = {}

    _GPU_BENCH = bench
    return _GPU_BENCH


def _gpu_bench_score(item: dict, target_res: str) -> float | None:
    """
    단일 GPU item에 대해 target_res(fhd/qhd/4k) 기준 벤치값을 반환.
    매칭은 specs.chipset 문자열로 수행.
    """
    bench = _load_gpu_bench()
    # 우리 카탈로그에서 chipset은 specs.chipset에 들어 있음
    chipset = (get_spec(item, "specs", "chipset") or "").strip()
    if not chipset:
        return None

    data = bench.get(chipset)
    if not data:
        return None

    val = data.get(target_res)
    return float(val) if isinstance(val, (int, float)) else None

def _norm_minmax(vals: List[float | None]) -> Dict[int, float]:
    """
    값 리스트를 [0,1] 범위로 정규화.
    - None / 비수치 값은 그대로 None 취급 (결과 dict에 key는 있으나 value는 None)
    - 모든 값이 동일하면 0.5로 고정
    """
    xs = [v for v in vals if isinstance(v, (int, float))]
    if not xs:
        return {}
    mn, mx = min(xs), max(xs)
    if mn == mx:
        return {i: 0.5 for i, _ in enumerate(vals)}
    return {
        i: (v - mn) / (mx - mn) if isinstance(v, (int, float)) else None
        for i, v in enumerate(vals)
    }


def _price(item: dict) -> int | None:
    p = get_spec(item, "offer", "price")
    return p if isinstance(p, int) and p > 0 else None


# -------------------------------------------------------------------
#  PSU 헤드룸 (빌드 단위 스코어)
# -------------------------------------------------------------------


def score_psu_headroom(build: dict, purpose: str) -> float:
    """
    PSU 용량이 추정 피크 전력(estimate_peak_power) 대비 얼마나 적당한지 평가.
    - 너무 낮으면 강한 페널티
    - 적당하면 가산점
    - 너무 높으면 서서히 페널티
    가중치는 PROFILES[purpose]["psu"]["headroom_weight"] 로 제어.
    """
    cpu = build.get("cpu")
    gpu = build.get("gpu")
    psu = build.get("psu")
    if not cpu or not gpu or not psu:
        return 0.0

    est = estimate_peak_power(cpu, gpu)
    w = get_spec(psu, "specs", "wattage_w") or get_spec(psu, "specs", "wattage")
    if est is None or w is None:
        return 0.0

    try:
        est = int(est)
        w = int(w)
    except Exception:
        return 0.0
    if est <= 0 or w <= 0:
        return 0.0

    ratio = w / est

    purpose_key = resolve_purpose(purpose)
    weight = PROFILES.get(purpose_key, {}).get("psu", {}).get("headroom_weight", 0.0)
    if not weight:
        return 0.0

    score = 0.0

    # 1) 너무 낮은 헤드룸
    if ratio < 1.1:
        score -= 2.0

    # 2) 적당한 구간
    if 1.2 <= ratio <= 1.8:
        score += 2.0

    # 3) 살짝 높은 구간
    if 1.8 < ratio < 2.5:
        score -= (ratio - 1.8) * 0.5

    # 4) 과한 구간
    if ratio >= 2.5:
        score -= min((ratio - 2.5) * 1.0, 3.0)

    return score * weight


# -------------------------------------------------------------------
#  카테고리 공통 price_perf 헬퍼
# -------------------------------------------------------------------


def _price_perf_vector(items: List[dict], category: str) -> List[float | None]:
    """
    카테고리별로 '성능 proxy'를 정의해서 price_perf(perf, price)에 넣어줌.
    - CPU: cpu_value
    - GPU: perf_proxy_gpu
    - RAM: capacity_gb * ram_speed_mt
    - SSD: read/write/capacity 혼합
    - COOLER: tdp_w
    - CASE: gpu_max_length_mm + cooler_clearance_mm
    - MB: max_ram_gb + m2_slots 가중 합
    - HDD: capacity_gb + rpm
    - PSU: 여기서는 사용하지 않음 (PSU 전용 블록에서 처리)
    """
    vec: List[float | None] = []
    cat = (category or "").lower()

    for it in items:
        price = _price(it)
        if not isinstance(price, int) or price <= 0:
            vec.append(None)
            continue

        perf: float | None = None

        if cat == "cpu":
            perf = cpu_value(it)

        elif cat == "gpu":
            perf = perf_proxy_gpu(it)

        elif cat == "ram":
            cap = get_spec(it, "specs", "capacity_gb")
            spd = get_spec(it, "specs", "ram_speed_mt")
            if isinstance(cap, (int, float)) and isinstance(spd, (int, float)):
                perf = cap * spd

        elif cat == "ssd":
            read = get_spec(it, "specs", "read_mb_s") or 0
            write = get_spec(it, "specs", "write_mb_s") or 0
            cap = get_spec(it, "specs", "capacity_gb") or 0
            perf = read * 0.4 + write * 0.4 + cap * 0.2

        elif cat == "cooler":
            tdp = get_spec(it, "specs", "tdp_w")
            if isinstance(tdp, (int, float)):
                perf = float(tdp)

        elif cat == "case":
            gpu_len = get_spec(it, "specs", "gpu_max_length_mm") or 0
            cooler_clr = get_spec(it, "specs", "cooler_clearance_mm") or 0
            perf = gpu_len * 0.6 + cooler_clr * 0.4

        elif cat == "mb":
            max_ram = get_spec(it, "specs", "max_ram_gb") or 0
            m2_slots = get_spec(it, "specs", "m2_slots") or 0
            perf = max_ram + m2_slots * 32

        elif cat == "hdd":
            cap = get_spec(it, "specs", "capacity_gb") or 0
            rpm = get_spec(it, "specs", "rpm") or 0
            perf = cap + rpm * 0.01

        # psu / 기타는 여기서 price_perf를 쓰지 않음
        if perf is None or not isinstance(perf, (int, float)) or perf <= 0:
            vec.append(None)
            continue

        try:
            vec.append(price_perf(perf, price))
        except Exception:
            vec.append(None)

    return vec


# -------------------------------------------------------------------
#  카테고리별 스코어링
# -------------------------------------------------------------------


def score_category(
    items: List[dict],
    purpose: str,
    category: str,
    case_limit_mm: int | None = None,
    target_resolution: str | None = None,
) -> List[float]:
    """
    단일 카테고리 풀(items)에 대해 스코어 벡터 반환.
    - GPU / PSU는 전용 로직
    - 나머지는 PROFILES[purpose][category] 정의 기반으로 공통 처리
    """
    purpose_key = resolve_purpose(purpose)
    prof = PROFILES.get(purpose_key, {}).get(category, {})
    n = len(items)
    scores = [0.0] * n
    cat = (category or "").lower()

     # ---------------- GPU 전용 ----------------
    if cat == "gpu":
        perf = [perf_proxy_gpu(it) for it in items]
        perf_n = _norm_minmax(perf)

        vram = [get_spec(it, "specs", "vram_gb") for it in items]
        vram_n = _norm_minmax(vram)

        boost = [
            get_spec(it, "specs", "boost_clock_mhz")
            or get_spec(it, "specs", "base_clock_mhz")
            for it in items
        ]
        boost_n = _norm_minmax(boost)

        # price/perf
        pp_raw: List[float | None] = []
        for it, pf in zip(items, perf):
            price = _price(it)
            if not isinstance(price, int) or price <= 0 or not isinstance(
                pf, (int, float)
            ):
                pp_raw.append(None)
                continue
            pp_raw.append(price_perf(pf, price))
        pp_n = _norm_minmax(pp_raw)

        # --- 해상도별 벤치 스코어 (gpu_bench.jsonl) ---
        res = (target_resolution or "fhd").lower()
        if res not in ("fhd", "qhd", "4k"):
            res = "fhd"

        bench_vals: List[float | None] = [
            _gpu_bench_score(it, res) for it in items
        ]
        bench_n = _norm_minmax(bench_vals)

        for i in range(n):
            if "perf_proxy" in prof and perf_n.get(i) is not None:
                scores[i] += prof["perf_proxy"] * perf_n[i]
            if "vram_gb" in prof and vram_n.get(i) is not None:
                scores[i] += prof["vram_gb"] * vram_n[i]
            if "boost_clock_mhz" in prof and boost_n.get(i) is not None:
                scores[i] += prof["boost_clock_mhz"] * boost_n[i]
            if "price_perf" in prof and pp_n.get(i) is not None:
                scores[i] += prof["price_perf"] * pp_n[i]

            # 새로 추가: 해상도 벤치 가중치 (profiles.gpu.resolution_bench 사용)
            if "resolution_bench" in prof and bench_n.get(i) is not None:
                scores[i] += prof["resolution_bench"] * bench_n[i]

            if "tbp_penalty" in prof:
                tbp = get_spec(items[i], "specs", "tbp_w")
                scores[i] += prof["tbp_penalty"] * penalty_tdp(tbp)

            if "length_penalty" in prof and case_limit_mm:
                L = get_spec(items[i], "specs", "length_mm")
                scores[i] += prof["length_penalty"] * penalty_length_over(
                    L, case_limit_mm
                )

        return scores

    # ---------------- PSU 전용 ----------------
    if cat == "psu":
        # 1) 목적별 target 용량(W)
        def _target_psu_w(purpose_key: str) -> int:
            mapping = {
                "gaming_entry": 650,
                "gaming_mid": 750,
                "gaming_high": 850,
                "creator_mid": 850,
                "creator_high": 1000,
                "office_basic": 500,
                "office_heavy": 650,
                "base": 650,
            }
            return mapping.get(purpose_key, 750)

        target = _target_psu_w(purpose_key)

        watt_list: List[int | None] = []
        price_list: List[int | None] = []
        for it in items:
            w = (
                get_spec(it, "specs", "wattage_w")
                or get_spec(it, "specs", "wattage")
                or None
            )
            try:
                w = int(w) if w is not None else None
            except Exception:
                w = None
            price = _price(it)
            price_list.append(price if isinstance(price, int) else None)
            watt_list.append(w)

        # 2) target 대비 근접도
        closeness_vals: List[float] = []
        for w in watt_list:
            if not isinstance(w, (int, float)) or w <= 0:
                closeness_vals.append(0.0)
                continue
            ratio = w / target
            # 1.3배 근처가 가장 좋게 (살짝 여유)
            diff = ratio - 1.3
            val = math.exp(- (diff * diff) / 0.3)
            closeness_vals.append(val)

        close_n = _norm_minmax(closeness_vals)

        # 3) W/가격 (단순 가성비, 가중치는 프로필에서 조절)
        pp_vec: List[float | None] = []
        for w, p in zip(watt_list, price_list):
            if not isinstance(w, (int, float)) or not isinstance(p, int) or p <= 0:
                pp_vec.append(None)
            else:
                pp_vec.append(w / p)
        pp_n = _norm_minmax(pp_vec)

        close_w = prof.get("closeness", 1.0)
        pp_w = prof.get("price_perf", 0.0)

        for i in range(n):
            if close_n.get(i) is not None:
                scores[i] += close_w * close_n[i]
            if pp_n.get(i) is not None:
                scores[i] += pp_w * pp_n[i]

            # 4) target 대비 너무 과한 용량에 대한 추가 페널티
            w = watt_list[i]
            if isinstance(w, (int, float)) and w > 0:
                ratio = w / target
                if ratio >= 2.0:
                    scores[i] -= min((ratio - 2.0) * 2.0, 5.0)

        return scores

    # ---------------- 공통 로직 ----------------
    for key, w in prof.items():
        if not w:
            continue
        if key.endswith("_penalty"):
            continue

        # CPU 전용: 내장그래픽 보너스
        if key == "igpu_bonus" and cat == "cpu":
            vec = [
                0.2 if get_spec(it, "specs", "integrated_gpu") else 0.0
                for it in items
            ]
            norm = _norm_minmax(vec)
            for i in range(n):
                v = norm.get(i)
                if v is not None:
                    scores[i] += w * v
            continue

        # COOLER 전용: noise_db (조용할수록 좋음, 정보 없으면 페널티)
        if key == "noise_db" and cat == "cooler":
            vec: List[float] = []
            missing: List[bool] = []
            for it in items:
                raw = get_spec(it, "specs", "noise_db")
                if isinstance(raw, (int, float)):
                    vec.append(float(raw))
                    missing.append(False)
                else:
                    # 소음 정보 없으면 38dB 정도로 가정
                    vec.append(38.0)
                    missing.append(True)

            norm = _norm_minmax(vec)
            for i in range(n):
                ni = norm.get(i)
                if ni is None:
                    continue
                # w는 보통 음수 → 값이 작을수록(조용할수록) 유리
                scores[i] += w * ni
                if missing[i]:
                    # 정보가 없으면 추가 페널티 (w는 음수라 score가 더 깎임)
                    scores[i] += w
            continue

        # 카테고리별 price_perf
        if key == "price_perf":
            vec = _price_perf_vector(items, cat)
        else:
            # 기본: specs에서 해당 키를 그대로 사용
            vec = [get_spec(it, "specs", key) for it in items]

        norm = _norm_minmax(vec)
        for i in range(n):
            v = norm.get(i)
            if v is not None:
                scores[i] += w * v

    # 공통 TDP 페널티 (CPU 등)
    if "tdp_penalty" in prof:
        for i, it in enumerate(items):
            t = get_spec(it, "specs", "tdp_w")
            scores[i] += prof["tdp_penalty"] * penalty_tdp(t)

    # COOLER 전용: TDP 미표기 강력 페널티
    if cat == "cooler":
        for i, it in enumerate(items):
            tdp = get_spec(it, "specs", "tdp_w")
            if tdp is None:
                scores[i] -= 2.5

    return scores


# -------------------------------------------------------------------
#  빌드 단위 스코어
# -------------------------------------------------------------------


def score_build(build: dict, slots: dict, meta: dict | None = None) -> float:
    """
    단일 빌드에 대한 최종 스코어.
    - 카테고리별 score_category 합산
    - 예산 초과 페널티
    - PSU 헤드룸 스코어
    """
    purpose = (
        slots.get("effective_purpose")
        or slots.get("purpose")
        or "base"
    )
    budget = slots.get("budget")
    purpose_key = resolve_purpose(purpose)
    prof_purpose = PROFILES.get(purpose_key, {})

    total = 0.0

    # 케이스가 허용하는 GPU 길이 (GPU length_penalty에 사용)
    case_limit_mm = None
    case = build.get("case")
    if isinstance(case, dict):
        case_limit_mm = get_spec(case, "specs", "gpu_max_length_mm")
        
    # 해상도(없으면 fhd)
    constraints = slots.get("constraints") or {}
    target_res = (constraints.get("target_resolution") or "fhd").lower()

    # 카테고리별 스코어 합산
    for cat, item in build.items():
        if not isinstance(item, dict):
            continue
        if cat not in prof_purpose:
            continue
        s = score_category(
            [item],
            purpose_key,
            cat,
            case_limit_mm=case_limit_mm,
            target_resolution=target_res,
        )
        if s:
            total += s[0]

    # 예산 페널티
    if isinstance(budget, int) and budget > 0:
        subtotal = 0
        for it in build.values():
            p = _price(it) if isinstance(it, dict) else None
            if isinstance(p, int):
                subtotal += p
        over_ratio = max(0.0, (subtotal - budget) / budget)
        if over_ratio > 0:
            total -= penalty_budget(over_ratio)

    # PSU 헤드룸
    total += score_psu_headroom(build, purpose)

    return total
