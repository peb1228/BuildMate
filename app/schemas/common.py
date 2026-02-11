from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class Purpose(str, Enum):
    gaming = "gaming"
    creator = "creator"
    mixed = "mixed"

class Offer(BaseModel):
    price: int
    url: str
    in_stock: bool = True

class Item(BaseModel):
    id: int
    category: str
    name: str
    brand: str
    specs: Dict[str, Any] = Field(default_factory=dict)
    offer: Offer

class Build(BaseModel):
    build_id: str
    items: List[Item]
    total_price: int
    score: float
    explain: List[str] = Field(default_factory=list)
    tradeoffs: List[str] = Field(default_factory=list)