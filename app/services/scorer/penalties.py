def penalty_tdp(tdp_w: int | None) -> float:
    if not isinstance(tdp_w, int): return 0.0
    return min(1.0, tdp_w / 200.0)  # 0~1

def penalty_length_over(length_mm: int | None, limit_mm: int | None) -> float:
    if not isinstance(length_mm, int) or not isinstance(limit_mm, int):
        return 0.0
    if length_mm <= limit_mm: return 0.0
    return min(1.0, (length_mm - limit_mm) / 50.0)  # 초과율 0~1

def penalty_budget(over_ratio: float) -> float:
    # over_ratio: (total - budget)/budget, 음수면 0
    return max(0.0, over_ratio)