"""手动注册设备与人工在线/离线切换的单测。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest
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


def _device(**overrides) -> Device:
    now = datetime.now()
    data = {
        "device_id": "mis-aoi-90",
        "kind": "aoi",
        "name": "mis-aoi-90",
        "host": "192.168.1.50",
        "port": 9090,
        "registered_at": now,
        "last_heartbeat_at": now,
    }
    data.update(overrides)
    return Device(**data)


def test_manual_device_is_online_without_heartbeat():
    """手动注册的设备不靠心跳：心跳很久以前也一直在线。"""

    async def scenario(db) -> None:
        old = datetime.now() - timedelta(days=3)
        db.add(_device(manual=True, last_heartbeat_at=old))
        await db.commit()

        data = await device_service.list_devices(db, "aoi")
        item = data["items"][0]
        assert item["manual"] is True
        assert item["needs_heartbeat"] is False
        assert item["online"] is True
        assert data["online"] == 1

    _run(scenario)


def test_auto_device_offline_without_heartbeat():
    """自动注册的设备仍然按心跳判离线。"""

    async def scenario(db) -> None:
        old = datetime.now() - timedelta(minutes=10)
        db.add(_device(last_heartbeat_at=old))
        await db.commit()

        data = await device_service.list_devices(db, "aoi")
        assert data["items"][0]["online"] is False

    _run(scenario)


def test_register_manual_creates_online_device():
    async def scenario(db) -> None:
        info = await device_service.register_manual(
            db,
            "infer",
            {"device_id": "mis-infer-90", "name": "产线A", "host": "10.0.0.5", "port": 9190},
        )
        assert info["manual"] is True
        assert info["online"] is True
        assert info["host"] == "10.0.0.5"
        assert info["port"] == 9190

        row = await db.scalar(select(Device).where(Device.device_id == "mis-infer-90"))
        assert row is not None and row.manual is True

    _run(scenario)


def test_register_manual_rejects_duplicate_id():
    """同 ID 已存在（可能是真实设备）时不覆盖。"""

    async def scenario(db) -> None:
        db.add(_device(device_id="mis-aoi-01", port=9001))
        await db.commit()

        with pytest.raises(ValueError):
            await device_service.register_manual(db, "aoi", {"device_id": "mis-aoi-01"})

    _run(scenario)


def test_toggle_manual_device_offline_and_back():
    async def scenario(db) -> None:
        db.add(_device(manual=True))
        await db.commit()

        off = await device_service.set_presence(db, "aoi", {"device_id": "mis-aoi-90", "online": False})
        assert off["online"] is False
        assert off["offline_forced"] is True

        on = await device_service.set_presence(db, "aoi", {"device_id": "mis-aoi-90", "online": True})
        assert on["online"] is True
        assert on["offline_forced"] is False

    _run(scenario)


def test_forced_offline_overrides_fresh_heartbeat():
    """自动注册设备被人工置离线时，即使心跳新鲜也算离线（维护场景）。"""

    async def scenario(db) -> None:
        db.add(_device())
        await db.commit()

        off = await device_service.set_presence(db, "aoi", {"device_id": "mis-aoi-90", "online": False})
        assert off["online"] is False

        # 心跳仍在来，但强制离线优先
        beat = await device_service.heartbeat(db, "aoi", {"device_id": "mis-aoi-90"})
        assert beat["online"] is False

        on = await device_service.set_presence(db, "aoi", {"device_id": "mis-aoi-90", "online": True})
        assert on["online"] is True

    _run(scenario)


def test_heartbeat_takes_over_manual_placeholder():
    """真实客户端上线后接管手动占位记录（manual 标记清除）。"""

    async def scenario(db) -> None:
        db.add(_device(manual=True))
        await db.commit()

        beat = await device_service.heartbeat(db, "aoi", {"device_id": "mis-aoi-90", "host": "10.0.0.7"})
        assert beat["manual"] is False
        assert beat["host"] == "10.0.0.7"

    _run(scenario)


def test_set_presence_missing_device_raises_lookup():
    async def scenario(db) -> None:
        with pytest.raises(LookupError):
            await device_service.set_presence(db, "aoi", {"device_id": "nope", "online": False})

    _run(scenario)


def test_null_flags_from_old_db_treated_as_false():
    """老库补列后 manual/offline_forced 为 NULL，按 False 处理。"""

    async def scenario(db) -> None:
        db.add(_device(manual=None, offline_forced=None, last_heartbeat_at=datetime.now()))
        await db.commit()

        data = await device_service.list_devices(db, "aoi")
        item = data["items"][0]
        assert item["manual"] is False
        assert item["online"] is True

    _run(scenario)
