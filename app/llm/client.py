from functools import lru_cache
from openai import AsyncOpenAI
from app.core.settings import get_settings

@lru_cache(maxsize=1)
def get_llm_client() -> AsyncOpenAI:
    settings = get_settings()
    return AsyncOpenAI(api_key=settings.openai_api_key)