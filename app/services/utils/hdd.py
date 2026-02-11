def should_include_hdd(slots: dict) -> bool:
    constraints = slots.get("constraints") or {}
    priorities = slots.get("priorities") or []
    fixed_parts = slots.get("fixed_parts") or {}

    if "hdd" in fixed_parts:
        return True
    if constraints.get("require_hdd") or constraints.get("hdd_required"):
        return True
    for p in priorities:
        if isinstance(p, str) and ("hdd" in p.lower() or "대용량" in p.lower()):
            return True
    return False