"""负载分配服务：把在线 AOI 设备分配到在线推理机。

两条互不冲突的来源，优先级从高到低：

1. **手动绑定**（source=manual）：用户在「负载管理」里手动指定某台 AOI 固定由
   某台推理机服务，优先级最高，均衡器永不迁移；目标推理机离线时保留绑定、临时
   降级由动态承接，恢复后自动回到绑定机器。
2. **动态分配**（source=dynamic）：按「负载策略」（1 台推理机服务 N 台 AOI）计算，
   目标是尽量均衡且不超容量。分配结果**落库**作为 sticky 记忆：重启、心跳恢复、
   多 worker 之间，设备都不会被重新分配到别处。

分配算法
--------
1. 手动绑定优先落位（计入容量，即使超容量也允许）；
2. 动态设备先复用落库的历史分配（目标在线且有余量），保证 sticky；
3. 新设备/被释放的设备挂到「负载最小且未满」的节点（零迁移成本）；
4. 历史不平衡会触发**温和重排**：某节点负载与最闲节点差 ≥ 阈值才迁移，且同一台
   AOI 在冷却窗口内不重复迁移，避免抖动导致推理机频繁换模型；
5. 放不下的进 `unassigned`，由前端提示扩机器或调大策略。
"""

from __future__ import annotations

import ipaddress
import logging
import zlib
from collections import Counter
from datetime import datetime
from typing import Any, Iterable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import system_config
from app.models.device import Device
from app.models.load_assignment import LoadAssignment

logger = logging.getLogger(__name__)

# 重排阈值：节点负载与最闲节点差 ≥ 该值才迁移
REBALANCE_THRESHOLD = 2
# 冷却窗口：同一台 AOI 在该秒数内不重复迁移
MOVE_COOLDOWN_SEC = 60

MANUAL = "manual"
DYNAMIC = "dynamic"


# ---------------------------------------------------------------------------
# 纯函数：分配核心（便于单测）
# ---------------------------------------------------------------------------

def plan(
    *,
    aoi_ids: Iterable[str],
    infer_ids: Iterable[str],
    capacity: int,
    manual: dict[str, str] | None = None,
    sticky: dict[str, str] | None = None,
    last_moved: dict[str, datetime] | None = None,
    threshold: int = REBALANCE_THRESHOLD,
    cooldown: int = MOVE_COOLDOWN_SEC,
    now: datetime | None = None,
    failover: bool = True,
    known_infer: Iterable[str] | None = None,
) -> dict[str, Any]:
    """计算分配结果，返回：

    - ``assign``: aoi → infer
    - ``source``: aoi → manual | dynamic
    - ``degraded``: 手动绑定但目标推理机离线的 aoi（临时由动态承接）
    - ``unassigned``: 放不下的 aoi
    - ``moves``: 本次迁移 [(aoi, from_infer, to_infer)]

    ``failover=False``（直连模式）时不迁移：推理机离线，其 AOI 仍保留在原机器上，
    等机器恢复；只有 ``failover=True``（动态负载模式）才会改派到其它在线机器。
    ``known_infer`` 是**已注册**的全部推理机（含离线），用于判断能否保留归属。
    """
    now = now or datetime.now()
    manual = manual or {}
    sticky = sticky or {}
    last_moved = last_moved or {}

    aoi_set = set(aoi_ids)
    infer_set = set(infer_ids)
    infer_list = sorted(infer_set)
    known = set(known_infer) if known_infer is not None else set(infer_set)

    assign: dict[str, str] = {}
    source: dict[str, str] = {}
    degraded: list[str] = []
    load: Counter[str] = Counter()

    # 1) 手动绑定优先（最高优先级）
    for aoi in sorted(aoi_set):
        target = manual.get(aoi)
        if not target:
            continue
        if target in infer_set:
            assign[aoi] = target
            source[aoi] = MANUAL
            load[target] += 1
        elif not failover and target in known:
            # 直连模式：不迁移，保持指向原机器（离线）
            assign[aoi] = target
            source[aoi] = MANUAL
            load[target] += 1
        else:
            degraded.append(aoi)  # 目标离线 → 交给动态临时承接

    # 动态池 = 在线 AOI 中未被手动固定落位的（含降级的手动设备）
    dynamic_pool = sorted(aoi_set - set(assign))
    remaining_cap = {n: capacity - load[n] for n in infer_list}

    # 2) sticky：复用落库的动态历史分配（目标在线且有余量）
    keep: dict[str, str] = {}
    for aoi in dynamic_pool:
        n = sticky.get(aoi)
        if n in infer_set and remaining_cap.get(n, 0) > 0:
            keep[aoi] = n
            remaining_cap[n] -= 1
            load[n] += 1
            source[aoi] = DYNAMIC
        elif not failover and n and n in known:
            # 直连模式：原机器离线也保留归属，不改派
            keep[aoi] = n
            load[n] += 1
            source[aoi] = DYNAMIC

    # 3) 未落位设备挂到负载最小且未满的节点（新设备零迁移成本）
    for aoi in dynamic_pool:
        if aoi in keep:
            continue
        candidates = [n for n in infer_list if remaining_cap[n] > 0]
        if not candidates:
            break
        n = min(candidates, key=lambda x: (load[x], x))
        keep[aoi] = n
        remaining_cap[n] -= 1
        load[n] += 1
        source[aoi] = DYNAMIC

    unassigned = [a for a in dynamic_pool if a not in keep]

    # 4) 温和重排：把过载节点的设备迁到最闲节点（阈值 + 冷却）
    moves: list[tuple[str, str, str]] = []
    guard = 0
    while guard < len(dynamic_pool) * 2 + 16:
        guard += 1
        occupied = [n for n in infer_list if load[n] > 0]
        idle = [n for n in infer_list if remaining_cap[n] > 0]
        if not occupied or not idle:
            break
        most = max(occupied, key=lambda n: (load[n], n))
        least = min(idle, key=lambda n: (load[n], n))
        if load[most] - load[least] < threshold:
            break  # 已足够均衡
        # 从过载节点挑一台可迁移的动态设备：冷却窗口内的不迁，优先最久未迁移者
        candidates = [
            a
            for a, n in keep.items()
            if n == most
            and source.get(a) == DYNAMIC
            and (now - last_moved.get(a, datetime.min)).total_seconds() >= cooldown
        ]
        if not candidates:
            break
        aoi = min(candidates, key=lambda a: last_moved.get(a, datetime.min))
        keep[aoi] = least
        load[most] -= 1
        remaining_cap[most] += 1
        load[least] += 1
        remaining_cap[least] -= 1
        moves.append((aoi, most, least))

    assign.update(keep)
    return {
        "assign": assign,
        "source": source,
        "degraded": degraded,
        "unassigned": unassigned,
        "moves": moves,
    }


