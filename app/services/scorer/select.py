# services/scorer/select.py
from __future__ import annotations
from typing import Dict, List, Any, Optional, Union
from .core import score_category
from heapq import nlargest
from app.services.utils.common import safe_price

def _norm_lower(x: Optional[str]) -> str:
    return str(x or "").strip().lower()

def _case_limit_from_slots(slots: dict) -> Optional[int]:
    c = slots.get("constraints") or {}
    v = c.get("case_limit_mm")
    return int(v) if isinstance(v, int) else None

def _purpose_from_slots(slots: dict) -> str:
    return _norm_lower(slots.get("purpose") or "general")

def _need_specs(cat: str, it: dict) -> bool:
    sp = it.get("specs", {}) or {}
    if cat == "cpu":   return isinstance(sp.get("cores"), int)
    if cat == "mb":    return (sp.get("socket") is not None) and (sp.get("form_factor") is not None)
    if cat == "ram":   return (sp.get("capacity_gb") is not None) or (sp.get("size_gb") is not None)
    if cat == "gpu":   return (sp.get("vram_gb") is not None) or (sp.get("memory_gb") is not None)
    if cat == "psu":   return (sp.get("wattage_w") is not None) or (sp.get("wattage") is not None)
    if cat == "case":  return (sp.get("form_factor_supported") is not None) or (sp.get("gpu_max_length_mm") is not None)
    if cat == "cooler":return (sp.get("method") is not None) or (sp.get("height_mm") is not None)
    if cat == "ssd":   return (sp.get("capacity_gb") is not None) or (sp.get("capacity") is not None)
    if cat == "hdd":   return (sp.get("capacity_gb") is not None) or (sp.get("capacity") is not None)
    return True

def _k_for(cat: str, k_map: Union[int, Dict[str, int]]) -> int:
    if isinstance(k_map, int):
        return k_map
    return int(k_map.get(cat, k_map.get("*", 15)))

def score_topk_candidates(
    candidates: Dict[str, List[dict]],
    upper_candidates: Dict[str, List[dict]],
    slots: dict,
    k_map: Dict[str, int],
    attach_score_key: str = "_score",
) -> Dict[str, List[dict]]:
    """
    기존 score_topk_candidates를 확장하여 upper_candidates를 함께 처리한다.
    - upper_candidates는 MB/PSU/CASE의 상위 티어 후보군
    - topk는 normal K_normal + upper K_upper 형태로 구성된다.
    """

    purpose = _purpose_from_slots(slots)
    case_limit = _case_limit_from_slots(slots)

    topk_by_cat: Dict[str, List[dict]] = {}

    for cat, items in candidates.items():
        K = k_map.get(cat, k_map.get("*", 10))

        # normal 후보 (기존 방식)
        normal_items = items or []

        # upper 후보 (MB/PSU/CASE에서만)
        upper_items = upper_candidates.get(cat, [])

        # ---- 1) normal 후보에 스펙 필터 적용 ----
        valid = [it for it in normal_items if _need_specs(cat, it)]
        if not valid:
            valid = normal_items
        normal_items = valid

        # ---- 2) upper 후보 스펙 필터 ----
        if upper_items:
            valid_u = [it for it in upper_items if _need_specs(cat, it)]
            if not valid_u:
                valid_u = upper_items
            upper_items = valid_u

        # ---- 3) normal 점수 계산 ----
        normal_scores = score_category(
            normal_items,
            purpose,
            cat,
            case_limit_mm=case_limit
        ) if normal_items else []

        # attach score
        for it, sc in zip(normal_items, normal_scores):
            it[attach_score_key] = sc

        # ---- 4) upper 점수 계산 (MB/PSU/CASE only) ----
        upper_scores = []
        if upper_items:
            upper_scores = score_category(
                upper_items,
                purpose,
                cat,
                case_limit_mm=case_limit
            )
            for it, sc in zip(upper_items, upper_scores):
                it[attach_score_key] = sc

        # ---- 5) topk 분리 전략 ----
        # upper_k: 전체의 20~25% (조절 가능)
        if upper_items:
            upper_k = max(1, int(K * 0.25))   # 예: K=20 → upper=5
        else:
            upper_k = 0

        normal_k = K - upper_k

        # ---- 6) 정렬 후 topk 구성 ----
        # normal top
        normal_sorted = sorted(
            normal_items,
            key=lambda x: (
                -(x.get(attach_score_key) or 0),
                safe_price(x) or 10**12
            )
        )
        normal_top = normal_sorted[:normal_k]

        # upper top (카테고리별 upgrade 후보)
        if upper_items:
            upper_sorted = sorted(
                upper_items,
                key=lambda x: (
                    -(x.get(attach_score_key) or 0),
                    safe_price(x) or 10**12
                )
            )
            upper_top = upper_sorted[:upper_k]
        else:
            upper_top = []

        # ---- 7) 두 그룹 합치기 ----
        merged = normal_top + upper_top

        # ---- 8) cheap5 merge 유지 ----
        # 원래 방식과 동일
        cheap5 = sorted(
            merged,
            key=lambda x: safe_price(x) or 10**12
        )[:5]

        idset = {id(it) for it in merged}
        for it in cheap5:
            if id(it) not in idset:
                merged.append(it)
                idset.add(id(it))

        # ---- 9) 최종 저장 ----
        topk_by_cat[cat] = merged

    return topk_by_cat