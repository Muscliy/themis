"""设备注销（unregister）的单测：设备删除 + 负载分配级联清理。"""

from __future__ import annotations

import asyncio
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import Base
from app.models.device import Device
from app.models.load_assignment import LoadAssignment
from app.services import devices as device_service


def _run(scenario):
    async def wrapper() -> None:
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            await scenario(db)
        await engine.dispose()

    asyncio.run(wrapper())


def test_unregister_removes_device_and_assignments():
    """注销要删设备，并级联删除它的负载分配（含手动绑定）。"""

    async def scenario(db) -> None:
        now = datetime.now()
        db.add(
            Device(
                device_id="mis-aoi-02",
                kind="aoi",
                name="mis-aoi-02",
                host="127.0.0.1",
                port=9002,
                registered_at=now,
                last_heartbeat_at=now,
            )
        )
        db.add(
            LoadAssignment(
                aoi_device_id="mis-aoi-02",
                infer_device_id="mis-infer-01",
                source="manual",
                note="产线A",
            )
        )
        await db.commit()

        info = await device_service.unregister(db, "aoi", {"device_id": "mis-aoi-02"})
        assert info["device_id"] == "mis-aoi-02"

        assert await db.scalar(select(Device).where(Device.device_id == "mis-aoi-02")) is None
        rows = (await db.scalars(select(LoadAssignment))).all()
        assert rows == []

    _run(scenario)


def test_unregister_missing_device_raises_lookup():
    """设备不存在 → LookupError（接口层转 404），方便 CLI 区分"已删除"与"服务异常"。"""

    async def scenario(db) -> None:
        with pytest.raises(LookupError):
            await device_service.unregister(db, "aoi", {"device_id": "not-exist"})

    _run(scenario)


def test_unregister_rejects_wrong_kind():
    """kind 不匹配也按不存在处理，避免 AOI 命令误删推理机。"""

    async def scenario(db) -> None:
        now = datetime.now()
        db.add(
            Device(
                device_id="mis-infer-01",
                kind="infer",
                name="mis-infer-01",
                host="127.0.0.1",
                port=9101,
                registered_at=now,
                last_heartbeat_at=now,
            )
        )
        await db.commit()

        with pytest.raises(LookupError):
            await device_service.unregister(db, "aoi", {"device_id": "mis-infer-01"})

        assert await db.scalar(select(Device).where(Device.device_id == "mis-infer-01")) is not None

    _run(scenario)
