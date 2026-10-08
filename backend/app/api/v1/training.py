"""模型训练 API：创建训练任务 → 异步 mock 训练 → 模型版本管理 → 下发推理机。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS
from app.schemas.common import ApiResponse, ok
from app.services import training as training_service

router = APIRouter()


class JobCreate(BaseModel):
    scenario: str = Field(..., description="场景 pre_reflow / post_reflow")
    dataset_size: int | None = Field(None, description="数据集规模，缺省由标注推导")


@router.post("/jobs", response_model=ApiResponse)
async def create_job(payload: JobCreate, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """创建训练任务（异步调用训练机）。"""
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail="未知场景")
    job = await training_service.create_job(db, payload.scenario, payload.dataset_size)
    return ok(data=job, message="训练任务已提交，训练中…")


@router.get("/jobs", response_model=ApiResponse)
async def list_jobs(
    scenario: str | None = None, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    return ok(data=await training_service.list_jobs(db, scenario))


@router.get("/versions", response_model=ApiResponse)
async def list_versions(
    scenario: str | None = None, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    return ok(data=await training_service.list_versions(db, scenario))


@router.get("/stats", response_model=ApiResponse)
async def stats(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await training_service.training_stats(db))


@router.post("/versions/{version_id}/activate", response_model=ApiResponse)
async def activate_version(version_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """激活模型版本（回退即激活历史版本）。"""
    try:
        version = await training_service.activate_version(db, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=version, message="版本已激活")


@router.post("/versions/{version_id}/deploy", response_model=ApiResponse)
async def deploy_version(version_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """下发模型版本到推理机（mock）。"""
    try:
        version = await training_service.deploy_version(db, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=version, message="已下发到推理机")
