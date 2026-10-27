"""设备注册 / 心跳 / 在线状态。

在线策略：
- 连续 3 个心跳周期（3 × 30s = 90s）未收到心跳 → 离线。
- 收到心跳或重新注册 → 立即恢复在线。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.models.load_assignment import LoadAssignment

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
        # 地址可能在运行期变化（笔记本换网络/换网卡，重新探测出新的局域网 IP），
        # 心跳里带着就同步，否则 endpoint 会一直停在首次注册时的旧地址。
        # 端口在 rm 之前不变，这里也一并纠正历史脏数据（如测试残留的 19xxx）。
        host = str(payload.get("host") or "").strip()
        port = int(payload.get("port") or 0)
        if host and host != device.host:
            device.host = host
        if port and port != device.port:
            device.port = port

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


async def unregister(db: AsyncSession, kind: str, payload: dict) -> dict:
    """注销设备：删除设备记录，并级联清理它的负载分配（含手动绑定）。

    与 register 对称；设备不存在时抛 LookupError（接口层转 404），
    让调用方可以区分「已删除」和「服务异常」。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    if device is None or device.kind != kind:
        raise LookupError(f"{kind} 设备不存在：{device_id}")

    info = {"device_id": device.device_id, "kind": device.kind, "name": device.name}

    # 级联：删除该设备的负载分配，避免残留手动绑定（同名设备重建会继承旧绑定）
    await db.execute(
        delete(LoadAssignment).where(LoadAssignment.aoi_device_id == device_id)
    )
    await db.delete(device)
    await db.commit()
    return info
