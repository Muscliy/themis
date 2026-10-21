"""设备注册 / 心跳 / 在线状态。

在线策略：
- 连续 3 个心跳周期（3 × 30s = 90s）未收到心跳 → 离线。
- 收到心跳或重新注册 → 立即恢复在线。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device

# 心跳周期 30s，连续 3 次未上报判定离线
HEARTBEAT_INTERVAL = 30
OFFLINE_AFTER = HEARTBEAT_INTERVAL * 3

VALID_KINDS = ("aoi", "infer")

KIND_LABELS = {"aoi": "AOI 客户端", "infer": "Infer 推理端"}


def _is_online(last: datetime | None) -> bool:
    if last is None:
        return False
    return (datetime.now() - last).total_seconds() <= OFFLINE_AFTER


def _to_dict(d: Device) -> dict:
    online = _is_online(d.last_heartbeat_at)
    return {
        "id": d.id,
        "device_id": d.device_id,
        "kind": d.kind,
        "kind_label": KIND_LABELS.get(d.kind, d.kind),
        "name": d.name,
        "host": d.host,
        "port": d.port,
        "version": d.version,
        "online": online,
        "status": "online" if online else "offline",
        "registered_at": d.registered_at.isoformat(timespec="seconds"),
        "last_heartbeat_at": d.last_heartbeat_at.isoformat(timespec="seconds"),
    }


async def _get(db: AsyncSession, device_id: str) -> Device | None:
    return await db.scalar(select(Device).where(Device.device_id == device_id))


async def register(db: AsyncSession, kind: str, payload: dict) -> dict:
    """注册设备；已存在则更新信息并刷新心跳（视为上线）。"""
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    now = datetime.now()
    if device is None:
        device = Device(
            device_id=device_id,
            kind=kind,
            name=str(payload.get("name") or device_id),
            host=str(payload.get("host") or ""),
            port=int(payload.get("port") or 0),
            version=str(payload.get("version") or ""),
            registered_at=now,
            last_heartbeat_at=now,
        )
        db.add(device)
    else:
        # 重新注册：更新信息与类型，并立即上线
        device.kind = kind
        device.name = str(payload.get("name") or device.name or device_id)
        device.host = str(payload.get("host") or device.host)
        device.port = int(payload.get("port") or device.port or 0)
        device.version = str(payload.get("version") or device.version)
        device.last_heartbeat_at = now

    await db.commit()
    await db.refresh(device)
    return _to_dict(device)


async def heartbeat(db: AsyncSession, kind: str, payload: dict) -> dict:
    """心跳上报；设备不存在时按最小信息自动注册（保证首次遗漏注册也能上线）。"""
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    now = datetime.now()
    if device is None:
        device = Device(
            device_id=device_id,
            kind=kind,
            name=str(payload.get("name") or device_id),
            host=str(payload.get("host") or ""),
            port=int(payload.get("port") or 0),
            version=str(payload.get("version") or ""),
            registered_at=now,
            last_heartbeat_at=now,
        )
        db.add(device)
    else:
        device.last_heartbeat_at = now

    await db.commit()
    await db.refresh(device)
    return _to_dict(device)


async def list_devices(db: AsyncSession, kind: str | None = None) -> dict:
    """设备列表（按最近心跳倒序），带在线状态。"""
    stmt = select(Device).order_by(Device.last_heartbeat_at.desc())
    if kind:
        stmt = stmt.where(Device.kind == kind)
    rows = (await db.scalars(stmt)).all()
    items = [_to_dict(d) for d in rows]
    return {
        "items": items,
        "total": len(items),
        "online": sum(1 for i in items if i["online"]),
        "offline_after": OFFLINE_AFTER,
    }