def _revision(assign: dict[str, str], source: dict[str, str]) -> int:
    """用分配结果算一个稳定哈希，作为前端轮询判重用的 revision（跨进程稳定）。"""
    key = "|".join(sorted(f"{a}:{source.get(a, '')}:{assign.get(a, '')}" for a in assign))
    return zlib.crc32(key.encode("utf-8"))


# ---------------------------------------------------------------------------
# 数据库读写
# ---------------------------------------------------------------------------

async def _load_manual(db: AsyncSession) -> tuple[dict[str, str], dict[str, str]]:
    rows = (await db.scalars(select(LoadAssignment))).all()
    manual = {r.aoi_device_id: r.infer_device_id for r in rows if r.source == MANUAL}
    notes = {r.aoi_device_id: r.note for r in rows if r.source == MANUAL}
    return manual, notes


async def _load_sticky(db: AsyncSession) -> dict[str, tuple[str, datetime]]:
    rows = (
        await db.scalars(select(LoadAssignment).where(LoadAssignment.source == DYNAMIC))
    ).all()
    return {r.aoi_device_id: (r.infer_device_id, r.updated_at) for r in rows}


async def _persist_dynamic(
    db: AsyncSession, assign: dict[str, str], source: dict[str, str]
) -> bool:
    """把动态分配落库：新分配或发生迁移才写，历史行保留作 sticky。返回是否有变化。

    注意：手动绑定降级（目标推理机离线、临时由别的机器承接）时**不落库** ——
    aoi_device_id 是主键，这些 AOI 已经有 manual 行，再插 dynamic 行会撞主键；
    而且降级只是临时状态，绑定本身才是需要长期保留的记录。
    """
    rows = (await db.scalars(select(LoadAssignment))).all()
    existing = {r.aoi_device_id: r for r in rows}
    now = datetime.now()
    changed = False
    for aoi, infer in assign.items():
        if source.get(aoi) != DYNAMIC:
            continue
        row = existing.get(aoi)
        if row is None:
            db.add(
                LoadAssignment(
                    aoi_device_id=aoi,
                    infer_device_id=infer,
                    source=DYNAMIC,
                    assigned_at=now,
                    updated_at=now,
                )
            )
            changed = True
        elif row.source == MANUAL:
            continue  # 降级中的手动绑定：保留绑定行，临时分配不入库
        elif row.infer_device_id != infer:
            row.infer_device_id = infer
            row.updated_at = now
            changed = True

    try:
        await db.commit()
    except Exception:
        # 落库异常不该让「负载管理」整页挂掉：回滚后本次只返回内存计算结果
        await db.rollback()
        logger.exception("负载分配落库失败，本次仅返回计算结果")
        return False
    return changed


