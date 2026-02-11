from fastapi import APIRouter

router = APIRouter()

@router.get("", summary="Liveness1")
def health():
    return {"status": "ok"}