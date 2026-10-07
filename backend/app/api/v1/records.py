"""数据管理 API（mock 数据，真实分页 / 筛选 / 排序逻辑）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.data.mock_store import store
from app.domain.defect_registry import SCENARIOS, defect_name, defects_of
from app.schemas.common import ApiResponse, ok

router = APIRouter()


class RecordCreate(BaseModel):
    board_serial: str = Field(..., min_length=1, description="板卡序列号")
    scenario: str = Field(..., description="场景 pre_reflow / post_reflow")
    defect_type: str = Field(..., description="缺陷类型 code")
    part_ref: str = ""
    line: str = "L1"
    station_id: str = "AOI-01"
    panel_id: str = ""


def _roi_placeholder_svg(roi: dict, record: dict) -> str:
    """生成 ROI 占位图（模拟裁剪图 + 缺陷框）。"""
    w, h = roi["w"], roi["h"]
    label = defect_name(record["scenario"], record["defect_type"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">'
        f'<rect width="100%" height="100%" fill="#263340"/>'
        f'<rect x="{w * 0.12:.0f}" y="{h * 0.12:.0f}" width="{w * 0.76:.0f}" '
        f'height="{h * 0.76:.0f}" fill="none" stroke="#E24B4A" stroke-width="2" '
        f'stroke-dasharray="6 4"/>'
        f'<text x="50%" y="50%" fill="#F7C1C1" font-size="{max(12, min(w, h) // 8)}" '
        f'text-anchor="middle" dominant-baseline="central">{label}</text>'
        f'</svg>'
    )


@router.get("/meta", response_model=ApiResponse)
def meta() -> ApiResponse:
    """场景与缺陷字典（供前端筛选下拉使用）。"""
    return ok(data={"scenarios": SCENARIOS})


@router.get("", response_model=ApiResponse)
def list_records(
    scenario: str | None = None,
    defect_type: str | None = None,
    line: str | None = None,
    part_ref: str | None = None,
    start: str | None = None,
    end: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = "-detected_at",
) -> ApiResponse:
    data = store.list_records(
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
def get_record(record_id: int) -> ApiResponse:
    record = store.get_record(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return ok(
        data={
            "record": record,
            "rois": store.rois_of(record_id),
            "results": store.results_of(record_id),
        }
    )


@router.post("", response_model=ApiResponse)
def create_record(payload: RecordCreate) -> ApiResponse:
    if payload.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail="未知场景")
    if payload.defect_type not in [d["code"] for d in defects_of(payload.scenario)]:
        raise HTTPException(status_code=400, detail="缺陷类型不属于该场景")
    record = store.add_record(
        {
            "board_serial": payload.board_serial,
            "panel_id": payload.panel_id,
            "scenario": payload.scenario,
            "station_id": payload.station_id,
            "line": payload.line,
            "defect_type": payload.defect_type,
            "defect_name": defect_name(payload.scenario, payload.defect_type),
            "part_ref": payload.part_ref,
            "detected_at": None,
            "status": "pending",
        }
    )
    store.add_roi(
        {
            "record_id": record["id"],
            "x": 100,
            "y": 100,
            "w": 120,
            "h": 120,
            "defect_type": payload.defect_type,
        }
    )
    return ok(data=record)


@router.get("/{record_id}/rois/{roi_id}/image")
def roi_image(record_id: int, roi_id: int) -> Response:
    record = store.get_record(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    roi = store.rois.get(roi_id)
    if roi is None or roi["record_id"] != record_id:
        raise HTTPException(status_code=404, detail="ROI 不存在")
    return Response(content=_roi_placeholder_svg(roi, record), media_type="image/svg+xml")
