"""模型推理 API（Phase 2 进程内 mock，Phase 3 替换远程推理服务）。

包含两类接口：
- `/ng`：**对外推理接口**，AOI 客户端上报 NG 素材，落库到「数据管理」的检测记录；
- `/jobs`：内部批量推理任务（对已有记录跑 mock 推理）。
"""

from __future__ import annotations

import base64
import binascii
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import CanonicalRecord, CanonicalROI
from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS, Scenario, defect_name
from app.schemas.common import ApiResponse, ok
from app.services import inference as inference_service
from app.services import records as record_service

router = APIRouter()


class NgRecordIn(BaseModel):
    """单条 NG 记录（字段与「数据管理」列表保持一致）。"""

    board_serial: str = Field(..., min_length=1, max_length=64, description="板卡序列号")
    defect_type: str = Field(..., min_length=1, max_length=64, description="缺陷 code")
    panel_id: str = Field("", max_length=32, description="拼板编号")
    station_id: str = Field("", max_length=64, description="检测工位")
    line: str = Field("", max_length=32, description="线体")
    defect_name: str = Field("", max_length=64, description="缺陷中文名（缺省按 code 反查）")
    part_ref: str = Field("", max_length=32, description="位号")
    part_no: str = Field("", max_length=64, description="料号")
    detected_at: str = Field("", max_length=32, description="检测时间 ISO8601，缺省取当前时间")
    offset_x: float = Field(0.0, description="X 偏移(mm)")
    offset_y: float = Field(0.0, description="Y 偏移(mm)")
    distance: float = Field(0.0, description="距离(mm)")
    angle: float = Field(0.0, description="角度(°)")
    barcode: str = Field("", max_length=128, description="条形码")
    ng_name: str = Field("", max_length=64, description="AOI 原始 NG 名称")
    extra: dict = Field(default_factory=dict, description="扩展信息")
    image_base64: str = Field("", description="缺陷图片（base64，可带 data URI 前缀）")
    image_content_type: str = Field("", description="图片 MIME，缺省按文件头识别")


class NgPushIn(BaseModel):
    """AOI 上报 NG 的批量请求。"""

    device_id: str = Field("", max_length=64, description="上报设备 ID")
    scenario: str = Field(Scenario.POST_REFLOW, description="场景 pre_reflow / post_reflow")
    line: str = Field("", max_length=32, description="默认线体（记录未带时使用）")
    records: list[NgRecordIn] = Field(..., min_length=1, description="NG 记录列表")


class InferenceJobCreate(BaseModel):
    scenario: str = Field(..., description="场景 pre_reflow / post_reflow")
    record_ids: list[int] | None = None


def _decode_image(text: str) -> bytes:
    """解析 base64 图片（兼容 data:image/jpeg;base64,xxx）。"""
    raw = (text or "").strip()
    if not raw:
        return b""
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        return base64.b64decode(raw, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=400, detail="image_base64 不是合法的 base64") from exc


@router.post("/ng", response_model=ApiResponse, summary="AOI 上报 NG（对外推理接口）")
async def push_ng(payload: NgPushIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """AOI 上报 NG 素材 → 写入检测记录（含缺陷图），出现在「数据管理」列表。

    只落库、**不触发 AI 复判**；推理/负载转发后续版本再接。
    """
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail=f"未知场景：{payload.scenario}")

    record_ids: list[int] = []
    for item in payload.records:
        image = _decode_image(item.image_base64)
        canonical = CanonicalRecord(
            board_serial=item.board_serial.strip(),
            scenario=payload.scenario,
            defect_type=item.defect_type.strip(),
            defect_name=item.defect_name.strip()
            or defect_name(payload.scenario, item.defect_type.strip()),
            panel_id=item.panel_id,
            station_id=item.station_id or payload.device_id,
            line=item.line or payload.line,
            part_ref=item.part_ref,
            detected_at=item.detected_at or datetime.now().isoformat(timespec="seconds"),
            part_no=item.part_no,
            offset_x=item.offset_x,
            offset_y=item.offset_y,
            distance=item.distance,
            angle=item.angle,
            barcode=(item.barcode or "").replace("NULL", "").strip(),
            ng_name=item.ng_name or item.defect_name or item.defect_type,
            extra={**item.extra, "device_id": payload.device_id} if payload.device_id else item.extra,
            rois=[
                CanonicalROI(
                    defect_type=item.defect_type.strip(),
                    image=image or None,
                    image_content_type=item.image_content_type,
                )
            ],
        )
        created = await record_service.create_record(db, canonical)
        record_ids.append(created["id"])

    return ok(
        data={"record_ids": record_ids, "count": len(record_ids), "scenario": payload.scenario},
        message=f"已接收 {len(record_ids)} 条 NG",
    )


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
