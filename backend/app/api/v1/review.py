"""智能复判 API：AOI push NG → 异步复判 → 待复判队列 → 人工标注。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import get_adapter
from app.core.db import get_db
from app.schemas.common import ApiResponse, ok
from app.services import review as review_service

router = APIRouter()


class NgPush(BaseModel):
    vendor: str = "generic_json"
    payload: dict = Field(..., description="AOI 推送的 NG 原始数据")


class LabelSubmit(BaseModel):
    label: str = Field(..., description="confirmed / overkill / corrected")
    category: str = Field("", description="改类时的缺陷 code")


@router.post("/push", response_model=ApiResponse)
async def push_ng(payload: NgPush, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """AOI 推送 NG，创建记录并异步触发 AI 复判。"""
    adapter = get_adapter(payload.vendor)
    canonicals = adapter.parse(payload.payload)
    if not canonicals:
        raise HTTPException(status_code=400, detail="无有效 NG 记录")
    result = await review_service.ingest_ng(db, canonicals)
    return ok(data=result, message=f"已接收 {result['count']} 条 NG，异步复判中")


@router.get("/queue", response_model=ApiResponse)
async def review_queue(
    scenario: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """待人工复判队列（低置信度记录）。"""
    return ok(
        data=await review_service.list_pending_review(db, scenario, page, page_size)
    )


@router.get("/stats", response_model=ApiResponse)
async def review_stats(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """复判概览统计。"""
    return ok(data=await review_service.review_stats(db))


@router.post("/simulate", response_model=ApiResponse)
async def simulate(
    count: int = Query(6, ge=1, le=50), db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """模拟 AOI 推送 N 条随机 NG，触发完整 mock 复判流程（演示 / 测试）。"""
    result = await review_service.simulate_push(db, count)
    return ok(data=result, message=f"已模拟推送 {result['count']} 条 NG，复判中…")


@router.get("/{record_id}", response_model=ApiResponse)
async def review_detail(record_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    detail = await review_service.get_review_detail(db, record_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return ok(data=detail)


@router.post("/{record_id}/label", response_model=ApiResponse)
async def submit_label(
    record_id: int, payload: LabelSubmit, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    try:
        record = await review_service.submit_label(db, record_id, payload.label, payload.category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=record, message="标注已提交")
