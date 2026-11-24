"""设备注册 / 心跳 / 在线状态 / 主动下线。

在线策略：
- 连续 3 个心跳周期（3 × 30s = 90s）未收到心跳 → 离线。
- 收到心跳或重新注册 → 立即恢复在线。
- 设备主动下线（`stop` 接口）→ 立即置离线，不必等心跳超时。

身份校验：
- 注册时服务端签发 `token`（验证码），设备侧落盘；
- 主动下线、注销都必须带上它，防止别的机器用同名 device_id 停掉别人的设备。
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.models.load_assignment import LoadAssignment

logger = logging.getLogger(__name__)

# 心跳周期 30s，连续 3 次未上报判定离线
HEARTBEAT_INTERVAL = 30
OFFLINE_AFTER = HEARTBEAT_INTERVAL * 3

VALID_KINDS = ("aoi", "infer")

KIND_LABELS = {"aoi": "AOI 客户端", "infer": "Infer 推理端"}


class TokenError(ValueError):
    """验证码缺失 / 不匹配。

    对外只给一句「请确认是否本机」：设备 ID、该去哪台机器补领这类信息属于
    排查细节，不该出现在给使用者看的提示里；需要排障时看服务端日志。
    `code` 供客户端区分「没带」和「带错」，不必匹配中文字案。
    """

    def __init__(self, code: str) -> None:
        super().__init__("请确认是否本机")
        self.code = code


def _is_online(last: datetime | None) -> bool:
    if last is None:
        return False
    return (datetime.now() - last).total_seconds() <= OFFLINE_AFTER


def _new_token() -> str:
    return secrets.token_urlsafe(24)


def _clip(value: object, limit: int) -> str:
    """把上报值规整成「去空白 + 限长」的字符串（None → 空串）。"""
    return str(value or "").strip()[:limit]


def _token_of(d: Device) -> str:
    """设备当前验证码（老库补列后为 NULL，统一按空串处理）。"""
    return (d.token or "").strip()


def _check_token(d: Device, token: str) -> None:
    """校验设备验证码。

    - 设备没有验证码（老数据 / 手动登记）→ 放行，保证升级期间旧设备还能停；
    - 设备有验证码 → 必须一致，否则拒绝。
    """
    stored = _token_of(d)
    if not stored:
        return
    token = (token or "").strip()
    if not token:
        logger.warning("拒绝操作 %s：请求未带验证码", d.device_id)
        raise TokenError("token_missing")
    if not secrets.compare_digest(stored, token):
        logger.warning("拒绝操作 %s：验证码不匹配（可能来自其它机器）", d.device_id)
        raise TokenError("token_mismatch")


def _to_dict(d: Device, include_token: bool = False) -> dict:
    """设备对外视图。

    在线判定：
    - 手动注册（manual）→ 不依赖心跳，默认常在线；
    - 自动注册 → 看最近心跳；
    - 任意设备被人工置离线（offline_forced）→ 一律离线，且不参与负载分配。

    `token` 只在注册/心跳这类「设备自己的通道」里返回，列表接口不下发。
    """
    manual = bool(d.manual)
    forced = bool(d.offline_forced)
    if manual:
        online = not forced
    else:
        online = _is_online(d.last_heartbeat_at) and not forced

    data = {
        "id": d.id,
        "device_id": d.device_id,
        "kind": d.kind,
        "kind_label": KIND_LABELS.get(d.kind, d.kind),
        "name": d.name,
        "host": d.host,
        "port": d.port,
        "version": d.version,
        # 设备自述信息（线体 / 描述）：老数据补列后为 NULL，统一按空串
        "line": getattr(d, "line", "") or "",
        "description": getattr(d, "description", "") or "",
        "online": online,
        "status": "online" if online else "offline",
        "manual": manual,
        "offline_forced": forced,
        "needs_heartbeat": not manual,
        "registered_at": d.registered_at.isoformat(timespec="seconds"),
        "last_heartbeat_at": d.last_heartbeat_at.isoformat(timespec="seconds"),
    }
    if include_token:
        data["token"] = _token_of(d)
    return data


async def _get(db: AsyncSession, device_id: str) -> Device | None:
    return await db.scalar(select(Device).where(Device.device_id == device_id))


async def register(db: AsyncSession, kind: str, payload: dict) -> dict:
    """注册设备：新设备签发验证码，老设备需带同一验证码才能「重新注册」。

    同名冲突策略（对应 CLI 的 start 前置校验）：
    - 设备不存在 → 新建并签发 token；
    - 设备存在且 token 一致 → 升级为「重新注册」（更新地址、恢复在线）；
    - 设备存在但本地还没有 token（手动登记占位 / 心跳自动注册 / 升级前的老数据）
      → 视为无主，接管并签发新 token；
    - 设备存在且 token 不一致 → 报错，不再默认覆盖。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    token = str(payload.get("token") or "").strip()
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
            line=_clip(payload.get("line"), 64),
            description=_clip(payload.get("description"), 255),
            registered_at=now,
            last_heartbeat_at=now,
            token=_new_token(),
        )
        db.add(device)
    else:
        stored = _token_of(device)
        if stored:
            if token != stored:
                raise ValueError(
                    f"已存在同名设备：{device_id}"
                    f"（如确认要换机器接入，请先在原机器执行 stop + rm，或换一个设备名）"
                )
        else:
            # 无主记录（手动占位 / 心跳自动注册 / 升级前老数据）：接管并签发验证码
            device.token = _new_token()
        # 重新注册：更新信息与类型，并立即上线
        device.kind = kind
        device.name = str(payload.get("name") or device.name or device_id)
        device.host = str(payload.get("host") or device.host)
        device.port = int(payload.get("port") or device.port or 0)
        device.version = str(payload.get("version") or device.version)
        # 设备自述信息：配置里带了就更新（改配置后重启即生效），没带则保留原值
        line = _clip(payload.get("line"), 64)
        description = _clip(payload.get("description"), 255)
        if line:
            device.line = line
        if description:
            device.description = description
        device.last_heartbeat_at = now
        # 真实客户端来注册了 → 接管此前的「手动注册」占位记录
        device.manual = False
        # 设备明确声明「我上线了」：清掉上一次主动下线 / 人工置离线的标记
        device.offline_forced = False

    await db.commit()
    await db.refresh(device)
    return _to_dict(device, include_token=True)