async def _devices(db: AsyncSession, kind: str) -> list[dict]:
    from app.services import devices as device_service

    return (await device_service.list_devices(db, kind))["items"]


# ---------------------------------------------------------------------------
# 查询入口
# ---------------------------------------------------------------------------

async def compute(db: AsyncSession) -> dict[str, Any]:
    """读取设备 + 配置 → 计算并落库 → 返回结构化的分配状态。"""
    aoi = await _devices(db, "aoi")
    infer = await _devices(db, "infer")
    online_aoi = [d for d in aoi if d["online"]]
    online_infer = [d for d in infer if d["online"]]

    policy = system_config.get_load_policy()
    capacity = system_config.policy_capacity(policy)

    manual, notes = await _load_manual(db)
    sticky_raw = await _load_sticky(db)
    sticky = {a: n for a, (n, _) in sticky_raw.items()}
    last_moved = {a: t for a, (_, t) in sticky_raw.items()}

    run_mode = system_config.get_run_mode()
    result = plan(
        aoi_ids=[d["device_id"] for d in online_aoi],
        infer_ids=[d["device_id"] for d in online_infer],
        capacity=capacity,
        manual=manual,
        sticky=sticky,
        last_moved=last_moved,
        # 动态负载：推理机离线就把 AOI 改派到别的机器；直连：不改派，等机器恢复
        failover=run_mode == system_config.RUN_MODE_DYNAMIC,
        known_infer=[d["device_id"] for d in infer],
    )

    changed = await _persist_dynamic(db, result["assign"], result["source"])

    # updated_at 只在分配确实变化时推进，避免页面显示「一直在变」的误导
    if changed:
        updated_at = datetime.now().isoformat(timespec="seconds")
    elif sticky_raw:
        updated_at = max(t for _, t in sticky_raw.values()).isoformat(timespec="seconds")
    else:
        updated_at = None

    aoi_by_id = {d["device_id"]: d for d in online_aoi}

    def aoi_item(device_id: str) -> dict:
        d = aoi_by_id.get(device_id)
        is_degraded = device_id in result["degraded"]
        src = MANUAL if is_degraded else result["source"].get(device_id, DYNAMIC)
        item = {
            "device_id": device_id,
            "name": (d or {}).get("name", device_id),
            "online": bool(d),
            "endpoint": f"{d['host']}:{d['port']}" if d and d["host"] else "",
            "source": src,
            "degraded": is_degraded,
            "infer_device_id": result["assign"].get(device_id, ""),
        }
        if src == MANUAL:
            item["binding"] = manual.get(device_id, "")
            item["note"] = notes.get(device_id, "")
        return item

    # 已注册的推理机全部返回：离线的也显示（红色状态），只是不参与分配
    nodes = []
    for node in infer:
        online = bool(node["online"])
        members = sorted(a for a, n in result["assign"].items() if n == node["device_id"])
        nodes.append(
            {
                "device_id": node["device_id"],
                "name": node["name"],
                "endpoint": f"{node['host']}:{node['port']}" if node["host"] else "",
                "version": node["version"],
                "online": online,
                "last_heartbeat_at": node["last_heartbeat_at"],
                "capacity": capacity,
                "load": len(members),
                "manual_count": sum(
                    1 for a in members if result["source"].get(a) == MANUAL
                ),
                "assigned": [aoi_item(a) for a in members],
            }
        )
    # 在线优先，其次按设备名
    nodes.sort(key=lambda n: (not n["online"], n["device_id"]))

    unassigned = [aoi_item(a) for a in result["unassigned"]]
    degraded_view = [aoi_item(a) for a in result["degraded"] if a in result["assign"]]

    return {
        "policy": policy,
        "policy_label": system_config.policy_label(policy),
        "capacity": capacity,
        "run_mode": system_config.get_run_mode(),
        "revision": _revision(result["assign"], result["source"]),
        "updated_at": updated_at,
        "nodes": nodes,
        "unassigned": unassigned,
        "degraded": degraded_view,
        "aoi_online": len(online_aoi),
        "infer_online": len(online_infer),
        "infer_total": len(infer),
        "moves": result["moves"],
    }


