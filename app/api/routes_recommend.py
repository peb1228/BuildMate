from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, Optional, List

from app.services.recommend_service import recommend_chat, set_topk_map, set_topn, _get_service
from app.llm.services.slots import extract_slots, get_openai_client
from app.llm.services.explain import explain_builds

import time

router = APIRouter()


# ---------- 공통 모델 ----------

class ChatRecommendIn(BaseModel):
    text: str
    topk: Optional[Dict[str, int]] = {"cpu": 20, "mb": 20, "ram": 20, "gpu": 20, "*": 15}
    topn: Optional[int] = 3

class DirectSlotsRecommendIn(BaseModel):
    purpose: Optional[str] = None
    budget: Optional[int] = None
    soft_budget_pct: int = 10
    constraints: Dict[str, Any] = {}
    priorities: List[str] = []
    fixed_parts: Dict[str, Any] = {}

    topk: Optional[Dict[str, int]] = None
    topn: Optional[int] = None

class RecommendOut(BaseModel):
    slots: Dict[str, Any]
    meta: Dict[str, Any]
    builds: List[Dict[str, Any]]


class ExplainIn(BaseModel):
    slots: Dict[str, Any]
    builds: List[Dict[str, Any]]


class ExplainOut(BaseModel):
    explanations: List[str]
    
class PartialRecommendRequest(BaseModel):
    target_category: str
    fixed_build: Dict[str, Any] = {}        # CPU/GPU 비어 있으면 key 자체를 생략 가능
    slots: Dict[str, Any]                   # purpose, budget, constraints 등 기존 recommend와 동일 구조
    topk: Optional[int] = None              # 디폴트: service에서 알아서
    topn: Optional[int] = None              # 디폴트: service에서 알아서

class PartialRecommendOut(BaseModel):
    target_category: str
    remaining_budget: Optional[int]
    candidates: List[Dict[str, Any]]
    meta: Dict[str, Any]
    message: Optional[str] = None


# ---------- 내부 헬퍼: 추천 파이프라인만 수행 ----------

async def _run_recommend_pipeline(payload: ChatRecommendIn) -> RecommendOut:
    t0 = time.perf_counter()
    print("\n===== _run_recommend_pipeline START =====")

    # STEP 1: topk/topn 설정
    if payload.topk:
        set_topk_map(payload.topk)
    if payload.topn:
        set_topn(payload.topn)

    t1 = time.perf_counter()
    print(f"[TIME] after payload/topk/topn: {(t1 - t0)*1000:.1f} ms")

    # STEP 2: LLM → 슬롯 추출
    client = get_openai_client()
    t1_5 = time.perf_counter()
    slots = await extract_slots(client, payload.text)
    t2 = time.perf_counter()
    print(f"[TIME] extract_slots(): {(t2 - t1_5)*1000:.1f} ms")
    print(f"[DEBUG] slots: {slots}")

    # STEP 3: 규칙 기반 추천(동기)
    reco_start = time.perf_counter()
    reco = recommend_chat(slots)  # {"builds":[...], "meta":{...}}
    reco_end = time.perf_counter()
    print(f"[TIME] recommend_chat(): {(reco_end - reco_start)*1000:.1f} ms")

    builds = reco.get("builds", []) or []
    meta = reco.get("meta", {})

    print(f"[DEBUG] builds count: {len(builds)}")

    t_end = time.perf_counter()
    print(f"[TIME] _run_recommend_pipeline TOTAL: {(t_end - t0)*1000:.1f} ms")
    print("===== _run_recommend_pipeline END =====\n")

    return RecommendOut(slots=slots, meta=meta, builds=builds)

async def _run_recommend_pipeline_from_slots(payload: DirectSlotsRecommendIn) -> RecommendOut:
    t0 = time.perf_counter()
    print("\n===== _run_recommend_pipeline_from_slots START =====")

    # STEP 1: topk/topn 설정
    if payload.topk:
        set_topk_map(payload.topk)
    if payload.topn:
        set_topn(payload.topn)

    t1 = time.perf_counter()
    print(f"[TIME] after payload/topk/topn: {(t1 - t0)*1000:.1f} ms")

    # STEP 2: slots는 이미 스프링에서 만들어서 넘겨준 것
    slots = {
        "purpose": payload.purpose,
        "budget": payload.budget,
        "soft_budget_pct": payload.soft_budget_pct,
        "constraints": payload.constraints or {},
        "priorities": payload.priorities or [],
        "fixed_parts": payload.fixed_parts or {},
    }
    print(f"[DEBUG] slots(from client): {slots}")

    # STEP 3: 규칙 기반 추천(동기)
    reco_start = time.perf_counter()
    reco = recommend_chat(slots)
    reco_end = time.perf_counter()
    print(f"[TIME] recommend_chat(): {(reco_end - reco_start)*1000:.1f} ms")

    builds = reco.get("builds", []) or []
    meta = reco.get("meta", {})

    print(f"[DEBUG] builds count: {len(builds)}")

    t_end = time.perf_counter()
    print(f"[TIME] _run_recommend_pipeline_from_slots TOTAL: {(t_end - t0)*1000:.1f} ms")
    print("===== _run_recommend_pipeline_from_slots END =====\n")

    return RecommendOut(slots=slots, meta=meta, builds=builds)

