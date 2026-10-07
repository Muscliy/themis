"""复判服务：AOI NG 接入 → 异步复判 → 结果回收 → 人工标注。

状态机：pending → submitted → auto_reviewed / pending_review → reviewed
- 提交推理机后进入 submitted，后台异步回收结果；
- 高置信度自动判定为 auto_reviewed，低置信度转 pending_review（待人工复判）；
- 人工标注后进入 reviewed。
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import CanonicalRecord, CanonicalROI
from app.core.db import get_session_factory
from app.domain.defect_registry import Scenario, defect_name, defects_of
from app.inference.client import get_inference_client
from app.models import InspectionRecord, ROI
from app.services import records as record_service

# 低于该置信度的复判结果转人工
LOW_CONFIDENCE_THRESHOLD = 0.7
_POLL_TIMES = 60
_POLL_INTERVAL = 0.3

_LINES = ["L1", "L2", "L3"]
_PART_PREFIX = ["R", "C", "U", "Q", "D"]

_background_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    """启动后台任务并持有引用，防止被 GC。"""
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def _to_dict(r: InspectionRecord) -> dict:
    return {
        "id": r.id,
        "board_serial": r.board_serial,
        "panel_id": r.panel_id,
        "scenario": r.scenario,
        "station_id": r.station_id,
        "line": r.line,
        "defect_type": r.defect_type,
        "defect_name": r.defect_name,
        "part_ref": r.part_ref,
        "detected_at": r.detected_at,
        "review_status": r.review_status,
        "ai_category": r.ai_category,
        "ai_confidence": r.ai_confidence,
        "ai_is_defect": r.ai_is_defect,
        "review_label": r.review_label,
        "review_category": r.review_category,
        "reviewed_at": r.reviewed_at,
    }


async def ingest_ng(db: AsyncSession, canonicals: list[CanonicalRecord]) -> dict:
    """AOI push NG 入口：创建记录 + ROI，并异步触发复判。"""
    record_ids: list[int] = []
    for cr in canonicals:
        created = await record_service.create_record(db, cr)
        record_ids.append(created["id"])

    for record_id in record_ids:
        await trigger_review(db, record_id)

    return {"record_ids": record_ids, "count": len(record_ids)}


async def trigger_review(db: AsyncSession, record_id: int) -> None:
    """提交复判任务到推理机，后台异步回收结果。"""
    record = await db.get(InspectionRecord, record_id)
    if record is None:
        return
    rois = (await db.scalars(select(ROI).where(ROI.record_id == record_id))).all()
    payload = [
        {"defect_type": r.defect_type, "x": r.x, "y": r.y, "w": r.w, "h": r.h}
        for r in rois
    ]
    client = get_inference_client()
    task = await client.submit(record.scenario, payload)
    record.review_status = "submitted"
    await db.commit()

    _spawn(_collect_results(record_id, task["id"]))


async def _collect_results(record_id: int, task_id: int) -> None:
    """后台任务：轮询推理机直到完成，回收结果并更新记录。"""
    client = get_inference_client()
    status = "running"
    for _ in range(_POLL_TIMES):
        status = await client.poll(task_id)
        if status in ("done", "not_found", "failed"):
            break
        await asyncio.sleep(_POLL_INTERVAL)

    if status != "done":
        return
    results = await client.fetch_results(task_id)
    if not results:
        return

    factory = get_session_factory()
    async with factory() as db:
        record = await db.get(InspectionRecord, record_id)
        if record is None:
            return
        r = results[0]
        record.ai_category = r["category"]
        record.ai_confidence = r["confidence"]
        record.ai_is_defect = r["is_defect"]
        record.review_status = (
            "auto_reviewed"
            if r["confidence"] >= LOW_CONFIDENCE_THRESHOLD
            else "pending_review"
        )
        await db.commit()


async def list_pending_review(
    db: AsyncSession, scenario: str | None = None, page: int = 1, page_size: int = 20
) -> dict:
    """待人工复判队列（低置信度记录）。"""
    stmt = select(InspectionRecord).where(
        InspectionRecord.review_status == "pending_review"
    )
    if scenario:
        stmt = stmt.where(InspectionRecord.scenario == scenario)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(InspectionRecord.id.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    items = (await db.scalars(stmt)).all()

    return {
        "items": [_to_dict(r) for r in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def get_review_detail(db: AsyncSession, record_id: int) -> dict | None:
    """复判详情（记录 + ROI + AI 结果）。"""
    record = await db.get(InspectionRecord, record_id)
    if record is None:
        return None
    rois = (await db.scalars(select(ROI).where(ROI.record_id == record_id))).all()
    return {
        "record": _to_dict(record),
        "rois": [
            {
                "id": r.id,
                "record_id": r.record_id,
                "x": r.x,
                "y": r.y,
                "w": r.w,
                "h": r.h,
                "defect_type": r.defect_type,
                "image_key": r.image_key,
            }
            for r in rois
        ],
    }


async def submit_label(
    db: AsyncSession, record_id: int, label: str, category: str = ""
) -> dict:
    """人工标注落库：confirmed（确认）/ overkill（误报）/ corrected（改类）。"""
    record = await db.get(InspectionRecord, record_id)
    if record is None:
        raise ValueError("记录不存在")
    if record.review_status != "pending_review":
        raise ValueError("记录不在待复判状态")

    record.review_label = label
    if label == "corrected" and category:
        record.review_category = category
        record.defect_type = category
        record.defect_name = defect_name(record.scenario, category)
    record.review_status = "reviewed"
    record.reviewed_at = datetime.now().isoformat(timespec="seconds")

    await db.commit()
    await db.refresh(record)
    return _to_dict(record)


def _random_canonicals(count: int) -> list[CanonicalRecord]:
    """生成随机 NG 记录（模拟 AOI 推送，用于演示 / 测试）。"""
    now = datetime.now()
    records: list[CanonicalRecord] = []
    for _ in range(count):
        scenario = random.choice([Scenario.PRE_REFLOW, Scenario.POST_REFLOW])
        defect = random.choice(defects_of(scenario))
        records.append(
            CanonicalRecord(
                board_serial=f"PCB-{random.randint(10000, 99999)}",
                scenario=scenario,
                defect_type=defect["code"],
                defect_name=defect["name"],
                panel_id=f"PNL-{random.randint(1, 12)}",
                station_id="AOI-01",
                line=random.choice(_LINES),
                part_ref=f"{random.choice(_PART_PREFIX)}{random.randint(1, 99)}",
                detected_at=now.isoformat(timespec="seconds"),
                rois=[
                    CanonicalROI(
                        x=random.randint(0, 900),
                        y=random.randint(0, 900),
                        w=random.randint(60, 160),
                        h=random.randint(60, 160),
                        defect_type=defect["code"],
                    )
                ],
            )
        )
    return records


async def simulate_push(db: AsyncSession, count: int = 6) -> dict:
    """模拟 AOI 推送 N 条随机 NG 并触发复判（演示 / 测试用）。"""
    canonicals = _random_canonicals(count)
    return await ingest_ng(db, canonicals)


async def review_stats(db: AsyncSession) -> dict:
    """复判概览统计（按 review_status 分组）。"""
    rows = (
        await db.execute(
            select(InspectionRecord.review_status, func.count()).group_by(
                InspectionRecord.review_status
            )
        )
    ).all()
    counts = {status: count for status, count in rows}
    pending_review = counts.get("pending_review", 0)
    reviewed = counts.get("reviewed", 0)
    auto_reviewed = counts.get("auto_reviewed", 0)
    total = sum(counts.values())
    handled = reviewed + auto_reviewed
    return {
        "total": total,
        "pending": counts.get("pending", 0),
        "submitted": counts.get("submitted", 0),
        "auto_reviewed": auto_reviewed,
        "pending_review": pending_review,
        "reviewed": reviewed,
        "auto_rate": round(auto_reviewed / total, 4) if total else 0.0,
        "handled": handled,
    }


async def trigger_pending_batch(limit: int = 30) -> None:
    """对前 N 条 pending 记录触发复判（启动预热用）。"""
    factory = get_session_factory()
    async with factory() as db:
        records = (
            await db.scalars(
                select(InspectionRecord)
                .where(InspectionRecord.review_status == "pending")
                .limit(limit)
            )
        ).all()
        for record in records:
            await trigger_review(db, record.id)


def spawn_pending_review(limit: int = 30) -> None:
    """后台预热：不阻塞启动，对前 N 条 pending 记录触发复判。"""
    _spawn(trigger_pending_batch(limit))
