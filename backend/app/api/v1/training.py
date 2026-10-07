"""模型训练模块占位路由（Phase 5 填充）。"""

from fastapi import APIRouter

from app.schemas.common import ApiResponse, ok

router = APIRouter()


@router.get("/jobs", response_model=ApiResponse)
def list_jobs() -> ApiResponse:
    return ok(data={"module": "training", "status": "placeholder", "items": []})


@router.post("/jobs", response_model=ApiResponse)
def create_job() -> ApiResponse:
    return ok(data={"module": "training", "status": "placeholder"})