async def register_manual(db: AsyncSession, kind: str, payload: dict) -> dict:
    """手动注册设备：现场没部署客户端时用它占位。

    与自动注册共用 devices 表，只是 `manual=True`：不依赖心跳、默认常在线。
    同一 device_id 已存在时拒绝，避免覆盖真实设备的心跳记录。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("设备 ID 不能为空")
    if len(device_id) > 64:
        raise ValueError("设备 ID 不能超过 64 个字符")

    if await _get(db, device_id) is not None:
        raise ValueError(f"设备已存在：{device_id}（请先删除原记录，或换一个 ID）")

    now = datetime.now()
    device = Device(
        device_id=device_id,
        kind=kind,
        name=str(payload.get("name") or device_id).strip()[:128] or device_id,
        host=str(payload.get("host") or "").strip()[:128],
        port=int(payload.get("port") or 0),
        version=str(payload.get("version") or "manual")[:32],
        line=_clip(payload.get("line"), 64),
        description=_clip(payload.get("description"), 255),
        manual=True,
        offline_forced=False,
        registered_at=now,
        last_heartbeat_at=now,
    )
    db.add(device)
    await db.commit()
    await db.refresh(device)
    return _to_dict(device)


async def set_presence(db: AsyncSession, kind: str, payload: dict) -> dict:
    """人工切换在线/离线（维护开关）。

    离线 = 置 `offline_forced`，优先级高于心跳与手动注册，负载分配会跳过它；
    切回在线则清除该标记：手动注册的设备回到常在线，自动注册的重新按心跳判定。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")
    online = payload.get("online")
    if not isinstance(online, bool):
        raise ValueError("online 必须是布尔值")

    device = await _get(db, device_id)
    if device is None or device.kind != kind:
        raise LookupError(f"{kind} 设备不存在：{device_id}")

    device.offline_forced = not online
    await db.commit()
    await db.refresh(device)
    return _to_dict(device)


