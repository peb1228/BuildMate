# app/services/budget.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class BudgetBand:
    """
    예산 구간별 메인 부품 기준치.
    - purpose: gaming_entry / gaming_mid / gaming_high / gaming_ultra
    - min_budget, max_budget: 이 band가 적용되는 전체 PC 예산 범위
    - cpu_max_price, gpu_max_price: CPU/GPU 가격 상한(핵심 티어 고정 용도)
    - ram_min_gb, ssd_min_gb, psu_min_watt: 나머지 부품의 최소 스펙 기준
    - cooler_min_tdp_w: 쿨러가 감당해야 하는 최소 TDP (없으면 None)
    """
    purpose: str
    name: str
    min_budget: int
    max_budget: int
    
    # --- Normal caps (모든 카테고리) ---
    cpu_max_price: int
    gpu_max_price: int
    mb_max_price: int
    psu_max_price: int
    case_max_price: int
    ram_max_price: int
    ssd_max_price: int
    cooler_max_price: int

    # --- Upper caps (업그레이드 빌드용 3종) ---
    mb_upper_price: int
    psu_upper_price: int
    case_upper_price: int
    
    # 최소 스펙
    ram_min_gb: int
    ssd_min_gb: int
    psu_min_watt: int
    cooler_min_tdp_w: Optional[int] = None

    def contains(self, budget: int) -> bool:
        return self.min_budget <= budget <= self.max_budget


# ------------------------------------------------------------------------
# 🎮 1) GAMING
# ------------------------------------------------------------------------

GAMING_ENTRY_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="gaming_entry",
        name="entry_low",
        min_budget=700_000,
        max_budget=900_000,

        cpu_max_price=130_000,
        gpu_max_price=200_000,

        ram_min_gb=16,
        ssd_min_gb=500,
        psu_min_watt=500,
        cooler_min_tdp_w=100,

        mb_max_price=90_000,
        mb_upper_price=130_000,        # upgrade용

        psu_max_price=60_000,
        psu_upper_price=90_000,

        case_max_price=50_000,
        case_upper_price=80_000,

        ram_max_price=70_000,          # 16GB
        ssd_max_price=80_000,          # 500GB~1TB
        cooler_max_price=60_000
    ),

    BudgetBand(
        purpose="gaming_entry",
        name="entry_high",
        min_budget=900_000,
        max_budget=1_100_000,

        cpu_max_price=150_000,
        gpu_max_price=260_000,

        ram_min_gb=16,
        ssd_min_gb=500,
        psu_min_watt=550,
        cooler_min_tdp_w=120,

        mb_max_price=110_000,
        mb_upper_price=160_000,

        psu_max_price=70_000,
        psu_upper_price=100_000,

        case_max_price=60_000,
        case_upper_price=90_000,

        ram_max_price=80_000,
        ssd_max_price=100_000,
        cooler_max_price=70_000
    ),
]



GAMING_MID_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="gaming_mid",
        name="mid_low",
        min_budget=1_100_000,
        max_budget=1_350_000,

        cpu_max_price=200_000,
        gpu_max_price=350_000,

        ram_min_gb=16,
        ssd_min_gb=500,
        psu_min_watt=600,
        cooler_min_tdp_w=120,

        mb_max_price=130_000,
        mb_upper_price=180_000,

        psu_max_price=80_000,
        psu_upper_price=120_000,

        case_max_price=70_000,
        case_upper_price=110_000,

        ram_max_price=100_000,
        ssd_max_price=130_000,
        cooler_max_price=80_000,
    ),

    BudgetBand(
        purpose="gaming_mid",
        name="mid_high",
        min_budget=1_350_000,
        max_budget=1_600_000,

        cpu_max_price=250_000,
        gpu_max_price=450_000,

        ram_min_gb=16,
        ssd_min_gb=1_000,
        psu_min_watt=650,
        cooler_min_tdp_w=150,

        mb_max_price=150_000,
        mb_upper_price=210_000,

        psu_max_price=90_000,
        psu_upper_price=130_000,

        case_max_price=80_000,
        case_upper_price=120_000,

        ram_max_price=120_000,
        ssd_max_price=150_000,
        cooler_max_price=100_000,
    ),
]



