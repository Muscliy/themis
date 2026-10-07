"""智能复盘模块占位路由（Phase 4 核心模块）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("", response_model=ApiResponse)
def list_reviews() -> ApiResponse:
    return ok(data={"module": "review", "status": "placeholder", "items": []})


@router.post("", response_model=ApiResponse)
def create_review() -> ApiResponse:
    return ok(data={"module": "review", "status": "placeholder"})
