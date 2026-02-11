import re
from typing import Tuple, Optional, Dict, Any


def _get(d: Dict[str, Any], *path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    return cur if cur is not None else default


INTEL_CPU_RE = re.compile(r"i([3579])[-\s]?(\d{4,5})", re.IGNORECASE)
RYZEN_CPU_RE = re.compile(r"(\d{4})\s*[XxFf]?\b")


def detect_cpu_series_and_gen(cpu: Dict[str, Any]) -> Tuple[Optional[str], Optional[int]]:
    """
    name에서 대략적인 라인(i5, i7, Ryzen5 등)과 세대(인텔 12/13/14, AMD 5/7)를 추정.

    return:
      brand_line: "intel_i3", "intel_i5", "amd_ryzen5" 같은 문자열
      gen:        인텔은 12,13,14 / AMD는 5,7 (5600 -> 5, 7500 -> 7)
    """
    name = (_get(cpu, "name", default="") or "").lower()

    # ---- INTEL 패턴 ----
    if "intel" in name or "코어 i" in name or "i3-" in name or "i5-" in name:
        m = INTEL_CPU_RE.search(name)
        if not m:
            return "intel_unknown", None
        line_digit = m.group(1)            # '3','5','7','9'
        model_num = int(m.group(2))        # 14400, 12400 등
        # 12400 -> 12세대, 9600 -> 9세대 느낌으로 추정
        if model_num >= 10000:
            gen = int(str(model_num)[:2])
        else:
            gen = int(str(model_num)[0])
        brand_line = f"intel_i{line_digit}"
        return brand_line, gen

    # ---- AMD RYZEN 패턴 ----
    if "ryzen" in name or "라이젠" in name:
        # “라이젠5 7500F” 같은 형태에서 7500 뽑기
        m = RYZEN_CPU_RE.search(name)
        if not m:
            return "amd_ryzen", None
        model_num = int(m.group(1))        # 5600, 7500 등
        family = int(str(model_num)[0])    # 5600 -> 5, 7500 -> 7
        # 라인(5/7/9)은 이름 안에 들어있는 숫자에서 대충 추정
        if "5" in name:
            brand_line = "amd_ryzen5"
        elif "7" in name:
            brand_line = "amd_ryzen7"
        elif "9" in name:
            brand_line = "amd_ryzen9"
        else:
            brand_line = "amd_ryzen"
        return brand_line, family

    return None, None

def cpu_meets_mid_gaming(cpu: Dict[str, Any]) -> bool:
    """
    110~160만 mid-gaming 최소 CPU:
      - 인텔: i5 이상, 12세대 이상
      - AMD : Ryzen5 이상, 5000번대 이상
    """
    name = (cpu.get("name") or "").lower()

    # 1) 완전 저가 라인 컷
    bad_keywords = [
        "i3", "펜티엄", "pentium", "셀러론", "celeron",
        "ryzen 3", "ryzen3", "라이젠3",
    ]
    if any(k in name for k in bad_keywords):
        return False

    # 2) 모델 번호에서 세대 추정
    m = re.search(r"(\d{4,5})", name)
    if not m:
        # 숫자를 못 찾으면 일단 통과시키거나, 반대로 보수적으로 컷할지 결정
        return True

    num = int(m.group(1))

    # AMD: 5600, 7500 등 → 첫 자리로 세대 감
    if "ryzen" in name or "라이젠" in name:
        # 3600, 2600 같은 3/2세대는 컷
        if num < 5000:
            return False
        return True

    # Intel: 10105, 12400, 14600 등
    if "i5" in name or "i7" in name or "i9" in name or "ultra 5" in name:
        # 10105F, 9400F 같은 11세대 이전 컷
        if num < 12000:
            return False
        return True

    # 그 외 인텔 i3 계열은 이미 위에서 컷, 나머지는 대충 패스
    return True

MID_GAMING_GPU_KEYWORDS = [
    "rtx 3050",   # 애매하면 빼도 됨
    "rtx 3060",
    "rtx 4060",
    "rtx 4060 ti",
    "rtx 5060",
]


def is_mid_gaming_gpu(gpu: Dict[str, Any]) -> bool:
    """
    110~160만 게이밍용 최소 GPU 기준:
      - RTX 3050~4060Ti/5060급 이상
      - 정확성은 나중에 키워드 테이블에서 조정
    """
    chip = (_get(gpu, "specs", "chipset") or gpu.get("name") or "").lower()
    # 공백 정규화
    chip = chip.replace("ti", " ti")  # "4060ti" 케이스 대비용

    return any(key in chip for key in MID_GAMING_GPU_KEYWORDS)

def gpu_meets_mid_gaming(gpu: Dict[str, Any]) -> bool:
    if not is_mid_gaming_gpu(gpu):
        return False

    vram = _get(gpu, "specs", "vram_gb", default=None)
    if isinstance(vram, (int, float)) and vram < 8:
        return False

    tbp = _get(gpu, "specs", "tbp_w", default=None)
    if tbp is None:
        tbp = _get(gpu, "specs", "power_draw_watt", default=None)
    if isinstance(tbp, (int, float)) and tbp < 130:
        return False

    return True

def _get_int(d: dict, *path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    try:
        return int(cur)
    except Exception:
        return default


def cpu_meets_min(cpu: dict, purpose: str) -> bool:
    from app.services.scorer.profiles import MIN_REQUIREMENTS
    p = purpose.lower()
    req = MIN_REQUIREMENTS.get(p, MIN_REQUIREMENTS["office_basic"]).get("cpu", {})

    min_cores = req.get("min_cores")
    if min_cores is not None:
        cores = _get_int(cpu, "specs", "cores", default=None)
        if cores is None or cores < min_cores:
            return False

    # 필요하면 threads, boost_ghz 등도 추가
    return True


def gpu_meets_min(gpu: dict, purpose: str) -> bool:
    from app.services.scorer.profiles import MIN_REQUIREMENTS
    p = purpose.lower()
    req = MIN_REQUIREMENTS.get(p, MIN_REQUIREMENTS["office_basic"]).get("gpu", {})

    min_vram = req.get("min_vram_gb")
    if min_vram is not None:
        vram = _get_int(gpu, "specs", "vram_gb", default=None)
        if vram is None or vram < min_vram:
            return False

    min_tbp = req.get("min_tbp_w")
    if min_tbp is not None:
        tbp = _get_int(gpu, "specs", "tbp_w", default=None)
        if tbp is None:
            tbp = _get_int(gpu, "specs", "power_draw_watt", default=None)
        if tbp is None or tbp < min_tbp:
            return False

    return True