GAMING_HIGH_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="gaming_high",
        name="high_low",
        min_budget=1_600_000,
        max_budget=1_900_000,

        cpu_max_price=330_000,
        gpu_max_price=750_000,

        ram_min_gb=32,
        ssd_min_gb=1_000,
        psu_min_watt=750,
        cooler_min_tdp_w=200,

        mb_max_price=200_000,
        mb_upper_price=300_000,

        psu_max_price=120_000,
        psu_upper_price=180_000,

        case_max_price=100_000,
        case_upper_price=150_000,

        ram_max_price=160_000,
        ssd_max_price=180_000,
        cooler_max_price=150_000
    ),

    BudgetBand(
        purpose="gaming_high",
        name="high_high",
        min_budget=1_900_000,
        max_budget=2_300_000,

        cpu_max_price=400_000,
        gpu_max_price=950_000,

        ram_min_gb=32,
        ssd_min_gb=1_000,
        psu_min_watt=800,
        cooler_min_tdp_w=220,

        mb_max_price=250_000,
        mb_upper_price=350_000,

        psu_max_price=150_000,
        psu_upper_price=220_000,

        case_max_price=120_000,
        case_upper_price=170_000,

        ram_max_price=180_000,
        ssd_max_price=200_000,
        cooler_max_price=170_000,
    ),
]



GAMING_ULTRA_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="gaming_ultra",
        name="ultra_low",
        min_budget=2_300_000,
        max_budget=2_800_000,

        cpu_max_price=600_000,
        gpu_max_price=1_100_000,

        ram_min_gb=32,
        ssd_min_gb=1_000,
        psu_min_watt=850,
        cooler_min_tdp_w=250,

        mb_max_price=300_000,
        mb_upper_price=400_000,

        psu_max_price=170_000,
        psu_upper_price=260_000,

        case_max_price=150_000,
        case_upper_price=220_000,

        ram_max_price=200_000,
        ssd_max_price=230_000,
        cooler_max_price=200_000,
    ),

    BudgetBand(
        purpose="gaming_ultra",
        name="ultra_high",
        min_budget=2_800_000,
        max_budget=3_300_000,

        cpu_max_price=750_000,
        gpu_max_price=1_400_000,

        ram_min_gb=64,
        ssd_min_gb=1_000,
        psu_min_watt=1000,
        cooler_min_tdp_w=280,

        mb_max_price=350_000,
        mb_upper_price=500_000,

        psu_max_price=200_000,
        psu_upper_price=300_000,

        case_max_price=180_000,
        case_upper_price=260_000,

        ram_max_price=300_000,
        ssd_max_price=300_000,
        cooler_max_price=250_000,
    ),
]


# ------------------------------------------------------------------------
# 🧑‍💼 2) OFFICE
# ------------------------------------------------------------------------

OFFICE_BASIC_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="office_basic",
        name="basic_low",
        min_budget=400_000,
        max_budget=550_000,

        cpu_max_price=130_000,
        gpu_max_price=0,  # 내장 GPU
        ram_min_gb=8,
        ssd_min_gb=250,
        psu_min_watt=350,

        mb_max_price=70_000,
        mb_upper_price=100_000,

        psu_max_price=40_000,
        psu_upper_price=60_000,

        case_max_price=40_000,
        case_upper_price=60_000,

        ram_max_price=40_000,
        ssd_max_price=60_000,
        cooler_max_price=30_000,
    ),

    BudgetBand(
        purpose="office_basic",
        name="basic_high",
        min_budget=550_000,
        max_budget=700_000,

        cpu_max_price=120_000,
        gpu_max_price=0,
        ram_min_gb=16,
        ssd_min_gb=500,
        psu_min_watt=400,

        mb_max_price=80_000,
        mb_upper_price=110_000,

        psu_max_price=50_000,
        psu_upper_price=70_000,

        case_max_price=50_000,
        case_upper_price=70_000,

        ram_max_price=60_000,
        ssd_max_price=80_000,
        cooler_max_price=40_000,
    ),
]



