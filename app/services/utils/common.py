def get(d: dict, *path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def safe_price(comp: dict):
    try:
        price = get(comp, "offer", "price")
        if isinstance(price, int):
            return price if price > 0 else None
        if isinstance(price, str):
            digits = "".join(ch for ch in price if ch.isdigit())
            return int(digits) if digits else None
    except Exception:
        pass
    return None


def min_price(items):
    m = None
    for it in items:
        p = safe_price(it)
        if isinstance(p, int):
            m = p if m is None else min(m, p)
    return m if isinstance(m, int) else 0


def case_limit_from_slots(slots: dict):
    c = slots.get("constraints") or {}
    v = c.get("case_limit_mm")
    return int(v) if isinstance(v, int) else None


def budget_from_slots(slots: dict):
    budget = slots.get("budget")
    if isinstance(budget, str):
        digits = "".join(ch for ch in budget if ch.isdigit())
        budget = int(digits) if digits else None
    soft = int(slots.get("soft_budget_pct") or 10)
    return budget, soft