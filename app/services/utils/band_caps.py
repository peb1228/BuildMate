from app.services.utils.common import safe_price
from app.services.budget import BudgetBand
from typing import Dict, List, Any, Optional, Tuple


def apply_band_caps_to_candidates(
    candidates: Dict[str, List[dict]],
    band: BudgetBand,
    purpose: str,
    upper_ratio: float = 1.25,  # 현재는 PSU watt upper용으로만 사용 (원하면 나중에 제거 가능)
) -> Tuple[Dict[str, List[dict]], Dict[str, List[dict]]]:
    """
    BudgetBand 기반 가격/스펙 컷을 적용하여
    - filtered: 실제 빔서치/스코어링에 쓸 normal 후보들
    - upper: 업그레이드 빌드용 상위 티어 3종(MB / PSU / CASE) 후보들
      (나머지 카테고리는 upper 없음)

    반환:
        (filtered_candidates, upper_candidates)
    """

    filtered: Dict[str, List[dict]] = {}
    upper: Dict[str, List[dict]] = {"mb": [], "psu": [], "case": []}

    # 기본 normal-cap (band 기반)
    cpu_cap = getattr(band, "cpu_max_price", None)
    gpu_cap = getattr(band, "gpu_max_price", None)
    ram_cap = getattr(band, "ram_max_price", None)
    ssd_cap = getattr(band, "ssd_max_price", None)
    cooler_cap = getattr(band, "cooler_max_price", None)
    mb_cap = getattr(band, "mb_max_price", None)
    case_cap = getattr(band, "case_max_price", None)
    psu_cap = getattr(band, "psu_max_price", None)

    # upper-cap (업그레이드용)
    mb_upper_cap = getattr(band, "mb_upper_price", None)
    case_upper_cap = getattr(band, "case_upper_price", None)
    psu_upper_cap = getattr(band, "psu_upper_price", None)

    # PSU watt 최소 요구
    psu_min_watt = getattr(band, "psu_min_watt", None)

    # ---- 카테고리별 필터 ----
    for cat, items in candidates.items():
        if not items:
            filtered[cat] = []
            continue

        normal_list: List[dict] = []
        upper_list: List[dict] = []

        # ---- CPU ----
        if cat == "cpu":
            for it in items:
                price = safe_price(it) or 10**12
                if cpu_cap is not None and price > cpu_cap:
                    continue
                normal_list.append(it)
            filtered[cat] = normal_list
            continue

        # ---- GPU ----
        if cat == "gpu":
            for it in items:
                price = safe_price(it) or 10**12
                if gpu_cap is not None and price > gpu_cap:
                    continue
                normal_list.append(it)
            filtered[cat] = normal_list
            continue

        # ---- RAM ----
        if cat == "ram":
            for it in items:
                price = safe_price(it) or 10**12
                if ram_cap is not None and price > ram_cap:
                    # 예: gaming_high에서 38만짜리 64GB RAM 컷
                    continue
                normal_list.append(it)
            filtered[cat] = normal_list
            continue

        # ---- SSD ----
        if cat == "ssd":
            for it in items:
                price = safe_price(it) or 10**12
                if ssd_cap is not None and price > ssd_cap:
                    # 예: 27만~50만짜리 PCIe 5.0 SSD 컷
                    continue
                normal_list.append(it)
            filtered[cat] = normal_list
            continue

        # ---- COOLER ----
        if cat == "cooler":
            for it in items:
                price = safe_price(it) or 10**12
                if cooler_cap is not None and price > cooler_cap:
                    continue
                # 필요하면 여기서 tdp_w 최소 조건도 같이 걸 수 있음
                normal_list.append(it)
            filtered[cat] = normal_list
            continue

        # ---- PSU (upgrade 핵심) ----
        if cat == "psu":
            for it in items:
                specs = it.get("specs") or {}
                watt = specs.get("wattage_w") or 0

                # 최소 watt 조건
                if isinstance(psu_min_watt, int) and watt < psu_min_watt:
                    continue

                price = safe_price(it) or 10**12

                # normal / upper 분리 (가격 기준)
                if psu_cap is not None and price > psu_cap:
                    # normal cap 초과 → upper 후보 또는 컷
                    if psu_upper_cap is not None and price <= psu_upper_cap:
                        upper_list.append(it)
                    # psu_upper_cap 초과면 그냥 버림
                else:
                    # cap이 없거나, cap 이내면 normal
                    normal_list.append(it)

            filtered[cat] = normal_list
            upper["psu"] = upper_list
            continue

        # ---- MB (upgrade 핵심) ----
        if cat == "mb":
            for it in items:
                price = safe_price(it) or 10**12

                if mb_cap is not None and price > mb_cap:
                    # normal cap 초과 → upper 또는 컷
                    if mb_upper_cap is not None and price <= mb_upper_cap:
                        upper_list.append(it)
                    # upper_cap 초과는 버림
                else:
                    # cap이 없거나, cap 이내면 normal
                    normal_list.append(it)

            filtered[cat] = normal_list
            upper["mb"] = upper_list
            continue

        # ---- CASE (upgrade 핵심) ----
        if cat == "case":
            for it in items:
                price = safe_price(it) or 10**12

                if case_cap is not None and price > case_cap:
                    if case_upper_cap is not None and price <= case_upper_cap:
                        upper_list.append(it)
                else:
                    normal_list.append(it)

            filtered[cat] = normal_list
            upper["case"] = upper_list
            continue

        # ---- 나머지(cat: 기타)는 그대로 ----
        filtered[cat] = items

    return filtered, upper