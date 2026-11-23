"""SQLite → PostgreSQL 迁移逻辑（用 SQLite 作目标库验证拷贝/去重/清空）。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import Base
from app.models import Device, InspectionRecord, ROI, TrainingJob
from app.tools.migrate_sqlite import _default_value, migrate


def _url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path}"


async def _seed(path: Path) -> None:
    engine = create_async_engine(_url(path))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        record = InspectionRecord(
            board_serial="22775-1",
            panel_id="22775",
            scenario="post_reflow",
            line="L1",
            defect_type="WrongPart",
            defect_name="错件",
            part_ref="Y4",
            detected_at="2026-10-19T15:43:15",
            extra={"src_id": "55108", "raw_defect": "错件、错件"},
        )
        db.add(record)
        await db.flush()
        db.add(ROI(record_id=record.id, x=10, y=20, w=30, h=40, defect_type="WrongPart"))
        db.add(ROI(record_id=record.id, x=11, y=21, w=31, h=41, defect_type="WrongPart"))
        await db.commit()
    await engine.dispose()


async def _counts(path: Path) -> dict[str, int]:
    engine = create_async_engine(_url(path))
    async with engine.connect() as conn:
        records = await conn.scalar(select(func.count()).select_from(InspectionRecord))
        rois = await conn.scalar(select(func.count()).select_from(ROI))
    await engine.dispose()
    return {"inspection_records": int(records or 0), "rois": int(rois or 0)}


def test_migrate_copies_rows_with_ids(tmp_path):
    src, dst = tmp_path / "src.db", tmp_path / "dst.db"
    asyncio.run(_seed(src))

    result = asyncio.run(migrate(_url(src), _url(dst)))

    assert result.copied["inspection_records"] == 1
    assert result.copied["rois"] == 2
    assert asyncio.run(_counts(dst)) == {"inspection_records": 1, "rois": 2}

    async def _check() -> tuple[int, dict]:
        engine = create_async_engine(_url(dst))
        async with engine.connect() as conn:
            row = (
                await conn.execute(select(InspectionRecord))
            ).mappings().one()
        await engine.dispose()
        return row["id"], row["extra"]

    record_id, extra = asyncio.run(_check())
    assert record_id == 1  # 显式 id 保留，后续自增从 2 开始
    assert extra == {"src_id": "55108", "raw_defect": "错件、错件"}


def test_migrate_refuses_non_empty_target(tmp_path):
    src, dst = tmp_path / "src.db", tmp_path / "dst.db"
    asyncio.run(_seed(src))
    asyncio.run(migrate(_url(src), _url(dst)))

    with pytest.raises(RuntimeError, match="目标库已有数据"):
        asyncio.run(migrate(_url(src), _url(dst)))


def test_truncate_replaces_target(tmp_path):
    src, dst = tmp_path / "src.db", tmp_path / "dst.db"
    asyncio.run(_seed(src))
    asyncio.run(migrate(_url(src), _url(dst)))
    asyncio.run(migrate(_url(src), _url(dst), truncate=True))

    assert asyncio.run(_counts(dst)) == {"inspection_records": 1, "rois": 2}


def test_append_skips_duplicates(tmp_path):
    src, dst = tmp_path / "src.db", tmp_path / "dst.db"
    asyncio.run(_seed(src))
    asyncio.run(migrate(_url(src), _url(dst)))

    result = asyncio.run(migrate(_url(src), _url(dst), append=True))
    assert result.copied["inspection_records"] == 1
    assert result.skipped["inspection_records"] == 1
    assert result.skipped["rois"] == 2
    assert asyncio.run(_counts(dst)) == {"inspection_records": 1, "rois": 2}


def test_default_value_for_not_null_columns():
    """老库 ALTER TABLE 加的列在存量行是 NULL，迁移时要补成合法默认值。"""
    assert _default_value(Device.__table__.c.offline_forced) is False
    assert _default_value(Device.__table__.c.manual) is False
    assert _default_value(Device.__table__.c.name) == ""
    # 可空列保持 None，不擅自改数据
    assert _default_value(TrainingJob.__table__.c.finished_at) is None


def test_dry_run_writes_nothing(tmp_path):
    src, dst = tmp_path / "src.db", tmp_path / "dst.db"
    asyncio.run(_seed(src))

    result = asyncio.run(migrate(_url(src), _url(dst), dry_run=True))
    assert result.total == 3
    # dry-run 也会建表，但不写数据
    assert asyncio.run(_counts(dst)) == {"inspection_records": 0, "rois": 0}
