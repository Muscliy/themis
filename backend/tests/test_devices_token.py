"""设备验证码（token）与主动下线的单测。

覆盖：注册签发 / 同名冲突 / 无主记录接管 / 主动下线 / 注销鉴权 / 心跳补发。
"""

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


def _device(**overrides) -> Device:
    now = datetime.now()
    data = {
        "device_id": "mis-aoi-31",
        "kind": "aoi",
        "name": "mis-aoi-31",
        "host": "192.168.1.31",
        "port": 9031,
        "registered_at": now,
        "last_heartbeat_at": now,
        "token": "",
    }
    data.update(overrides)
    return Device(**data)


def _payload(**overrides) -> dict:
    data = {"device_id": "mis-aoi-31", "name": "mis-aoi-31", "host": "192.168.1.31", "port": 9031}
    data.update(overrides)
    return data


def test_register_issues_token_and_hides_it_from_list():
    """首次注册签发验证码；列表接口不下发验证码。"""

    async def scenario(db) -> None:
        data = await device_service.register(db, "aoi", _payload())
        token = data.get("token")
        assert token and len(token) >= 16

        listed = await device_service.list_devices(db, "aoi")
        assert listed["items"][0]["device_id"] == "mis-aoi-31"
        assert "token" not in listed["items"][0]

    _run(scenario)


def test_register_same_device_requires_matching_token():
    """同名设备：带对验证码 = 重新注册；不带/带错 = 拒绝（不再默认覆盖）。"""

    async def scenario(db) -> None:
        first = await device_service.register(db, "aoi", _payload())
        token = first["token"]

        again = await device_service.register(db, "aoi", _payload(token=token))
        assert again["token"] == token

        with pytest.raises(ValueError, match="已存在同名设备"):
            await device_service.register(db, "aoi", _payload())
        with pytest.raises(ValueError, match="已存在同名设备"):
            await device_service.register(db, "aoi", _payload(token="wrong-token"))

    _run(scenario)


def test_register_takes_over_manual_placeholder():
    """手动登记的占位记录（无验证码）→ 真实客户端注册时接管并签发验证码。"""

    async def scenario(db) -> None:
        db.add(_device(manual=True))
        await db.commit()

        data = await device_service.register(db, "aoi", _payload())
        assert data["manual"] is False
        assert data["token"]

    _run(scenario)


def test_register_restores_online_after_stop():
    """主动下线后重新注册 → 立刻回到在线（否则只能等人工切回）。"""

    async def scenario(db) -> None:
        first = await device_service.register(db, "aoi", _payload())
        token = first["token"]

        stopped = await device_service.stop_client(
            db, "aoi", {"device_id": "mis-aoi-31", "token": token}
        )
        assert stopped["offline_forced"] is True
        assert stopped["online"] is False

        back = await device_service.register(db, "aoi", _payload(token=token))
        assert back["offline_forced"] is False
        assert back["online"] is True

    _run(scenario)


def test_stop_requires_token():
    """主动下线必须带对验证码，否则别的机器也能停掉这台设备。"""

    async def scenario(db) -> None:
        await device_service.register(db, "aoi", _payload())

        with pytest.raises(device_service.TokenError, match="^请确认是否本机$"):
            await device_service.stop_client(db, "aoi", {"device_id": "mis-aoi-31"})
        with pytest.raises(device_service.TokenError, match="^请确认是否本机$"):
            await device_service.stop_client(
                db, "aoi", {"device_id": "mis-aoi-31", "token": "wrong"}
            )

        data = await device_service.list_devices(db, "aoi")
        assert data["items"][0]["online"] is True

    _run(scenario)


def test_stop_missing_device_raises_lookup():
    async def scenario(db) -> None:
        with pytest.raises(LookupError):
            await device_service.stop_client(db, "aoi", {"device_id": "nope", "token": "x"})

    _run(scenario)


def test_stop_allows_legacy_device_without_token():
    """升级前的老设备没有验证码：不做校验，保证还能正常下线。"""

    async def scenario(db) -> None:
        db.add(_device())
        await db.commit()

        data = await device_service.stop_client(db, "aoi", {"device_id": "mis-aoi-31"})
        assert data["online"] is False

    _run(scenario)


def test_unregister_requires_token():
    """注销同样校验验证码：带错时设备保留，带对才删除。

    错误文案统一为「请确认是否本机」，不暴露设备 ID 与「去哪台机器补领」这类细节。
    """

    async def scenario(db) -> None:
        token = (await device_service.register(db, "aoi", _payload()))["token"]

        with pytest.raises(device_service.TokenError, match="^请确认是否本机$") as wrong:
            await device_service.unregister(
                db, "aoi", {"device_id": "mis-aoi-31", "token": "wrong"}
            )
        assert wrong.value.code == "token_mismatch"

        with pytest.raises(device_service.TokenError, match="^请确认是否本机$") as missing:
            await device_service.unregister(db, "aoi", {"device_id": "mis-aoi-31"})
        assert missing.value.code == "token_missing"
        assert "mis-aoi-31" not in str(missing.value)

        assert await db.scalar(select(Device).where(Device.device_id == "mis-aoi-31")) is not None

        await device_service.unregister(db, "aoi", {"device_id": "mis-aoi-31", "token": token})
        assert await db.scalar(select(Device).where(Device.device_id == "mis-aoi-31")) is None

    _run(scenario)


def test_admin_delete_ignores_token_and_cascades():
    """管理侧删除（控制台点删除）不需要验证码，同样级联清理负载分配。"""

    async def scenario(db) -> None:
        await device_service.register(db, "aoi", _payload())
        db.add(
            LoadAssignment(
                aoi_device_id="mis-aoi-31", infer_device_id="mis-infer-01", source="manual"
            )
        )
        await db.commit()

        info = await device_service.delete_device(db, "aoi", "mis-aoi-31")
        assert info["device_id"] == "mis-aoi-31"
        assert await db.scalar(select(Device).where(Device.device_id == "mis-aoi-31")) is None
        assert (await db.scalars(select(LoadAssignment))).all() == []

        # 已删除的设备再删 → LookupError（接口层转 410）
        with pytest.raises(LookupError):
            await device_service.delete_device(db, "aoi", "mis-aoi-31")

    _run(scenario)


def test_admin_delete_rejects_wrong_kind():
    """管理侧删除同样校验 kind，避免 AOI 页面误删推理机。"""

    async def scenario(db) -> None:
        await device_service.register(db, "infer", _payload(device_id="mis-infer-31"))

        with pytest.raises(LookupError):
            await device_service.delete_device(db, "aoi", "mis-infer-31")

    _run(scenario)


def test_heartbeat_never_issues_token():
    """心跳不签发验证码：否则旧客户端拿到却存不下来，会把 start/rm 锁死。"""

    async def scenario(db) -> None:
        first = await device_service.heartbeat(db, "aoi", _payload())
        assert "token" not in first

        token = (await device_service.register(db, "aoi", _payload()))["token"]
        again = await device_service.heartbeat(db, "aoi", _payload(token=token))
        assert "token" not in again
        # 心跳里带错验证码也不校验（老客户端不带 token 要能续心跳）
        await device_service.heartbeat(db, "aoi", _payload(token="wrong"))

    _run(scenario)
