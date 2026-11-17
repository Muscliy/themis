"""数据管理 API（真实数据库）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import get_adapter
from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS
from app.models import ROI
from app.schemas.common import ApiResponse, ok
from app.services import inference as inference_service
from app.services import records as record_service
from app.storage.base import get_storage

router = APIRouter()

# ROI 图片落盘扩展名 → MIME
IMAGE_MEDIA_TYPES = {
    "svg": "image/svg+xml",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
    "bmp": "image/bmp",
}


class RecordImport(BaseModel):
    vendor: str = "generic_json"
    payload: dict = Field(..., description="厂商原始数据")


@router.get("/meta", response_model=ApiResponse)
async def meta() -> ApiResponse:
    return ok(data={"scenarios": SCENARIOS})


@router.get("", response_model=ApiResponse)
async def list_records(
    scenario: str | None = None,
    defect_type: str | None = None,
    line: str | None = None,
    part_ref: str | None = None,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = "-detected_at",
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    data = await record_service.list_records(
        db,
        scenario=scenario,
        defect_type=defect_type,
        line=line,
        part_ref=part_ref,
        start=start,
        end=end,
        page=page,
        page_size=page_size,
        sort=sort,
    )
    return ok(data=data)


@router.get("/{record_id}", response_model=ApiResponse)
async def get_record(record_id: int, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    detail = await record_service.get_record_detail(db, record_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    results = await inference_service.list_results(db, record_id=record_id)
    detail["results"] = results["items"]
    return ok(data=detail)


@router.post("", response_model=ApiResponse)
async def import_records(
    payload: RecordImport, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    adapter = get_adapter(payload.vendor)
    canonicals = adapter.parse(payload.payload)
    if not canonicals:
        raise HTTPException(status_code=400, detail="无有效记录")
    created = [await record_service.create_record(db, c) for c in canonicals]
    return ok(data={"created": len(created), "records": created})


@router.get("/{record_id}/rois/{roi_id}/image")
async def roi_image(
    record_id: int, roi_id: int, db: AsyncSession = Depends(get_db)
) -> Response:
    roi = await db.get(ROI, roi_id)
    if roi is None or roi.record_id != record_id:
        raise HTTPException(status_code=404, detail="ROI 不存在")
    storage = get_storage()
    data = await storage.get(roi.image_key)
    if data is None:
        raise HTTPException(status_code=404, detail="图片不存在")
    # 按落盘扩展名给 MIME：占位图是 svg，AOI 上报的真实缺陷图是 jpg/png…
    ext = (roi.image_key or "").rsplit(".", 1)[-1].lower()
    media_type = IMAGE_MEDIA_TYPES.get(ext, "application/octet-stream")
    return Response(content=data, media_type=media_type)
