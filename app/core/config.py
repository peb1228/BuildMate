from pydantic import BaseModel
from functools import lru_cache

class Settings(BaseModel):
    soft_budget_pct: float = 0.10  # 예산 탄력 기본 10%
    beam_width: int = 50          # 빔서치 폭
    topk_default: int = 6         # 카테고리별 Top-K 기본값

@lru_cache
def get_settings() -> Settings:
    return Settings()