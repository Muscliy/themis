"""心跳（heartbeat）的单测：地址同步 + 自动注册。"""

from __future__ import annotations

import asyncio
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import Base
from app.models.device import Device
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


def _register(**overrides) -> Device:
    now = datetime.now()
    data = {
        "device_id": "mis-aoi-01",
        "kind": "aoi",
        "name": "mis-aoi-01",
        "host": "127.0.0.1",
        "port": 9001,
        "version": "0.2.0",
        "registered_at": now,
        "last_heartbeat_at": now,
    }
    data.update(overrides)
    return Device(**data)


def test_heartbeat_syncs_changed_host():
    """运行期地址变化（换网络）要随心跳更新，否则 endpoint 一直是旧 IP。"""

    async def scenario(db) -> None:
        db.add(_register())
        await db.commit()

        info = await device_service.heartbeat(
            db, "aoi", {"device_id": "mis-aoi-01", "host": "192.168.1.20", "port": 9001}
        )
        assert info["host"] == "192.168.1.20"
        assert info["port"] == 9001

    _run(scenario)


def test_heartbeat_corrects_stale_port():
    """历史脏数据（如测试残留端口）也随心跳纠正。"""

    async def scenario(db) -> None:
        db.add(_register(port=19001))
        await db.commit()

        info = await device_service.heartbeat(
            db, "aoi", {"device_id": "mis-aoi-01", "host": "127.0.0.1", "port": 9001}
        )
        assert info["port"] == 9001

    _run(scenario)


def test_heartbeat_autocreates_missing_device():
    """心跳先于注册到达时，按最小信息自动建设备。"""

    async def scenario(db) -> None:
        info = await device_service.heartbeat(
            db, "infer", {"device_id": "mis-infer-09", "host": "10.0.0.9", "port": 9109}
        )
        assert info["host"] == "10.0.0.9"
        row = await db.scalar(select(Device).where(Device.device_id == "mis-infer-09"))
        assert row is not None and row.port == 9109

    _run(scenario)


def test_heartbeat_ignores_empty_host():
    """心跳没带地址时不要清空已有 host。"""

    async def scenario(db) -> None:
        db.add(_register(host="192.168.1.20", port=9001))
        await db.commit()

        info = await device_service.heartbeat(db, "aoi", {"device_id": "mis-aoi-01"})
        assert info["host"] == "192.168.1.20"
        assert info["port"] == 9001

    _run(scenario)