async def heartbeat(db: AsyncSession, kind: str, payload: dict) -> dict:
    """心跳上报；设备不存在时按最小信息自动注册（保证首次遗漏注册也能上线）。

    心跳**不签发验证码**：验证码只由 register 签发。否则旧版客户端（不认 token）
    会在心跳里被动拿到一个自己存不下来的验证码，把后续 start/rm 全锁死。
    心跳也不校验验证码：老客户端不带 token 也要能续心跳。
    """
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
            line=_clip(payload.get("line"), 64),
            description=_clip(payload.get("description"), 255),
            registered_at=now,
            last_heartbeat_at=now,
        )
        db.add(device)
    else:
        device.last_heartbeat_at = now
        # 真实客户端在心跳 → 接管此前的「手动注册」占位记录
        # （人工置离线的状态保留，由使用者自己切回在线）
        device.manual = False
        # 地址可能在运行期变化（笔记本换网络/换网卡，重新探测出新的局域网 IP），
        # 心跳里带着就同步，否则 endpoint 会一直停在首次注册时的旧地址。
        # 端口在 rm 之前不变，这里也一并纠正历史脏数据（如测试残留的 19xxx）。
        host = str(payload.get("host") or "").strip()
        port = int(payload.get("port") or 0)
        if host and host != device.host:
            device.host = host
        if port and port != device.port:
            device.port = port
        # 线体 / 描述同理：设备侧改了配置，心跳里带着就同步过来
        line = _clip(payload.get("line"), 64)
        description = _clip(payload.get("description"), 255)
        if line and line != device.line:
            device.line = line
        if description and description != device.description:
            device.description = description

    await db.commit()
    await db.refresh(device)
    return _to_dict(device)


async def stop_client(db: AsyncSession, kind: str, payload: dict) -> dict:
    """设备主动下线：立即置离线，不必等心跳超时（心跳逻辑保持不变）。

    只影响「在线状态」这一个维度：设备记录保留，重新 start 时 register 会清掉标记。
    必须带对验证码，否则别的机器拿同名 device_id 就能把设备停掉。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    if device is None or device.kind != kind:
        raise LookupError(f"{kind} 设备不存在：{device_id}")

    _check_token(device, str(payload.get("token") or ""))

    device.offline_forced = True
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

    与 register 对称；设备不存在时抛 LookupError（接口层转 410），
    让调用方可以区分「已删除」和「服务异常」。
    必须带对验证码，避免别的机器把同名设备删掉。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    if device is None or device.kind != kind:
        raise LookupError(f"{kind} 设备不存在：{device_id}")

    _check_token(device, str(payload.get("token") or ""))
    return await _purge(db, device)


async def _purge(db: AsyncSession, device: Device) -> dict:
    """删除设备记录，并级联清理它的负载分配（避免同名设备重建继承旧绑定）。"""
    info = {"device_id": device.device_id, "kind": device.kind, "name": device.name}
    await db.execute(
        delete(LoadAssignment).where(LoadAssignment.aoi_device_id == device.device_id)
    )
    await db.delete(device)
    await db.commit()
    return info


async def delete_device(db: AsyncSession, kind: str, device_id: str) -> dict:
    """管理侧删除设备：不校验设备验证码（Web 设备管理页用）。

    与 `unregister` 的分工：
    - `unregister`：设备自删，必须带自己的验证码，防止别的机器冒名删设备；
    - `delete_device`：人在控制台点删除，手上不可能有设备的验证码。
      设备锁死（验证码丢失）时这也是唯一的清理入口。
    """
    if kind not in VALID_KINDS:
        raise ValueError("未知设备类型")

    device_id = (device_id or "").strip()
    if not device_id:
        raise ValueError("device_id 不能为空")

    device = await _get(db, device_id)
    if device is None or device.kind != kind:
        raise LookupError(f"{kind} 设备不存在：{device_id}")

    return await _purge(db, device)
