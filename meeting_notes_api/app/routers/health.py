from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    # does not call the model: a health check must not cost tokens or quota
    return {"status": "ok"}
