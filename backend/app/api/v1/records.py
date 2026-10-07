"""数据管理模块占位路由（Phase 2 填充）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("", response_model=ApiResponse)
def list_records() -> ApiResponse:
    return ok(data={"module": "records", "status": "placeholder", "items": []})


@router.post("", response_model=ApiResponse)
def create_record() -> ApiResponse:
    return ok(data={"module": "records", "status": "placeholder"})
