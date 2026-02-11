# services/filters.py
# LLM 슬롯(slots) → gold catalog 후보군 필터링(프리필터) 단계
from __future__ import annotations
from typing import Dict, List, Any, Optional

# 안전 접근
def _get(d: dict, *path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur

def _get_any(d: dict, paths: List[List[str]], default=None):
    for path in paths:
        v = _get(d, *path)
        if v is not None:
            return v
    return default

def _norm(s: Optional[str]) -> str:
    return str(s or "").strip().lower()

def _contains(haystack: str, needle: str) -> bool:
    return _norm(needle) in _norm(haystack)

def _match_brand(item: dict, brand: str) -> bool:
    if not brand: 
        return True
    b = _get(item, "brand") or _get(item, "specs", "brand")
    return _norm(b) == _norm(brand)

def _to_int_price(p) -> Optional[int]:
    if isinstance(p, int):
        return p if p > 0 else None
    if isinstance(p, str):
        digits = "".join(ch for ch in p if ch.isdigit())
        if digits:
            v = int(digits)
            return v if v > 0 else None
    return None

def _price_exists(item: dict) -> bool:
    p = _get(item, "offer", "price")
    return _to_int_price(p) is not None

def _is_used_or_bulk(item: dict) -> bool:
    # offer.condition 있으면 최우선
    cond = _norm(_get(item, "offer", "condition") or "")
    if cond in ("used", "refurb", "bulk"):
        return True
    name = _norm(_get(item, "name") or "")
    # 한국어 데이터 네이밍 대응
    bad_words = ("중고", "리퍼", "벌크", "리퍼비시", "refurb", "bulk")
    return any(w in name for w in bad_words)

def _filter_basic_health(items: List[dict]) -> List[dict]:
    # 가격 0/None 제거 + 재고 우선 + 중고/벌크 제거
    out = []
    for it in items:
        if not _price_exists(it):
            continue
        if _is_used_or_bulk(it):
            continue
        if not _in_stock(it):
            continue
        out.append(it)
    return out

def _safe_price(it: dict) -> int:
    p = _get(it, "offer", "price")
    v = _to_int_price(p)
    return v if isinstance(v, int) else 10**12

def _filter_gpu_consumer_only(items: List[dict], purpose: str) -> List[dict]:
    # gaming/general/office에서는 워크스테이션/PRO/Quadro급 GPU 제외
    if purpose in ("ai", "server", "creator"):
        return items
    bad_marks = ("quadro", "rtx pro", "pro 6000", "workstation", "blackwell", "h100", "a100", "l40", "l40s")
    out = []
    for it in items:
        n = _norm(_get(it, "name") or "")
        if any(b in n for b in bad_marks):
            continue
        out.append(it)
    return out

def _ram_capacity(it: dict) -> Optional[int]:
    # 다양한 키 시도
    for k in ("capacity_gb", "size_gb", "capacity"):
        v = _get(it, "specs", k)
        if isinstance(v, int):
            return v
    return None

def _filter_ram_upper(items: List[dict], purpose: str) -> List[dict]:
    # gaming/office 기본 상한: 64GB (너무 비싼 키트 제거)
    if purpose.startswith("creator"):
        return items
    
    out = []
    for it in items:
        cap = _ram_capacity(it)
        if isinstance(cap, int) and cap > 64:
            continue
        out.append(it)
    return out

def _in_stock(item: dict) -> bool:
    instock = _get(item, "offer", "in_stock")
    return (instock is True) or (instock is None)  # 재고정보 없으면 일단 허용

def _filter_numeric_min(items, spec_key: str, min_val: Optional[int]) -> List[dict]:
    if not isinstance(min_val, int):
        return items
    synonyms = {
        "vram_gb": [["specs","vram_gb"], ["specs","memory_gb"], ["specs","vram"]],
        "cores":   [["specs","cores"],   ["specs","core_count"]],
        "capacity_gb": [["specs","capacity_gb"], ["specs","capacity"], ["specs","size_gb"]],
    }
    out = []
    for it in items:
        if spec_key in synonyms:
            v = _get_any(it, synonyms[spec_key])
        else:
            v = _get(it, "specs", spec_key)
        if isinstance(v, int) and v >= min_val:
            out.append(it)
    return out

def _filter_case_limit(items: List[dict], spec_key: str, limit_mm: Optional[int]) -> List[dict]:
    if not isinstance(limit_mm, int):
        return items
    synonyms = {
        "length_mm": [["specs","length_mm"], ["specs","gpu_length_mm"], ["specs","length"]],
        "height_mm": [["specs","height_mm"], ["specs","cooler_height_mm"], ["specs","height"]],
    }
    out = []
    for it in items:
        if spec_key in synonyms:
            L = _get_any(it, synonyms[spec_key])
        else:
            L = _get(it, "specs", spec_key)
        if not isinstance(L, int) or L <= limit_mm:
            out.append(it)
    return out

def _filter_ram_type(items: List[dict], ram_type: str) -> List[dict]:
    if not ram_type:
        return items
    k = _norm(ram_type)
    out = []
    for it in items:
        t = _norm(_get_any(it, [["specs","ram_type"], ["specs","memory_type"], ["specs","ram_std"]], default=""))
        if t == k:
            out.append(it)
    return out

def _filter_form_factor(items: List[dict], ff: str) -> List[dict]:
    if not ff:
        return items
    k = _norm(ff)
    out = []
    for it in items:
        # 메인보드: specs.form_factor / 케이스: specs.form_factor_supported
        ff1 = _norm(_get(it, "specs", "form_factor"))
        ff2 = _norm(_get(it, "specs", "form_factor_supported"))
        if ff2:
            # 케이스: 지원 목록 문자열에 포함되면 통과
            if k in ff2:
                out.append(it)
        else:
            # 메인보드: 정확 일치 위주
            if k == ff1:
                out.append(it)
    return out

def _filter_socket(items: List[dict], socket_: str) -> List[dict]:
    if not socket_:
        return items
    k = _norm(socket_)
    out = []
    for it in items:
        s = _norm(_get(it, "specs", "socket"))
        if s == k:
            out.append(it)
    return out

def _filter_brand(items: List[dict], brand: Optional[str]) -> List[dict]:
    if not brand:
        return items
    return [it for it in items if _match_brand(it, brand)]

DESKTOP_SOCKETS = {
    "lga1851", "lga1700", "lga1200", "lga115x",
    "am5", "am4",
}

def _extract_sockets(val) -> set[str]:
    """
    intel_socket / amd_socket 이 str 또는 list로 올 수 있다고 보고
    소문자 + trim 해서 set으로 변환.
    """
    if not val:
        return set()
    if isinstance(val, str):
        parts = [p.strip() for p in val.replace("/", ",").split(",")]
    else:
        parts = val
    return { _norm(p) for p in parts }

def _filter_cooling(items: List[dict], cooling: str) -> List[dict]:
    if not cooling:
        return items
    k = _norm(cooling)  # "air" | "water" | "low-noise"
    out = []
    for it in items:
        method = _norm(_get(it, "specs", "method"))
        noise  = _get(it, "specs", "noise_db")
        
        if k == "air" and method == "air":
            out.append(it)
        elif k in ("water", "liquid") and method in ("water", "liquid", "aio"):
            out.append(it)
        elif k in ("low-noise", "quiet"):
            # 소음 수치가 낮거나 허용
            if isinstance(noise, int):
                if noise <= 28:
                    out.append(it)
    return out

def _find_fixed_part(items: List[dict], query: str) -> List[dict]:
    """사용자가 고정한 부품명을 부분일치로 찾는다(여러 개일 수 있으니 리스트 반환)."""
    q = _norm(query)
    out = []
    for it in items:
        name = _norm(_get(it, "name"))
        if q and name and q in name:
            out.append(it)
    return out or items  # 못 찾으면 전체 유지(후단에서 추가 필터 있음)

def _n(x): return str(x or "").strip().lower()

_BAD_NAME_TOKENS = {
    "mb":    ("case", "케이스", "브라켓", "bracket", "fanless", "와샤", "워셔", "washers"),
    "psu":   ("케이블", "연장", "converter", "어댑터", "adapter", "커넥터", "piggy", "듀얼파워"),
    "case":  ("와샤", "워셔", "브라켓", "ssd가이드", "ssd 가이드", "sata to esata", "bay", "converter"),
    "cooler":("써멀", "thermal", "grease", "수축튜브", "heatshrink", "fan hub", "clip"),
    "hdd":   ("노트북", "노트북용", "가이드", "caddy", "bracket", "bay", "adapter", "converter"),
}

def _has(d: dict, *path) -> bool:
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return False
        cur = cur[k]
    return cur is not None

def _gate_cpu(it):   # 최소 코어수, 소켓 필수 권장
    if _n(_get(it,"name")).find("중고")>=0 or _n(_get(it,"name")).find("벌크")>=0: return False
    cores = _get(it,"specs","cores")
    return isinstance(cores, int) and cores >= 4

def _gate_mb(it):
    nm = _n(_get(it,"name"))
    if any(t in nm for t in _BAD_NAME_TOKENS["mb"]): return False
    return _has(it,"specs","socket") and _has(it,"specs","form_factor")

def _gate_ram(it):
    cap = _get(it,"specs","capacity_gb") or _get(it,"specs","size_gb")
    return isinstance(cap, int) and cap >= 8

def _gate_gpu(it):
    nm = _n(_get(it,"name"))
    # 워크스테이션/PRO/H 시리즈 컷 (게이밍/일반 목적)
    bad = ("quadro","rtx pro","pro 6000","workstation","blackwell","a100","h100","l40")
    if any(b in nm for b in bad): return False
    vram = _get(it,"specs","vram_gb") or _get(it,"specs","memory_gb")
    return isinstance(vram, int) and vram >= 6

def _gate_psu(it):
    nm = _n(_get(it,"name"))
    if any(t in nm for t in _BAD_NAME_TOKENS["psu"]): return False
    w = _get(it,"specs","wattage_w") or _get(it,"specs","wattage")
    return isinstance(w, int) and w >= 400

def _gate_case(it):
    nm = _n(_get(it,"name"))
    if any(t in nm for t in _BAD_NAME_TOKENS["case"]): return False
    return _has(it,"specs","form_factor_supported") or _has(it,"specs","gpu_max_length_mm")

def _gate_cooler(it):
    nm = _n(_get(it,"name"))
    if any(t in nm for t in _BAD_NAME_TOKENS["cooler"]): return False
    method = _n(_get(it,"specs","method"))
    
    intel_socket_raw = _get(it, "specs", "intel_sockets")
    amd_socket_raw = _get(it, "specs", "amd_sockets")
        
    # 1) 소켓 정규화
    intel_sockets = _extract_sockets(intel_socket_raw)
    amd_sockets   = _extract_sockets(amd_socket_raw)
    all_sockets   = intel_sockets | amd_sockets

    # ✅ 소켓 정보가 없거나, 데스크톱 소켓이 하나도 없으면 바로 패스
    if not all_sockets or not (all_sockets & DESKTOP_SOCKETS):
        return False
        
    return (method in ("air","water","liquid","aio")) or _has(it,"specs","height_mm")

def _gate_ssd(it):
    cap = (_get(it,"specs","capacity_gb") or _get(it,"specs","capacity"))
    return isinstance(cap, int) and cap >= 256

def _gate_hdd(it):
    nm = _n(_get(it,"name"))
    if any(t in nm for t in _BAD_NAME_TOKENS["hdd"]): return False
    cap = (_get(it,"specs","capacity_gb") or _get(it,"specs","capacity"))
    return isinstance(cap, int) and cap >= 1000

def apply_constraints(catalog: Dict[str, List[dict]], slots: dict) -> Dict[str, List[dict]]:
    """
    Step 2 프리필터 핵심 함수.
    입력:
      - catalog: gold/catalog.jsonl 로딩 결과 {category: [items...]}
      - slots: extract_slots() 결과(dict)
    출력:
      - candidates: {category: filtered_list}
    """
    constraints = {(_norm(k)): v for k, v in (slots.get("constraints") or {}).items()}
    purpose = _norm(slots.get("purpose"))
    # 기존 brand는 전체 브랜드, 새로 cpu/gpu 전용 브랜드도 받기
    brand_global = _norm(constraints.get("brand"))
    cpu_brand    = _norm(constraints.get("cpu_brand") or brand_global)
    gpu_brand    = _norm(constraints.get("gpu_brand") or brand_global)
    
    size        = _norm(constraints.get("size"))        # "itx"|"matx"|"atx"|"eatx"
    socket_     = _norm(constraints.get("socket"))      # "am5"|"lga1700" ...
    ram_type    = _norm(constraints.get("ram_type"))    # "ddr4"|"ddr5"
    case_limit  = constraints.get("case_limit_mm")      # int
    gpu_min_vram = constraints.get("gpu_min_vram_gb")      # int
    cpu_min_core= constraints.get("cpu_min_cores")      # int
    storage_min = constraints.get("storage_min")        # int (GB)
    watt_limit  = constraints.get("watt_limit")         # 상한 제한이 필요하면 사용
    cooling     = _norm(constraints.get("cooling"))     # "air"|"water"|"low-noise"
    silent      = constraints.get("silent")             # bool

    cpu_min_l3   = constraints.get("cpu_min_l3_cache_mb")       # int
    cpu_min_base = constraints.get("cpu_min_base_clock_mhz")    # int
    gpu_min_boost= constraints.get("gpu_min_boost_clock_mhz")   # int

    ram_min_gb = constraints.get("ram_min_gb")

    fixed_parts = slots.get("fixed_parts") or {}

    # 카테고리별 원본
    cpu_items   = list(catalog.get("cpu", []))
    mb_items    = list(catalog.get("mb", []))
    ram_items   = list(catalog.get("ram", []))
    gpu_items   = list(catalog.get("gpu", []))
    psu_items   = list(catalog.get("psu", []))
    case_items  = list(catalog.get("case", []))
    cooler_items= list(catalog.get("cooler", []))
    ssd_items   = list(catalog.get("ssd", []))
    hdd_items   = list(catalog.get("hdd", []))

    # 0) 기본 건강검사(가격/재고)
    cpu_items    = _filter_basic_health(cpu_items)
    mb_items     = _filter_basic_health(mb_items)
    ram_items    = _filter_basic_health(ram_items)
    gpu_items    = _filter_basic_health(gpu_items)
    psu_items    = _filter_basic_health(psu_items)
    case_items   = _filter_basic_health(case_items)
    cooler_items = _filter_basic_health(cooler_items)
    ssd_items    = _filter_basic_health(ssd_items)
    hdd_items    = _filter_basic_health(hdd_items)
    
    cpu_items    = [it for it in cpu_items   if _gate_cpu(it)]
    mb_items     = [it for it in mb_items    if _gate_mb(it)]
    ram_items    = [it for it in ram_items   if _gate_ram(it)]
    gpu_items    = [it for it in gpu_items   if _gate_gpu(it)]
    psu_items    = [it for it in psu_items   if _gate_psu(it)]
    case_items   = [it for it in case_items  if _gate_case(it)]
    cooler_items = [it for it in cooler_items if _gate_cooler(it)]
    ssd_items    = [it for it in ssd_items   if _gate_ssd(it)]
    hdd_items    = [it for it in hdd_items   if _gate_hdd(it)]
    
    # === 목적 기반 위생 필터 ===
    gpu_items  = _filter_gpu_consumer_only(gpu_items, purpose)
    ram_items  = _filter_ram_upper(ram_items, purpose)

    # 1) 고정 부품 우선 처리(있으면 이름 부분일치로 우선 좁힘)
    if "cpu" in fixed_parts:
        cpu_items = _find_fixed_part(cpu_items, fixed_parts["cpu"])
    if "gpu" in fixed_parts:
        gpu_items = _find_fixed_part(gpu_items, fixed_parts["gpu"])
    if "ram" in fixed_parts:
        ram_items = _find_fixed_part(ram_items, fixed_parts["ram"])
    if "mb" in fixed_parts:
        mb_items = _find_fixed_part(mb_items, fixed_parts["mb"])
    if "psu" in fixed_parts:
        psu_items = _find_fixed_part(psu_items, fixed_parts["psu"])
    if "case" in fixed_parts:
        case_items = _find_fixed_part(case_items, fixed_parts["case"])
    if "cooler" in fixed_parts:
        cooler_items = _find_fixed_part(cooler_items, fixed_parts["cooler"])
    if "ssd" in fixed_parts:
        ssd_items = _find_fixed_part(ssd_items, fixed_parts["ssd"])

    # 2) 범용 제약(브랜드/폼팩터/소켓/램타입/치수/최소사양)
    if cpu_brand:
        cpu_items = _filter_brand(cpu_items, cpu_brand)

    if gpu_brand:
        gpu_items = _filter_brand(gpu_items, gpu_brand)

    # 나머지 카테고리는 필요하면 global brand 사용 (거의 안 쓸 거면 생략해도 됨)
    if brand_global:
        mb_items     = _filter_brand(mb_items, brand_global)
        ram_items    = _filter_brand(ram_items, brand_global)
        psu_items    = _filter_brand(psu_items, brand_global)
        case_items   = _filter_brand(case_items, brand_global)
        cooler_items = _filter_brand(cooler_items, brand_global)
        ssd_items    = _filter_brand(ssd_items, brand_global)

    if size:
        # 메인보드/케이스에 우선 반영
        mb_items   = _filter_form_factor(mb_items, size)
        case_items = _filter_form_factor(case_items, size)

    if socket_:
        cpu_items = _filter_socket(cpu_items, socket_)
        mb_items  = _filter_socket(mb_items,  socket_)

    if ram_type:
        ram_items = _filter_ram_type(ram_items, ram_type)
        # mb의 memory_type → specs.ram_type에 매핑되어 있을 것
        mb_items  = _filter_ram_type(mb_items,  ram_type)

    if isinstance(case_limit, int):
        gpu_items = _filter_case_limit(gpu_items, "length_mm", case_limit)
        # 쿨러 높이/라디에이터도 제한하면:
        cooler_items = _filter_case_limit(cooler_items, "height_mm", case_limit)

    if isinstance(gpu_min_vram, int):
        gpu_items = _filter_numeric_min(gpu_items, "vram_gb", gpu_min_vram)

    if isinstance(cpu_min_core, int):
        cpu_items = _filter_numeric_min(cpu_items, "cores", cpu_min_core)

    if isinstance(cpu_min_l3, int):
        cpu_items = _filter_numeric_min(cpu_items, "l3_cache_mb", cpu_min_l3)

    if isinstance(cpu_min_base, int):
        cpu_items = _filter_numeric_min(cpu_items, "base_clock_mhz", cpu_min_base)

    if isinstance(gpu_min_boost, int):
        gpu_items = _filter_numeric_min(gpu_items, "boost_clock_mhz", gpu_min_boost)

    if isinstance(ram_min_gb, int):
        ram_items = _filter_numeric_min(ram_items, "capacity_gb", ram_min_gb)

    if isinstance(storage_min, int):
        # SSD 우선. 부족하면 HDD 추가
        ssd_items = _filter_numeric_min(ssd_items, "capacity_gb", storage_min)
        hdd_items = _filter_numeric_min(hdd_items, "capacity_gb", storage_min)

    if cooling:
        cooler_items = _filter_cooling(cooler_items, cooling)

    if silent is True:
        # 저소음 지향: 쿨러 소음 기준 추가 필터(있을 때만)
        tmp = []
        for it in cooler_items:
            noise = _get(it, "specs", "noise_db")
            if isinstance(noise, int):
                if noise <= 28: tmp.append(it)
        cooler_items = tmp

    # watt_limit 은 상한 제한(특수 요구)일 때만 사용.
    if isinstance(watt_limit, int):
        psu_items = [it for it in psu_items if (_get(it, "specs", "wattage_w") or 0) <= watt_limit]


    return {
        "cpu": cpu_items,
        "mb": mb_items,
        "ram": ram_items,
        "gpu": gpu_items,
        "psu": psu_items,
        "case": case_items,
        "cooler": cooler_items,
        "ssd": ssd_items,
        "hdd": hdd_items,
    }

from app.services.scorer.requirements import cpu_meets_min, gpu_meets_min

def apply_purpose_min_specs(candidates: Dict[str, List[dict]], purpose: str) -> Dict[str, List[dict]]:
    purpose = (purpose or "general").lower()
    result = {}
    for cat, items in candidates.items():
        if cat == "cpu":
            result[cat] = [c for c in items if cpu_meets_min(c, purpose)]
        elif cat == "gpu":
            result[cat] = [g for g in items if gpu_meets_min(g, purpose)]
        else:
            result[cat] = items
    return result