OFFICE_HEAVY_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="office_heavy",
        name="heavy_low",
        min_budget=700_000,
        max_budget=900_000,

        cpu_max_price=150_000,
        gpu_max_price=0,
        ram_min_gb=16,
        ssd_min_gb=500,
        psu_min_watt=450,

        mb_max_price=90_000,
        mb_upper_price=130_000,

        psu_max_price=60_000,
        psu_upper_price=90_000,

        case_max_price=60_000,
        case_upper_price=90_000,

        ram_max_price=80_000,
        ssd_max_price=100_000,
        cooler_max_price=60_000,
    ),

    BudgetBand(
        purpose="office_heavy",
        name="heavy_high",
        min_budget=900_000,
        max_budget=1_200_000,

        cpu_max_price=200_000,
        gpu_max_price=0,
        ram_min_gb=32,
        ssd_min_gb=1000,
        psu_min_watt=500,

        mb_max_price=110_000,
        mb_upper_price=160_000,

        psu_max_price=70_000,
        psu_upper_price=100_000,

        case_max_price=70_000,
        case_upper_price=110_000,

        ram_max_price=120_000,
        ssd_max_price=130_000,
        cooler_max_price=70_000,
    ),
]


# ------------------------------------------------------------------------
# 🎨 3) CREATOR (포토샵 / 프리미어 / 4K 영상 / AI 제외)
# ------------------------------------------------------------------------

CREATOR_LOW_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="creator",
        name="creator",
        min_budget=1_200_000,
        max_budget=1_600_000,

        cpu_max_price=250_000,
        gpu_max_price=400_000,

        ram_min_gb=32,
        ssd_min_gb=1_000,
        psu_min_watt=650,
        cooler_min_tdp_w=150,

        mb_max_price=150_000,
        mb_upper_price=220_000,

        psu_max_price=90_000,
        psu_upper_price=130_000,

        case_max_price=80_000,
        case_upper_price=120_000,

        ram_max_price=140_000,
        ssd_max_price=160_000,
        cooler_max_price=120_000,
    )
]


CREATOR_HIGH_BANDS: List[BudgetBand] = [
    BudgetBand(
        purpose="creator_heavy",
        name="creator_heavy",
        min_budget=1_600_000,
        max_budget=2_300_000,

        cpu_max_price=400_000,
        gpu_max_price=650_000,

        ram_min_gb=32,
        ssd_min_gb=1_000,
        psu_min_watt=750,
        cooler_min_tdp_w=200,

        mb_max_price=180_000,
        mb_upper_price=260_000,

        psu_max_price=120_000,
        psu_upper_price=180_000,

        case_max_price=100_000,
        case_upper_price=150_000,

        ram_max_price=160_000,
        ssd_max_price=180_000,
        cooler_max_price=150_000,
    )
]


# 전체 purpose → band 리스트 매핑
ALL_BANDS: List[BudgetBand] = (
    GAMING_ENTRY_BANDS
    + GAMING_MID_BANDS
    + GAMING_HIGH_BANDS
    + GAMING_ULTRA_BANDS
    + OFFICE_BASIC_BANDS
    + OFFICE_HEAVY_BANDS
    + CREATOR_LOW_BANDS
    + CREATOR_HIGH_BANDS
)

def adjust_purpose_for_budget(raw_purpose: str, budget: int | None) -> str:
    """
    예산에 비해 purpose가 너무 낮거나 높을 때 보정.
    - gaming / office / creator 전부 band 기준으로 정리.
    """
    p = (raw_purpose or "").lower()
    if budget is None:
        return p

    # --- gaming ---
    if p.startswith("gaming"):
        if budget < 1_100_000:
            return "gaming_entry"
        if budget < 1_600_000:
            return "gaming_mid"
        if budget < 2_300_000:
            return "gaming_high"
        return "gaming_ultra"

    # --- office ---
    if p.startswith("office"):
        # 80만원 미만: basic, 이상: heavy 쪽으로 유도
        if budget < 700_000:
            return "office_basic"
        return "office_heavy"

    # --- creator ---
    if p.startswith("creator"):
        if budget < 1_600_000:
            return "creator"
        return "creator_heavy"

    # 나중에 ai, server 등 확장 가능
    return p


def find_budget_band(purpose: str, budget: int | None) -> BudgetBand | None:
    """
    purpose + 예산으로 BudgetBand 찾기.
    없으면 None.
    """
    if budget is None:
        return None
    p = (purpose or "").lower()
    for band in ALL_BANDS:
        if band.purpose == p and band.contains(budget):
            return band
    return None