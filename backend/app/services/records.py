"""记录服务：检测记录 / ROI 的数据库 CRUD、mock 种子、占位图。"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from sqlalchemy import or_, func, select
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
        # 扩展元数据（老数据可能为 NULL）
        "part_no": record.part_no or "",
        "offset_x": record.offset_x or 0.0,
        "offset_y": record.offset_y or 0.0,
        "distance": record.distance or 0.0,
        "angle": record.angle or 0.0,
        "barcode": record.barcode or "",
        "ng_name": record.ng_name or record.defect_name or "",
        "extra": record.extra or {},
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
        like = f"%{part_ref}%"
        stmt = stmt.where(
            or_(
                InspectionRecord.part_ref.ilike(like),
                InspectionRecord.part_no.ilike(like),
            )
        )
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
        part_no=cr.part_no,
        offset_x=cr.offset_x,
        offset_y=cr.offset_y,
        distance=cr.distance,
        angle=cr.angle,
        barcode=cr.barcode,
        ng_name=cr.ng_name or cr.defect_name,
        extra=cr.extra or {},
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
                part_no=f"PN-{random.randint(100000, 999999)}",
                offset_x=round(random.uniform(-2.5, 2.5), 3),
                offset_y=round(random.uniform(-2.5, 2.5), 3),
                distance=round(random.uniform(0, 120), 2),
                angle=round(random.uniform(-180, 180), 1),
                barcode=f"{random.randint(10**11, 10**12 - 1)}",
                ng_name=f"NG-{defect['code']}-{random.randint(1, 999):03d}",
                extra={
                    "machine": random.choice(["AOI-3D-01", "AOI-3D-02", "AOI-2D-01"]),
                    "operator": f"OP{random.randint(1, 9):02d}",
                    "recipe": f"RCP-{random.randint(100, 999)}",
                    "light": random.choice(["top", "side", "multi"]),
                },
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


async def migrate_legacy_records(db: AsyncSession) -> dict:
    """把旧版缺陷 code 迁移为新版定义，并为老记录回填新增的扩展字段。"""
    from sqlalchemy import select as _select, update as _update

    from app.domain.defect_registry import ALL_DEFECT_NAMES, LEGACY_CODE_MAP

    code_updated = 0
    for old, new in LEGACY_CODE_MAP.items():
        name = ALL_DEFECT_NAMES.get(new, new)
        result = await db.execute(
            _update(InspectionRecord)
            .where(InspectionRecord.defect_type == old)
            .values(defect_type=new, defect_name=name)
        )
        code_updated += result.rowcount or 0

    # 回填扩展字段（老数据为 NULL）
    filled = 0
    rows = (await db.scalars(_select(InspectionRecord))).all()
    for r in rows:
        if r.part_no and r.barcode:
            continue
        r.part_no = r.part_no or f"PN-{r.id:06d}"
        r.offset_x = r.offset_x or round(((r.id * 37) % 50 - 25) / 10, 3)
        r.offset_y = r.offset_y or round(((r.id * 53) % 50 - 25) / 10, 3)
        r.distance = r.distance or round((r.id * 17) % 120 + 0.5, 2)
        r.angle = r.angle or round(((r.id * 29) % 360) - 180, 1)
        r.barcode = r.barcode or f"{10**11 + r.id * 7919}"
        r.ng_name = r.ng_name or r.defect_name
        r.extra = r.extra or {
            "machine": "AOI-3D-01",
            "operator": f"OP{(r.id % 9) + 1:02d}",
            "recipe": f"RCP-{(r.id % 900) + 100}",
        }
        filled += 1

    await db.commit()
    return {"codes_updated": code_updated, "extras_filled": filled}
