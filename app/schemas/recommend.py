from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from app.schemas.common import Purpose, Build

# app/schemas/recommend.py
from typing import Dict, List, Optional, Any

class RecommendRequest(BaseModel):
    purpose: str = Field(..., examples=["gaming", "creator", "general"])
    budget: int = Field(..., ge=0, examples=[1500000])
    soft_budget_pct: int = Field(10, ge=0, le=100, description="예산 초과 허용 %")
    constraints: Dict[str, Any] = Field(default_factory=dict, examples=[{"size":"atx"}])
    topk: Dict[str, int] = Field(default_factory=lambda: {"gpu": 5, "cpu": 5, "others": 3})
    diversify: bool = False
    beam_width: int = 50

class RuleIssue(BaseModel):
    severity: str
    code: str
    message: str
    penalty: float = 0.0

class BuildItem(BaseModel):
    id: int
    category: str
    name: str
    brand: str
    specs: Dict[str, Any]
    offer: Dict[str, Any]
    
class PricingItem(BaseModel):
    category: str
    name: str
    price: Optional[int] = None
    currency: str = "KRW"

class Pricing(BaseModel):
    items: List[PricingItem]
    subtotal: int
    total: int
    currency: str = "KRW"

class BuildResult(BaseModel):
    score: float
    total_price: int
    items: List[BuildItem]
    issues: List[RuleIssue] = []
    pricing: Optional[Pricing] = None

class RecommendResponse(BaseModel):
    results: List[BuildResult]