async def get_state(db: AsyncSession) -> dict:
    """负载分配全貌（供「负载管理」页）。"""
    return await compute(db)


def endpoint_for_caller(endpoint: str, caller_host: str | None) -> str:
    """把「推理机上报的回环地址」换成调用方真正连得上的地址。

    推理机与主服务同机时会报 127.0.0.1（本地开发切网不受影响），
    但直连模式下 AOI 是拿这个 endpoint 直接发推理请求的：
    只要 AOI 是经「某地址」访问到主服务的，那它用同一个地址就能访问到同机的推理机。
    所以这里用请求的 Host 回填，AOI 换到别的机器也不用手改配置。
    """
    if not endpoint or not caller_host:
        return endpoint
    host, sep, port = endpoint.rpartition(":")
    if not sep or not _is_loopback(host):
        return endpoint
    return f"{caller_host}:{port}"


def _is_loopback(host: str) -> bool:
    h = (host or "").strip().lower().strip("[]")
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


async def resolve_node(db: AsyncSession, aoi_device_id: str, caller_host: str | None = None) -> dict:
    """查询某台 AOI 当前由哪台推理机服务（供 AOI 直连模式调用推理 API 使用）。

    caller_host 是 AOI 访问主服务时用的主机名，用来纠正「推理机与主服务同机」
    情况下上报的回环地址（见 endpoint_for_caller）。
    """
    state = await compute(db)
    for node in state["nodes"]:
        for aoi in node["assigned"]:
            if aoi["device_id"] == aoi_device_id:
                return {
                    "aoi_device_id": aoi_device_id,
                    "assigned": True,
                    "infer_device_id": node["device_id"],
                    "endpoint": endpoint_for_caller(node["endpoint"], caller_host),
                    "source": aoi["source"],
                    "degraded": aoi["degraded"],
                    "policy": state["policy"],
                    "run_mode": state["run_mode"],
                }
    return {
        "aoi_device_id": aoi_device_id,
        "assigned": False,
        "infer_device_id": "",
        "endpoint": "",
        "source": "",
        "degraded": False,
        "policy": state["policy"],
        "run_mode": state["run_mode"],
    }


# ---------------------------------------------------------------------------
# 手动绑定 CRUD
# ---------------------------------------------------------------------------

async def list_bindings(db: AsyncSession) -> list[dict]:
    rows = (
        await db.scalars(select(LoadAssignment).where(LoadAssignment.source == MANUAL))
    ).all()
    return [
        {
            "aoi_device_id": r.aoi_device_id,
            "infer_device_id": r.infer_device_id,
            "note": r.note,
            "assigned_at": r.assigned_at.isoformat(timespec="seconds"),
            "updated_at": r.updated_at.isoformat(timespec="seconds"),
        }
        for r in rows
    ]


async def set_binding(
    db: AsyncSession, aoi_device_id: str, infer_device_id: str, note: str = ""
) -> dict:
    aoi = await db.scalar(select(Device).where(Device.device_id == aoi_device_id))
    if aoi is None or aoi.kind != "aoi":
        raise ValueError(f"AOI 设备不存在：{aoi_device_id}")
    target = await db.scalar(select(Device).where(Device.device_id == infer_device_id))
    if target is None or target.kind != "infer":
        raise ValueError(f"推理机不存在：{infer_device_id}")

    now = datetime.now()
    row = await db.get(LoadAssignment, aoi_device_id)
    if row is None:
        row = LoadAssignment(
            aoi_device_id=aoi_device_id,
            infer_device_id=infer_device_id,
            source=MANUAL,
            note=note,
            assigned_at=now,
            updated_at=now,
        )
        db.add(row)
    else:
        row.source = MANUAL
        row.infer_device_id = infer_device_id
        row.note = note
        row.updated_at = now
    await db.commit()
    await db.refresh(row)
    return {
        "aoi_device_id": row.aoi_device_id,
        "infer_device_id": row.infer_device_id,
        "source": row.source,
        "note": row.note,
        "updated_at": row.updated_at.isoformat(timespec="seconds"),
    }


async def remove_binding(db: AsyncSession, aoi_device_id: str) -> bool:
    row = await db.get(LoadAssignment, aoi_device_id)
    if row is None or row.source != MANUAL:
        return False
    await db.execute(
        delete(LoadAssignment).where(LoadAssignment.aoi_device_id == aoi_device_id)
    )
    await db.commit()
    return True
