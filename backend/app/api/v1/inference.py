"""模型推理 API（Phase 2 进程内 mock，Phase 3 替换远程推理服务）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS
from app.schemas.common import ApiResponse, ok
from app.services import inference as inference_service

router = APIRouter()


class InferenceJobCreate(BaseModel):
    scenario: str = Field(..., description="场景 pre_reflow / post_reflow")
    record_ids: list[int] | None = None


@router.post("/jobs", response_model=ApiResponse)
async def create_job(
    payload: InferenceJobCreate, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail="未知场景")
    try:
        task = await inference_service.run_inference(db, payload.scenario, payload.record_ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=task)


@router.get("/jobs", response_model=ApiResponse)
async def list_jobs(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await inference_service.list_tasks(db))


@router.get("/jobs/{job_id}", response_model=ApiResponse)
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    tasks = await inference_service.list_tasks(db)
    job = next((t for t in tasks["items"] if t["id"] == job_id), None)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return ok(data=job)


@router.get("/results", response_model=ApiResponse)
async def list_results(
    record_id: int | None = Query(None), db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    return ok(data=await inference_service.list_results(db, record_id=record_id))
