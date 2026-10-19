"""模型训练 API：数据集 + 参数 → 异步训练 → 模型版本管理（发布 / 回滚 / 下发测试）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.common import ApiResponse, ok
from app.services import training as training_service
from app.training.service import DEFAULT_PARAMS

router = APIRouter()


class JobCreate(BaseModel):
    dataset_id: int = Field(..., description="数据集 id（0 = 昨日 AOI 产出）")
    params: dict = Field(
        default_factory=dict,
        description="训练参数：epochs / batch_size / learning_rate / optimizer / model_arch / augmentation",
    )


class DeployTest(BaseModel):
    node: str = Field(..., description="推理机节点，如 inference-1")


@router.get("/params", response_model=ApiResponse)
async def default_params() -> ApiResponse:
    """返回默认训练参数（前端初始化表单用）。"""
    return ok(data=DEFAULT_PARAMS)


@router.post("/jobs", response_model=ApiResponse)
async def create_job(payload: JobCreate, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """创建训练任务（基于数据集 + 训练参数）。"""
    try:
        job = await training_service.create_job(db, payload.dataset_id, payload.params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=job, message="训练任务已提交，训练中…")


@router.get("/jobs", response_model=ApiResponse)
async def list_jobs(
    scenario: str | None = None, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    return ok(data=await training_service.list_jobs(db, scenario))


@router.get("/jobs/{job_id}/progress", response_model=ApiResponse)
async def job_progress(job_id: int) -> ApiResponse:
    """训练任务实时进度（逐 epoch 曲线，前端轮询绘制）。"""
    return ok(data=training_service.get_job_progress(job_id))


@router.get("/versions", response_model=ApiResponse)
async def list_versions(
    scenario: str | None = None, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    return ok(data=await training_service.list_versions(db, scenario))


@router.get("/history", response_model=ApiResponse)
async def versions_history(
    ids: str = Query(..., description="逗号分隔的版本 id"),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """多版本训练过程数据（TensorBoard 多曲线对比）。"""
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="ids 格式错误") from exc
    return ok(data=await training_service.get_versions_history(db, id_list))


@router.get("/stats", response_model=ApiResponse)
async def stats(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await training_service.training_stats(db))


@router.post("/versions/{version_id}/publish", response_model=ApiResponse)
async def publish_version(version_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """发布到全部推理机（设为正式线上）。"""
    try:
        version = await training_service.publish_version(db, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=version, message="已发布到全部推理机")


@router.post("/versions/{version_id}/rollback", response_model=ApiResponse)
async def rollback_version(version_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """回滚到该版本（全部推理机）。"""
    try:
        version = await training_service.rollback_version(db, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=version, message="已回滚到该版本（全部推理机）")


@router.post("/versions/{version_id}/deploy-test", response_model=ApiResponse)
async def deploy_test(
    version_id: int, payload: DeployTest, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """下发测试到指定推理机（不参与发布）。"""
    try:
        version = await training_service.deploy_test(db, version_id, payload.node)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=version, message=f"已下发测试到 {payload.node}")


@router.delete("/versions/{version_id}", response_model=ApiResponse)
async def delete_version(version_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """删除模型版本。"""
    try:
        data = await training_service.delete_version(db, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="模型版本已删除")
