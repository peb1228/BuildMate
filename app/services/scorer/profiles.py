from __future__ import annotations

"""
스코어링 프로파일 정의

PROFILES[purpose][category] = { feature_name: weight, ... }

- purpose 예시:
  - "gaming_entry" : 입문/학생용 게이밍 PC (가성비·전력 중시)
  - "gaming_mid"   : 일반 게이머용 (FHD/144Hz)
  - "gaming_high"  : 고급 게이머용 (QHD/4K, 고주사율)
  - "office_basic" : 웹/문서/인강 위주
  - "office_heavy" : 개발/멀티태스킹/가벼운 작업 등
  - "creator"      : 영상/디자인/콘텐츠 제작
  - "ai"           : 모델 학습/추론용

- 카테고리:
  "cpu", "gpu", "ram", "ssd",
  "psu", "mb", "case", "cooler", "hdd"

주의:
- weight는 대략 합이 1 근처지만, 꼭 그럴 필요는 없음.
- penalty 계열(feature 이름에 *_penalty, noise_db, length_penalty 등)은
  일반적으로 음수 weight로 두어 불리하게 반영.
"""

PROFILES: dict[str, dict[str, dict[str, float]]] = {

    # -----------------------------
    # 1) 입문/학생용 게이밍 PC
    # -----------------------------
    "gaming_entry": {
        # CPU: 지나친 오버스펙보다는 가성비 + 저전력 + iGPU 있으면 플러스
        "cpu": {
            "price_perf": 0.50,      # 가성비
            "cores": 0.15,
            "base_clock_mhz": 0.10,
            "l3_cache_mb": 0.10,
            "tdp_penalty": -0.10,    # 전력 과한 건 -점
            "igpu_bonus": 0.05,      # 내장그래픽 있으면 가벼운 게임/영상에 도움
        },
        # GPU: FHD에서 적당히 돌아갈 수준, vram은 6~8GB 이상이면 좋음
        "gpu": {
            "price_perf": 0.45,
            "vram_gb": 0.20,
            "perf_proxy": 0.25,      # 벤치마크 혹은 대충의 성능 지표
            "tbp_penalty": -0.05,    # 전력 너무 큰 건 약간 감점
            "length_penalty": -0.05,
            "resolution_bench": 1.0,
        },
        # RAM: 16~32GB 위주, 용량이 제일 중요
        "ram": {
            "capacity_gb": 0.50,
            "ram_speed_mt": 0.10,
            "price_perf": 0.40,
        },
        # SSD: 500GB~1TB 정도, 가성비 중심
        "ssd": {
            "price_perf": 0.50,
            "capacity_gb": 0.30,
            "read_mb_s": 0.20,
        },
        # PSU: 충분한 와트 + 가성비, 너무 저가/저와트는 규칙엔진에서 걸러짐
        "psu": {
            "price_perf": 0.60,
            "wattage_w": 0.40,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        # MB: 확장성 최소 확보 + 가성비
        "mb": {
            "price_perf": 0.60,
            "max_ram_gb": 0.20,      # 최대 지원 램 용량
            "m2_slots": 0.20,        # M.2 슬롯 개수(있다면)
        },
        # CASE: 가성비 + 기본 호환성
        "case": {
            "price_perf": 0.70,
            "gpu_max_length_mm": 0.15,
            "cooler_clearance_mm": 0.15,
        },
        # COOLER: 소음/가격 위주, TDP도 조금 본다
        "cooler": {
            "price_perf": 0.60,
            "noise_db": -0.30,       # 조용할수록 좋게
            "tdp_w": 0.10,
        },
        # HDD: 입문 티어에서 필수는 아니지만, 있으면 용량 위주로 약간 반영
        "hdd": {
            "capacity_gb": 0.70,
            "price_perf": 0.30,
        },
    },

    # -----------------------------
    # 2) 일반 게이머용 PC
    # -----------------------------
    "gaming_mid": {
        "cpu": {
            "cores": 0.25,
            "base_clock_mhz": 0.20,
            "price_perf": 0.20,
            "tdp_penalty": -0.10,
            "l3_cache_mb": 0.10,
        },
        "gpu": {
            "price_perf": 0.2,
            "vram_gb": 0.25,
            "perf_proxy": 0.40,
            "tbp_penalty": -0.05,
            "length_penalty": -0.10,
            "resolution_bench": 1.0,
        },
        "ram": {
            "capacity_gb": 0.30,
            "ram_speed_mt": 0.20,
            "price_perf": 0.50,
        },
        "ssd": {
            "read_mb_s": 0.25,
            "write_mb_s": 0.25,
            "capacity_gb": 0.25,
            "price_perf": 0.25,
        },
        "psu": {
            "wattage_w": 0.50,       # 중상급 GPU 대비 넉넉한 용량
            "price_perf": 0.50,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.50,
            "max_ram_gb": 0.25,
            "m2_slots": 0.25,
        },
        "case": {
            "gpu_max_length_mm": 0.30,
            "cooler_clearance_mm": 0.20,
            "price_perf": 0.50,
        },
        "cooler": {
            "tdp_w": 0.40,
            "noise_db": -0.25,
            "price_perf": 0.35,
        },
        "hdd": {
            "capacity_gb": 0.65,
            "price_perf": 0.35,
        },
    },

    # -----------------------------
    # 3) 고급 게이머 / 하이엔드
    # -----------------------------
    "gaming_high": {
        "cpu": {
            "cores": 0.30,
            "base_clock_mhz": 0.25,
            "price_perf": 0.25,
            "tdp_penalty": -0.05,
            "l3_cache_mb": 0.15,
        },
        "gpu": {
            "price_perf": 0.2,
            "vram_gb": 0.30,
            "perf_proxy": 0.40,
            "tbp_penalty": -0.05,
            "resolution_bench": 1.0,
        },
        "ram": {
            "capacity_gb": 0.30,
            "ram_speed_mt": 0.20,
            "price_perf": 0.50,
        },
        "ssd": {
            "read_mb_s": 0.30,
            "write_mb_s": 0.30,
            "capacity_gb": 0.20,
            "price_perf": 0.20,
        },
        "psu": {
            "wattage_w": 0.60,
            "price_perf": 0.40,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.40,
            "max_ram_gb": 0.30,
            "m2_slots": 0.30,
        },
        "case": {
            "gpu_max_length_mm": 0.35,
            "cooler_clearance_mm": 0.25,
            "price_perf": 0.40,
        },
        "cooler": {
            "tdp_w": 0.50,
            "noise_db": -0.20,
            "price_perf": 0.30,
        },
        "hdd": {
            "capacity_gb": 0.60,
            "price_perf": 0.40,
        },
    },
    
    # -----------------------------
    # 4) 고급 게이머 / 하이엔드
    # -----------------------------
    "gaming_ultra": {
        "cpu": {
            "cores": 0.30,
            "base_clock_mhz": 0.25,
            "price_perf": 0.25,
            "tdp_penalty": -0.05,
            "l3_cache_mb": 0.15,
        },
        "gpu": {
            "price_perf": 0.1,
            "vram_gb": 0.30,
            "perf_proxy": 0.40,
            "tbp_penalty": -0.05,
            "resolution_bench": 1.0,
        },
        "ram": {
            "capacity_gb": 0.30,
            "ram_speed_mt": 0.20,
            "price_perf": 0.50,
        },
        "ssd": {
            "read_mb_s": 0.30,
            "write_mb_s": 0.30,
            "capacity_gb": 0.20,
            "price_perf": 0.20,
        },
        "psu": {
            "wattage_w": 0.60,
            "price_perf": 0.40,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.40,
            "max_ram_gb": 0.30,
            "m2_slots": 0.30,
        },
        "case": {
            "gpu_max_length_mm": 0.35,
            "cooler_clearance_mm": 0.25,
            "price_perf": 0.40,
        },
        "cooler": {
            "tdp_w": 0.50,
            "noise_db": -0.20,
            "price_perf": 0.30,
        },
        "hdd": {
            "capacity_gb": 0.60,
            "price_perf": 0.40,
        },
    },

    # -----------------------------
    # 4) 기본 사무/인강용
    # -----------------------------
    "office_basic": {
        "cpu": {
            "price_perf": 0.70,
            "tdp_penalty": -0.15,
            "igpu_bonus": 0.50,      # 내장그래픽 필수에 가깝게
        },
        "gpu": {
            "perf_proxy": 0.10,
            "price_perf": 0.70,
            "tbp_penalty": -0.20,
        },
        "ram": {
            "capacity_gb": 0.40,
            "price_perf": 0.60,
        },
        "ssd": {
            "read_mb_s": 0.20,
            "price_perf": 0.80,
        },
        "psu": {
            "wattage_w": 0.30,
            "price_perf": 0.70,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.70,
            "max_ram_gb": 0.20,
        },
        "case": {
            "price_perf": 0.80,
        },
        "cooler": {
            "noise_db": -0.40,       # 조용한 쿨러 선호
            "price_perf": 0.60,
        },
        "hdd": {
            "capacity_gb": 0.50,
            "price_perf": 0.50,
        },
    },

    # -----------------------------
    # 5) heavy office (개발/멀티태스킹)
    # -----------------------------
    "office_heavy": {
        "cpu": {
            "cores": 0.25,
            "threads": 0.15,
            "price_perf": 0.40,
            "tdp_penalty": -0.10,
            "l3_cache_mb": 0.10,
        },
        "gpu": {
            "perf_proxy": 0.15,
            "price_perf": 0.60,
            "tbp_penalty": -0.15,
            "resolution_bench": 1.0,
        },
        "ram": {
            "capacity_gb": 0.50,
            "ram_speed_mt": 0.10,
            "price_perf": 0.40,
        },
        "ssd": {
            "read_mb_s": 0.30,
            "write_mb_s": 0.20,
            "price_perf": 0.50,
        },
        "psu": {
            "wattage_w": 0.40,
            "price_perf": 0.60,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.55,
            "max_ram_gb": 0.25,
            "m2_slots": 0.20,
        },
        "case": {
            "price_perf": 0.70,
        },
        "cooler": {
            "tdp_w": 0.30,
            "noise_db": -0.30,
            "price_perf": 0.40,
        },
        "hdd": {
            "capacity_gb": 0.55,
            "price_perf": 0.45,
        },
    },

    # -----------------------------
    # 6) Creator (영상/디자인/편집)
    # -----------------------------
    "creator": {
        "gpu": {
            "vram_gb": 0.30,         # VRAM 매우 중요
            "perf_proxy": 0.40,
            "tbp_penalty": -0.10,
            "resolution_bench": 1.0,
        },
        "cpu": {
            "cores": 0.30,
            "threads": 0.20,
            "price_perf": 0.30,
            "tdp_penalty": -0.05,
            "l3_cache_mb": 0.10,
        },
        "ram": {
            "capacity_gb": 0.60,
            "ram_speed_mt": 0.10,
            "price_perf": 0.30,
        },
        "ssd": {
            "read_mb_s": 0.30,
            "write_mb_s": 0.30,
            "capacity_gb": 0.20,
            "price_perf": 0.20,
        },
        "psu": {
            "wattage_w": 0.50,
            "price_perf": 0.50,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.45,
            "max_ram_gb": 0.30,
            "m2_slots": 0.25,
        },
        "case": {
            "gpu_max_length_mm": 0.30,
            "cooler_clearance_mm": 0.20,
            "price_perf": 0.50,
        },
        "cooler": {
            "tdp_w": 0.40,
            "noise_db": -0.30,
            "price_perf": 0.30,
        },
        "hdd": {
            "capacity_gb": 0.70,     # 원본 데이터/소스 파일 저장용
            "price_perf": 0.30,
        },
    },

    # -----------------------------
    # 7) AI 작업용
    # -----------------------------
    "ai": {
        "gpu": {
            "vram_gb": 0.35,
            "perf_proxy": 0.50,
            "tbp_penalty": -0.05,
            "length_penalty": -0.10,
        },
        "cpu": {
            "cores": 0.30,
            "threads": 0.20,
            "price_perf": 0.35,
            "tdp_penalty": -0.05,
            "l3_cache_mb": 0.10,
        },
        "ram": {
            "capacity_gb": 0.50,
            "ram_speed_mt": 0.20,
            "price_perf": 0.30,
        },
        "ssd": {
            "read_mb_s": 0.30,
            "write_mb_s": 0.30,
            "capacity_gb": 0.20,
            "price_perf": 0.20,
        },
        "psu": {
            "wattage_w": 0.60,       # 고와트 GPU 대비 넉넉한 용량
            "price_perf": 0.40,
            "headroom_weight": 0.5,
            "closeness": 0.3,
        },
        "mb": {
            "price_perf": 0.40,
            "max_ram_gb": 0.30,
            "m2_slots": 0.30,
        },
        "case": {
            "gpu_max_length_mm": 0.35,
            "cooler_clearance_mm": 0.25,
            "price_perf": 0.40,
        },
        "cooler": {
            "tdp_w": 0.50,
            "noise_db": -0.20,
            "price_perf": 0.30,
        },
        "hdd": {
            "capacity_gb": 0.70,
            "price_perf": 0.30,
        },
    },
}

MIN_REQUIREMENTS = {
    "office_basic": {
        "cpu": {
            "min_cores": 4,
        },
        "gpu": {
            # 내장 GPU 허용 → 별도 조건 없음
        },
    },
    "office_heavy": {
        "cpu": {
            "min_cores": 4,
        },
        "gpu": {
            # 내장 GPU 허용 → 별도 조건 없음
        },
    },
    "gaming_entry": {
        "cpu": {
            "min_cores": 6,
        },
        "gpu": {
            "min_vram_gb": 8,
            "min_tbp_w": 60,
        },
    },
    "gaming_mid": {
        "cpu": {
            "min_cores": 6,
        },
        "gpu": {
            "min_vram_gb": 8,
            "min_tbp_w": 130,
        },
    },
    "gaming_high": {
        "cpu": {
            "min_cores": 6,
        },
        "gpu": {
            "min_vram_gb": 8,
            "min_tbp_w": 200,
        },
    },
    "gaming_ultra": {
        "cpu": {
            "min_cores": 6,
        },
        "gpu": {
            "min_vram_gb": 8,
            "min_tbp_w": 200,
        },
    },
    "creator": {
        "cpu": {
            "min_cores": 8,
        },
        "gpu": {
            "min_vram_gb": 12,
        },
    }
}

# ---------------------------------------
# (선택) 기존 단순 purpose에 대한 alias
# - slots.purpose가 여전히 "gaming"/"office"로만 나오는 경우 대비
# ---------------------------------------

ALIAS_PURPOSE_MAP = {
    "gaming": "gaming_mid",
    "office": "office_basic",
    "general": "office_basic",
}

def resolve_purpose(purpose: str) -> str:
    """
    외부에서 들어온 purpose 문자열을 내부 프로파일 키로 매핑.
    core/select에서 사용하든, slots → scoring 사이 어딘가에서 사용하든 자유.
    """
    p = (purpose or "").lower()
    return ALIAS_PURPOSE_MAP.get(p, p)