"""数据集服务：训练数据集列表 / 解析 / 上传。"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dataset, InspectionRecord

# 虚拟数据集 ID（昨日 AOI 产出）
YESTERDAY_ID = 0


def _to_dict(d: Dataset) -> dict:
    return {
        "id": d.id,
        "name": d.name,
        "kind": d.kind,
        "scenario": d.scenario,
        "sample_count": d.sample_count,
        "description": d.description,
        "created_at": d.created_at.isoformat(timespec="seconds"),
    }


async def _yesterday_count(db: AsyncSession) -> int:
    yesterday = (datetime.now() - timedelta(days=1)).date().isoformat()
    return (
        await db.scalar(
            select(func.count())
            .select_from(InspectionRecord)
            .where(
                InspectionRecord.detected_at.like(f"{yesterday}%"),
                InspectionRecord.review_status == "reviewed",
            )
        )
        or 0
    )


async def list_datasets(db: AsyncSession) -> dict:
    """数据集列表：昨日 AOI 产出（虚拟）+ 训练集快照 + 上传的数据集。"""
    yesterday = (datetime.now() - timedelta(days=1)).date().isoformat()
    y_count = await _yesterday_count(db)
    items = [
        {
            "id": YESTERDAY_ID,
            "name": "昨日 AOI 产出",
            "kind": "yesterday",
            "scenario": "mixed",
            "sample_count": y_count,
            "description": f"{yesterday} 已复判的 AOI 数据（可用于增量训练）",
            "created_at": "",
        }
    ]
    saved = (await db.scalars(select(Dataset).order_by(Dataset.id.desc()))).all()
    items.extend(_to_dict(d) for d in saved)
    return {"items": items, "total": len(items)}


async def resolve_dataset(db: AsyncSession, dataset_id: int) -> dict:
    """解析数据集：返回 scenario / sample_count / name / kind。"""
    if dataset_id == YESTERDAY_ID:
        count = await _yesterday_count(db)
        return {
            "scenario": "mixed",
            "sample_count": max(20, count),
            "name": "昨日 AOI 产出",
            "kind": "yesterday",
        }
    ds = await db.get(Dataset, dataset_id)
    if ds is None:
        raise ValueError("数据集不存在")
    return {
        "scenario": ds.scenario,
        "sample_count": ds.sample_count,
        "name": ds.name,
        "kind": ds.kind,
    }


async def create_dataset(
    db: AsyncSession,
    name: str,
    scenario: str,
    sample_count: int,
    description: str = "",
) -> dict:
    """手动上传数据集（mock：记录元数据）。"""
    ds = Dataset(
        name=name,
        kind="upload",
        scenario=scenario,
        sample_count=sample_count,
        description=description,
    )
    db.add(ds)
    await db.commit()
    await db.refresh(ds)
    return _to_dict(ds)


async def seed_datasets(db: AsyncSession) -> None:
    """初始化训练集快照（首次启动）。"""
    count = await db.scalar(select(func.count()).select_from(Dataset)) or 0
    if count:
        return
    for scenario, name, n in (
        ("pre_reflow", "炉前训练集 v1", 120),
        ("post_reflow", "炉后训练集 v1", 120),
    ):
        db.add(
            Dataset(
                name=name,
                kind="snapshot",
                scenario=scenario,
                sample_count=n,
                description="历史训练集快照（基础训练）",
            )
        )
    await db.commit()
