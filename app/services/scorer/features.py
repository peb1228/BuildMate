def get_spec(d: dict, *path):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur

def perf_proxy_gpu(item: dict) -> float | None:
    vram = get_spec(item, "specs", "vram_gb") or 0
    boost = get_spec(item, "specs", "boost_clock_mhz") or 0
    return vram * 50 + boost

def cpu_value(item: dict) -> float | None:
    cores = get_spec(item, "specs", "cores") or 0
    base  = get_spec(item, "specs", "base_clock_mhz") or 0
    return cores + (base / 1000.0)

def price_perf(value: float | None, price: int | None) -> float | None:
    if value is None or price is None or price <= 0:
        return None
    return value / price