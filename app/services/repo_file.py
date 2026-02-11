from __future__ import annotations
import json
from typing import Dict, List, Any

CAT_MAP = {
    "motherboard": "mb",
    "mainboard": "mb",
    "power": "psu",
    "power_supply": "psu",
    "chassis": "case",
    "graphics": "gpu",
    }

class FileCatalogRepo:
    """
    파일 기반 카탈로그 로더.
    - data/gold/catalog.jsonl 을 읽어서 {category: [item, ...]} 형태로 반환
    """

    def __init__(self, path: str = "data/gold/catalog.jsonl"):
        self.path = path
        self._cache: Dict[str, List[dict]] | None = None

    def load(self, use_cache: bool = True) -> Dict[str, List[dict]]:
        """
        catalog.jsonl 파일을 읽어서 category별로 그룹핑된 dict로 반환
        """
        if use_cache and self._cache is not None:
            return self._cache

        catalog: Dict[str, List[dict]] = {}
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        item = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    cat = (item.get("category") or "").strip().lower()
                    cat = CAT_MAP.get(cat, cat)
                    if not cat:
                        continue
                    catalog.setdefault(cat, []).append(item)
        except FileNotFoundError:
            raise RuntimeError(f"❌ catalog 파일을 찾을 수 없습니다: {self.path}")

        self._cache = catalog
        return catalog

    def reload(self) -> Dict[str, List[dict]]:
        """캐시 무시하고 파일을 다시 읽음"""
        self._cache = None
        return self.load(use_cache=False)