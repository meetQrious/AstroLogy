from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    """Liveness probe for local checks and container orchestration."""
    return {"status": "ok"}
