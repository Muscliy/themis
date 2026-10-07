"""可视化分析 API（数据库聚合）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS
from app.schemas.common import ApiResponse, ok
from app.services import analytics as analytics_service

router = APIRouter()


@router.get("/defects", response_model=ApiResponse)
async def defects(
    scenario: str | None = None,
    start: str | None = None,
    end: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    return ok(data=await analytics_service.defect_distribution(db, scenario, start, end))


@router.get("/trend", response_model=ApiResponse)
async def trend(
    scenario: str | None = None,
    days: int = Query(7, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    return ok(data=await analytics_service.defect_trend(db, scenario, days))


@router.get("/overkill", response_model=ApiResponse)
async def overkill(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await analytics_service.overkill_stats(db))


@router.get("/model-metrics", response_model=ApiResponse)
async def model_metrics(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await analytics_service.model_metrics(db))


@router.get("/scenarios", response_model=ApiResponse)
async def scenarios() -> ApiResponse:
    return ok(data={"scenarios": SCENARIOS})
