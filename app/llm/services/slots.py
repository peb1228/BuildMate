# app/llm/services/slots.py
import json
import os
from openai import AsyncOpenAI

SYSTEM_PROMPT = (
    "너는 PC 부품 추천용 슬롯 추출기다. "
    "사용자 한국어 입력에서 다음 정보를 JSON으로만 추출하라:\n"
    "- purpose: 사용 목적 (예: gaming_entry, gaming_mid, gaming_high, office_basic, office_heavy, creator 등)\n"
    "- budget: 예산 (정수, 없으면 null)\n"
    "- soft_budget_pct: 예산 허용 오차율 (기본은 0%)\n"
    "- constraints: key-value 형태로 부가 제약사항. 소음을 신경쓴다면 silent를 true로"
    "예: {\"size\":\"atx\", \"brand\":\"intel\", \"silent\":true}\n"
    "- fixed_parts: 사용자가 이미 정한 부품명/카테고리 (예: {\"gpu\": \"RTX 4070\"})\n"
    "응답은 반드시 JSON 객체 하나만 포함해야 하며, 주석이나 추가 텍스트는 금지한다."
)

def get_openai_client() -> AsyncOpenAI:
    # OPENAI_API_KEY 는 환경변수로 설정되어 있어야 합니다.
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 환경변수가 설정되지 않았습니다.")
    return AsyncOpenAI(api_key=api_key)

# Chat Completions + json_object (광범위 호환)
async def extract_slots(client: AsyncOpenAI, text: str) -> dict:
    rsp = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    
    data = json.loads(rsp.choices[0].message.content)

    # 기본값 보정
    data.setdefault("purpose", "office_basic")
    data.setdefault("budget", 1000000)
    data.setdefault("soft_budget_pct", 0)
    data.setdefault("constraints", {})
    data.setdefault("priorities", [])
    data.setdefault("fixed_parts", {})
    return data