# ---------- 1) 추천만 하는 엔드포인트 (/recommend) ----------

@router.post("/recommend", response_model=RecommendOut)
async def recommend_endpoint(payload: ChatRecommendIn):
    """
    텍스트 입력 → 슬롯 추출 → 규칙 기반 추천만 수행.
    LLM 설명은 포함하지 않음.
    """
    try:
        return await _run_recommend_pipeline(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
# ---------- 1-1) 멀티턴용 추천 (/recommend-multi) ----------

@router.post("/recommend-multi", response_model=RecommendOut)
async def recommend_from_slots_endpoint(payload: DirectSlotsRecommendIn):
    """
    이미 멀티턴 LLM/프론트에서 슬롯을 다 채운 상태에서 직접 추천만 수행하는 엔드포인트.
    텍스트 파싱 없이 규칙 기반 추천만 수행.
    """
    try:
        return await _run_recommend_pipeline_from_slots(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

# ---------- 2) 설명만 하는 엔드포인트 (/explain) ----------

@router.post("/explain", response_model=ExplainOut)
async def explain_endpoint(payload: ExplainIn):
    """
    슬롯 + 빌드 리스트 → 빌드별 LLM 설명만 생성.
    /recommend 응답을 받아서 프론트에서 골라 보내는 용도.
    """
    t0 = time.perf_counter()
    print("\n===== /explain START =====")

    try:
        client = get_openai_client()
        exp_start = time.perf_counter()
        exps = await explain_builds(client, payload.slots, payload.builds)
        exp_end = time.perf_counter()
        print(f"[TIME] explain_builds(): {(exp_end - exp_start)*1000:.1f} ms")

        t_end = time.perf_counter()
        print(f"[TIME] /explain TOTAL: {(t_end - t0)*1000:.1f} ms")
        print("===== /explain END =====\n")

        return ExplainOut(explanations=exps)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------- 3) 합본 버전: 기존 /recommend-chat 유지 (원하면) ----------

@router.post("/recommend-chat")
async def recommend_chat_endpoint(payload: ChatRecommendIn):
    """
    이전과 동일한 동작:
    - 텍스트 → 슬롯 추출
    - 규칙 기반 추천
    - LLM 설명까지 한 번에 반환
    """
    t0 = time.perf_counter()
    print("\n===== /recommend-chat START =====")

    try:
        # 추천 파이프라인 재사용
        reco = await _run_recommend_pipeline(payload)
        slots = reco.slots
        meta = reco.meta
        builds = reco.builds

        # 빌드가 없으면 설명 스킵
        if builds:
            client = get_openai_client()
            exp_start = time.perf_counter()
            exps = await explain_builds(client, slots, builds)
            exp_end = time.perf_counter()
            print(f"[TIME] explain_builds(): {(exp_end - exp_start)*1000:.1f} ms")
        else:
            exps = []
            print("[DEBUG] no builds -> skip explain_builds()")

        t_end = time.perf_counter()
        print(f"[TIME] TOTAL /recommend-chat (before JSON return): {(t_end - t0)*1000:.1f} ms")
        print("===== /recommend-chat END =====\n")

        return {
            "slots": slots,
            "meta": meta,
            "builds": builds,
            "explanations": exps,   # builds와 1:1
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 4) 부분 추천  --
 
@router.post("/recommend-part", response_model=PartialRecommendOut)
def recommend_part(req: PartialRecommendRequest):
    svc = _get_service()
    return svc.recommend_single_component(
        target_category=req.target_category,
        fixed_build=req.fixed_build,
        slots=req.slots,      # 혹은 req를 dict로 변환
        topk=req.topk,
        topn=req.topn,
    )