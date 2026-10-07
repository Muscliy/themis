"""推理服务：mock 推理 + 任务/结果落库。

Phase 2 仍用进程内 MockEngine；Phase 3 将替换为远程推理服务客户端（异步），
接口保持不变。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.inference.mock_engine import get_engine
from app.models import InferenceResult, InferenceTask, InspectionRecord, ROI


def _result_to_dict(r: InferenceResult) -> dict:
    return {
        "id": r.id,
        "record_id": r.record_id,
        "model_version": r.model_version,
        "category": r.category,
        "category_name": r.category_name,
        "confidence": r.confidence,
        "bbox": r.bbox,
        "is_defect": r.is_defect,
        "inferred_at": r.inferred_at,
    }


async def run_inference(
    db: AsyncSession, scenario: str, record_ids: list[int] | None = None
) -> dict:
    """对指定场景/记录执行推理，落库并返回任务。"""
    stmt = select(InspectionRecord).where(InspectionRecord.scenario == scenario)
    if record_ids:
        stmt = stmt.where(InspectionRecord.id.in_(record_ids))
    records = (await db.scalars(stmt)).all()
    if not records:
        raise ValueError("无待推理记录")

    engine = get_engine(scenario)
    now = datetime.now().isoformat(timespec="seconds")

    task = InferenceTask(
        scenario=scenario,
        record_ids=[r.id for r in records],
        status="running",
        model_version=engine.name,
        total=len(records),
        overkill_count=0,
    )
    db.add(task)
    await db.flush()

    overkill = 0
    for record in records:
        rois = (await db.scalars(select(ROI).where(ROI.record_id == record.id))).all()
        for roi in rois:
            res = engine.predict(record.scenario, {"defect_type": roi.defect_type, "x": roi.x, "y": roi.y, "w": roi.w, "h": roi.h})
            if not res.is_defect:
                overkill += 1
            db.add(
                InferenceResult(
                    record_id=record.id,
                    model_version=engine.name,
                    category=res.category,
                    category_name=res.category_name,
                    confidence=res.confidence,
                    bbox=res.bbox,
                    is_defect=res.is_defect,
                    inferred_at=now,
                )
            )
        record.status = "inferred"

    task.status = "done"
    task.overkill_count = overkill
    task.finished_at = datetime.now()
    await db.commit()

    return {
        "id": task.id,
        "scenario": task.scenario,
        "record_ids": task.record_ids,
        "status": task.status,
        "model_version": task.model_version,
        "total": task.total,
        "overkill_count": task.overkill_count,
        "created_at": task.created_at.isoformat(timespec="seconds"),
        "finished_at": task.finished_at.isoformat(timespec="seconds") if task.finished_at else None,
    }


async def list_tasks(db: AsyncSession) -> dict:
    tasks = (await db.scalars(select(InferenceTask).order_by(InferenceTask.id.desc()))).all()
    items = [
        {
            "id": t.id,
            "scenario": t.scenario,
            "record_ids": t.record_ids,
            "status": t.status,
            "model_version": t.model_version,
            "total": t.total,
            "overkill_count": t.overkill_count,
            "created_at": t.created_at.isoformat(timespec="seconds"),
            "finished_at": t.finished_at.isoformat(timespec="seconds") if t.finished_at else None,
        }
        for t in tasks
    ]
    return {"items": items, "total": len(items)}


async def list_results(db: AsyncSession, record_id: int | None = None) -> dict:
    stmt = select(InferenceResult)
    if record_id is not None:
        stmt = stmt.where(InferenceResult.record_id == record_id)
    results = (await db.scalars(stmt)).all()
    items = [_result_to_dict(r) for r in results]
    return {"items": items, "total": len(items)}


async def pre_infer_all(db: AsyncSession) -> None:
    """启动时对全部记录做一次预推理，保证首屏有结果。"""
    from app.domain.defect_registry import Scenario

    for scenario in (Scenario.PRE_REFLOW, Scenario.POST_REFLOW):
        await run_inference(db, scenario)
