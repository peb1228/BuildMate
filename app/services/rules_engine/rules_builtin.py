from __future__ import annotations

# --- 공통 유틸 ---
def _get(d: dict, *path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur

def _get_any(d: dict, *paths, default=None):
    for p in paths:
        cur = d
        ok = True
        for k in p:
            if not isinstance(cur, dict) or k not in cur:
                ok = False; break
            cur = cur[k]
        if ok:
            return cur
    return default

def _norm_lower(x) -> str:
    return str(x or "").strip().lower()

def _norm_upper(x) -> str:
    return _norm_lower(x).upper()

# --- 소켓/램 정규화 ---
SOCKET_ALIASES = {
    "AM4": {"AM4", "am4"},
    "AM5": {"AM5", "am5"},
    "LGA1700": {"LGA1700", "lga1700", "lga-1700", "1700"},
    "LGA1851": {"LGA1851", "lga1851", "lga-1851", "1851"},
    "LGA1200": {"LGA1200", "lga1200", "lga-1200", "1200"},
}

def _norm_socket(v) -> str | None:
    s = _norm_upper(v)
    if not s:
        return None

    # 1단계: alias 매핑
    for canon, alts in SOCKET_ALIASES.items():
        if s in alts:
            return canon

    # 2단계: 범용 정규화 (LGA, SOCKET prefix 제거)
    t = s
    if t.startswith("SOCKET"):
        t = t[len("SOCKET"):]
    if t.startswith("LGA"):
        t = t[len("LGA"):]

    t = t.strip()
    return t or None

RAM_ALIASES = {
    "DDR4": {"DDR4","ddr4","ddr-4"},
    "DDR5": {"DDR5","ddr5","ddr-5"},
}

def _norm_ram(v) -> str | None:
    """
    RAM 규격 정규화.
    - 단순 'DDR4', 'DDR5' 뿐 아니라
      "['DDR5']", "DDR5/DDR4", "DDR5, DDR4" 같은 문자열도 안전하게 처리.
    """
    s = _norm_upper(v)
    if not s:
        return None

    # 1단계: alias 매핑 (깨끗한 값일 때)
    for canon, alts in RAM_ALIASES.items():
        if s in alts:
            return canon

    # 2단계: 문자열 안에 DDR5/DDR4가 포함돼 있으면 캐치
    if "DDR5" in s:
        return "DDR5"
    if "DDR4" in s:
        return "DDR4"

    # 3단계: 그 외는 그대로 반환 (판단불가에 가까움)
    return s

# --- PCIe 정규화 ---
def _pcie_major(v) -> str:
    if v is None:
        return "3"
    s = _norm_lower(v)
    # 예: "Gen4", "4.0", "4", "PCIe 5.0"
    for ch in s:
        if ch.isdigit():
            return ch  # 첫 숫자만
    return "3"

# --- 규칙 본체 ---

def rule_cpu_mb(cpu: dict, mb: dict) -> bool:
    c = _norm_socket(_get_any(cpu, ("specs","socket"), ("specs","cpu_socket")))
    m = _norm_socket(_get_any(mb,  ("specs","socket"), ("specs","cpu_socket")))
    # 하나라도 없으면 판단불가 → 통과(느슨)
    if c is None or m is None:
        return True
    return c == m

def rule_ram_mb(ram: dict, mb: dict) -> bool:
    r = _norm_ram(_get_any(ram, ("specs","ram_type"), ("specs","memory_type"), ("specs","ram_std")))
    m = _norm_ram(_get_any(mb,  ("specs","ram_type"), ("specs","memory_type"), ("specs","ram_std")))
    if r is None or m is None:
        return True
    return r == m

def rule_gpu_mb(gpu: dict, mb: dict) -> bool:
    g = _pcie_major(_get_any(gpu, ("specs","pcie_gen"), ("specs","pcie_version"), ("specs","pcie")))
    m = _pcie_major(_get_any(mb,  ("specs","pcie_version"), ("specs","pcie_primary"), ("specs","pcie")))
    # 역호환: MB 세대 m 가 GPU 세대 g 이상이면 OK (>=)
    # (ex. MB=5 → GPU 5/4/3 모두 OK, MB=4 → GPU 4/3 OK)
    try:
        mg, gg = int(m), int(g)
        return gg <= mg
    except Exception:
        return True  # 판단불가면 통과

def rule_mb_case(mb: dict, case: dict) -> bool:
    ff  = _norm_lower(_get_any(mb,   ("specs","form_factor")))
    sup = _norm_lower(_get_any(case, ("specs","form_factor_supported"), ("specs","form_factors")))
    if not ff or not sup:
        return True
    return ff in sup

def rule_gpu_case(gpu: dict, case: dict) -> bool:
    gl = _get_any(gpu,  ("specs","length_mm"), ("specs","gpu_length_mm"), ("specs","length"))
    ml = _get_any(case, ("specs","gpu_max_length_mm"), ("specs","gpu_length_limit_mm"))
    if gl is None or ml is None:
        return True
    try:
        return int(gl) <= int(ml)
    except Exception:
        return True

def rule_cooler_case(cooler: dict, case: dict) -> bool:
    h = _get_any(cooler, ("specs","height_mm"), ("specs","radiator_size_mm"))
    mh= _get_any(case,   ("specs","cooler_clearance_mm"), ("specs","cpu_cooler_max_height_mm"))
    if h is None or mh is None:
        return True
    try:
        return int(h) <= int(mh)
    except Exception:
        return True

# 전력 추정 + PSU 용량
def estimate_peak_power(cpu: dict, gpu: dict, extras_w: int = 100) -> int | None:
    cpu_w = _get_any(cpu, ("specs","tdp_w"), ("specs","tdp"))

    gpu_w = _get_any(
        gpu,
        ("specs","tbp_w"),
        ("specs","power_draw_watt"),
        ("specs","tdp_w"),
    )

    # TBP가 없으면 recommended_psu_w를 이용해서 대충 역산
    if gpu_w is None:
        rec_psu = _get_any(gpu, ("specs", "recommended_psu_w"), ("specs", "recommended_psu"))
        if rec_psu is not None:
            try:
                rec = int(rec_psu)
                # 대략 "전체 시스템 권장 파워 - 200W"를 GPU 소비전력으로 가정 (CPU+기타 200W 잡기)
                gpu_w = max(rec - 200, 120)  # 최소 120W 정도는 보장
            except Exception:
                gpu_w = None

    if cpu_w is None and gpu_w is None:
        return None

    try:
        base = int(cpu_w or 65) + int(gpu_w or 75) + int(extras_w)
        return int(base * 1.20)  # 헤드룸 20%
    except Exception:
        return None

def rule_psu_power(psu: dict, cpu: dict, gpu: dict) -> bool:
    est = estimate_peak_power(cpu, gpu)
    w   = _get_any(psu, ("specs","wattage_w"), ("specs","wattage"))
    if est is None or w is None:
        return True

    try:
        w = int(w)
        est = int(est)

        # 1) 최소 조건: 추정 피크보다 작으면 무조건 탈락
        if w < est:
            return False

        # 2) 너무 과한 오버스펙은 컷 (예: 추정치의 4배 이상 + 600W 이상 차이)
        #    - 400W 시스템에 1600W 같은 케이스 제거용
        if w >= est * 3 and (w - est) >= 500:
            return False

        return True
    except Exception:
        return True