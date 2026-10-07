"""模型版本管理占位路由（Phase 5 填充）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("", response_model=ApiResponse)
def list_models() -> ApiResponse:
    return ok(data={"module": "models", "status": "placeholder", "items": []})
