"""可视化分析模块占位路由（Phase 6 填充）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("/defects", response_model=ApiResponse)
def defects() -> ApiResponse:
    return ok(data={"module": "analytics", "status": "placeholder", "items": []})
