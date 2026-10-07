"""模型推理模块占位路由（Phase 3 填充）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("/jobs", response_model=ApiResponse)
def list_jobs() -> ApiResponse:
    return ok(data={"module": "inference", "status": "placeholder", "items": []})


@router.post("/jobs", response_model=ApiResponse)
def create_job() -> ApiResponse:
    return ok(data={"module": "inference", "status": "placeholder"})
