"""概览统计 API。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.common import ApiResponse, ok
from app.services import analytics as analytics_service

router = APIRouter()


@router.get("/stats", response_model=ApiResponse)
async def stats(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await analytics_service.dashboard_stats(db))
