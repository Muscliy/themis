"""记录服务：检测记录 / ROI 的数据库 CRUD、mock 种子、占位图。"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import CanonicalRecord
from app.domain.defect_registry import Scenario, defect_name, defects_of
from app.models import InspectionRecord, ROI
from app.storage.base import get_storage


def _to_dict(record: InspectionRecord) -> dict:
    return {
        "id": record.id,
        "board_serial": record.board_serial,
        "panel_id": record.panel_id,
        "scenario": record.scenario,
        "station_id": record.station_id,
        "line": record.line,
        "defect_type": record.defect_type,
        "defect_name": record.defect_name,
        "part_ref": record.part_ref,
        "detected_at": record.detected_at,
        "status": record.status,
        "review_status": record.review_status,
        "ai_confidence": record.ai_confidence,
        "review_label": record.review_label,
    }


def _roi_to_dict(roi: ROI) -> dict:
    return {
        "id": roi.id,
        "record_id": roi.record_id,
        "x": roi.x,
        "y": roi.y,
        "w": roi.w,
        "h": roi.h,
        "defect_type": roi.defect_type,
        "image_key": roi.image_key,
    }


def _placeholder_svg(record: InspectionRecord, roi: ROI) -> str:
    w, h = max(roi.w, 40), max(roi.h, 40)
    label = record.defect_name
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


async def list_records(
    db: AsyncSession,
    *,
    scenario: str | None = None,
    defect_type: str | None = None,
    line: str | None = None,
    part_ref: str | None = None,
    start: str | None = None,
    end: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sort: str = "-detected_at",
) -> dict:
    stmt = select(InspectionRecord)
    if scenario:
        stmt = stmt.where(InspectionRecord.scenario == scenario)
    if defect_type:
        stmt = stmt.where(InspectionRecord.defect_type == defect_type)
    if line:
        stmt = stmt.where(InspectionRecord.line == line)
    if part_ref:
        stmt = stmt.where(InspectionRecord.part_ref.ilike(f"%{part_ref}%"))
    if start:
        stmt = stmt.where(InspectionRecord.detected_at >= start)
    if end:
        stmt = stmt.where(InspectionRecord.detected_at <= end)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    desc = sort.startswith("-")
    col = getattr(InspectionRecord, sort.lstrip("-") or "detected_at")
    stmt = stmt.order_by(col.desc() if desc else col.asc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    items = (await db.scalars(stmt)).all()
    return {
        "items": [_to_dict(r) for r in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def get_record_detail(db: AsyncSession, record_id: int) -> dict | None:
    record = await db.get(InspectionRecord, record_id)
    if record is None:
        return None
    rois = (
        await db.scalars(select(ROI).where(ROI.record_id == record_id))
    ).all()
    return {
        "record": _to_dict(record),
        "rois": [_roi_to_dict(r) for r in rois],
    }


async def create_record(db: AsyncSession, cr: CanonicalRecord) -> dict:
    """从 CanonicalRecord 落库（含 ROI 占位图）。"""
    storage = get_storage()
    record = InspectionRecord(
        board_serial=cr.board_serial,
        panel_id=cr.panel_id,
        scenario=cr.scenario,
        station_id=cr.station_id,
        line=cr.line,
        defect_type=cr.defect_type,
        defect_name=cr.defect_name or defect_name(cr.scenario, cr.defect_type),
        part_ref=cr.part_ref,
        detected_at=cr.detected_at,
        status="pending",
    )
    db.add(record)
    await db.flush()

    for r in cr.rois:
        roi = ROI(
            record_id=record.id,
            x=r.x,
            y=r.y,
            w=r.w,
            h=r.h,
            defect_type=r.defect_type,
        )
        db.add(roi)
        await db.flush()
        key = f"roi/{roi.id}.svg"
        await storage.put(key, _placeholder_svg(record, roi).encode(), "image/svg+xml")
        roi.image_key = key

    await db.commit()
    await db.refresh(record)
    return _to_dict(record)


async def seed_records(
    db: AsyncSession, pre_count: int = 40, post_count: int = 40, days: int = 7
) -> int:
    """生成 mock 记录 + ROI + 占位图，落库。"""
    storage = get_storage()
    random.seed(42)
    now = datetime.now()
    lines = ["L1", "L2", "L3"]
    stations = ["AOI-01", "AOI-02"]
    prefixes = ["R", "C", "U", "Q", "D"]
    total = 0

    for scenario, count in ((Scenario.PRE_REFLOW, pre_count), (Scenario.POST_REFLOW, post_count)):
        defects = defects_of(scenario)
        for _ in range(count):
            defect = random.choice(defects)
            offset = timedelta(days=random.uniform(0, days), seconds=random.randint(0, 86400))
            detected_at = (now - offset).isoformat(timespec="seconds")
            record = InspectionRecord(
                board_serial=f"PCB-{random.randint(10000, 99999)}",
                panel_id=f"PNL-{random.randint(1, 12)}",
                scenario=scenario,
                station_id=random.choice(stations),
                line=random.choice(lines),
                defect_type=defect["code"],
                defect_name=defect["name"],
                part_ref=f"{random.choice(prefixes)}{random.randint(1, 99)}",
                detected_at=detected_at,
                status="pending",
            )
            db.add(record)
            await db.flush()

            roi = ROI(
                record_id=record.id,
                x=random.randint(0, 900),
                y=random.randint(0, 900),
                w=random.randint(40, 160),
                h=random.randint(40, 160),
                defect_type=defect["code"],
            )
            db.add(roi)
            await db.flush()
            key = f"roi/{roi.id}.svg"
            await storage.put(key, _placeholder_svg(record, roi).encode(), "image/svg+xml")
            roi.image_key = key
            total += 1

    await db.commit()
    return total
