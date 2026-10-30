"""负载分配纯函数 plan() 的单测。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from app.services.load_balance import MANUAL, plan

INFER = [f"mis-infer-{i:02d}" for i in range(1, 8)]
AOI = [f"mis-aoi-{i:02d}" for i in range(1, 11)]


def _loads(assign: dict[str, str]) -> dict[str, int]:
    return dict(sorted(Counter(assign.values()).items()))


def test_balanced_spread_for_new_devices():
    """5 台 AOI 先来，再 +5 台，应该均衡摊开，而不是都堆到一台。"""
    r1 = plan(aoi_ids=AOI[:5], infer_ids=INFER, capacity=4)
    r2 = plan(aoi_ids=AOI, infer_ids=INFER, capacity=4, sticky=r1["assign"])
    loads = _loads(r2["assign"])
    assert len(r2["unassigned"]) == 0
    assert max(loads.values()) - min(loads.values()) <= 1  # 均衡


def test_rebalance_fixes_historical_imbalance():
    """历史把 10 台全钉在一台（旧 bug 落库结果），应被温和重排。"""
    bad = {a: "mis-infer-01" for a in AOI}
    r = plan(aoi_ids=AOI, infer_ids=INFER, capacity=4, sticky=bad)
    loads = _loads(r["assign"])
    assert max(loads.values()) <= 2  # 不再 5/6 台挤一台
    assert max(loads.values()) - min(loads.values()) <= 1


def test_capacity_limits_and_unassigned():
    """1 拖 1、3 台 AOI、2 台推理机 → 2 台分配，1 台未分配。"""
    r = plan(aoi_ids=AOI[:3], infer_ids=INFER[:2], capacity=1)
    assert len(r["assign"]) == 2
    assert len(r["unassigned"]) == 1


def test_manual_binding_has_priority_and_can_exceed_capacity():
    """手动绑定优先级最高，且超容量也允许。"""
    manual = {AOI[0]: "mis-infer-07", AOI[1]: "mis-infer-07", AOI[2]: "mis-infer-07"}
    r = plan(aoi_ids=AOI[:5], infer_ids=INFER, capacity=1, manual=manual)
    assert r["source"][AOI[0]] == MANUAL
    assert r["assign"][AOI[0]] == "mis-infer-07"
    assert sum(1 for v in r["assign"].values() if v == "mis-infer-07") == 3


def test_manual_binding_to_offline_node_degrades():
    """手动指向离线推理机 → 降级，由动态临时承接，绑定目标仍保留。"""
    r = plan(aoi_ids=AOI[:3], infer_ids=INFER, capacity=4, manual={AOI[0]: "mis-infer-99"})
    assert AOI[0] in r["degraded"]
    assert r["assign"].get(AOI[0]) in INFER  # 有临时承接


def test_no_move_within_cooldown():
    """冷却窗口内的设备不会被迁移（防抖）。"""
    bad = {a: "mis-infer-01" for a in AOI}
    now = datetime.now()
    last_moved = {a: now for a in AOI}  # 全部刚移动过
    r = plan(aoi_ids=AOI, infer_ids=INFER, capacity=4, sticky=bad, last_moved=last_moved, now=now)
    assert r["moves"] == []  # 冷却内不迁


def test_revision_is_stable_across_equivalent_plans():
    """等价分配的 revision 应一致（前端判重）。"""
    from app.services.load_balance import _revision

    a = plan(aoi_ids=AOI, infer_ids=INFER, capacity=4)
    b = plan(aoi_ids=AOI, infer_ids=INFER, capacity=4)
    assert _revision(a["assign"], a["source"]) == _revision(b["assign"], b["source"])


def test_degraded_manual_binding_is_not_persisted_as_dynamic():
    """回归：手动绑定降级时不能插 dynamic 行（主键冲突会让整个接口 500）。"""
    import asyncio

    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.core.db import Base
    from app.models.load_assignment import LoadAssignment
    from app.services.load_balance import DYNAMIC, _persist_dynamic

    async def scenario() -> None:
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            db.add(
                LoadAssignment(
                    aoi_device_id="mis-aoi-04",
                    infer_device_id="mis-infer-02",
                    source=MANUAL,
                    note="",
                )
            )
            await db.commit()

            # 目标推理机离线 → 临时由 infer-01 承接，source 变成 dynamic
            changed = await _persist_dynamic(
                db, {"mis-aoi-04": "mis-infer-01"}, {"mis-aoi-04": DYNAMIC}
            )
            assert changed is False

            rows = (await db.scalars(select(LoadAssignment))).all()
            assert len(rows) == 1
            assert rows[0].source == MANUAL
            assert rows[0].infer_device_id == "mis-infer-02"  # 绑定目标保持不变
        await engine.dispose()

    asyncio.run(scenario())


def test_sticky_on_offline_node_is_migrated():
    """落库的历史分配指向已离线推理机时，AOI 必须迁到在线节点（离线机器不承接）。"""
    online = INFER[:3]
    sticky = {AOI[0]: INFER[5], AOI[1]: INFER[1]}
    r = plan(aoi_ids=AOI[:2], infer_ids=online, capacity=4, sticky=sticky)
    assert r["assign"][AOI[0]] in online  # 离线目标 → 迁移
    assert r["assign"][AOI[1]] == INFER[1]  # 在线目标 → sticky 保留
    assert INFER[5] not in r["assign"].values()


def test_direct_mode_keeps_aoi_on_offline_node():
    """直连模式：原推理机离线也不迁移，AOI 仍归它（failover=False）。"""
    online = INFER[:2]
    sticky = {AOI[0]: INFER[5]}  # 落库归属指向离线机器
    r = plan(
        aoi_ids=AOI[:1],
        infer_ids=online,
        capacity=4,
        sticky=sticky,
        failover=False,
        known_infer=INFER,
    )
    assert r["assign"][AOI[0]] == INFER[5]
    assert r["moves"] == []


def test_direct_mode_keeps_manual_binding_on_offline_node():
    """直连模式：手动绑定目标离线也不做「降级承接」。"""
    online = INFER[:2]
    r = plan(
        aoi_ids=AOI[:1],
        infer_ids=online,
        capacity=4,
        manual={AOI[0]: INFER[5]},
        failover=False,
        known_infer=INFER,
    )
    assert r["assign"][AOI[0]] == INFER[5]
    assert r["degraded"] == []


def test_dynamic_mode_still_fails_over():
    """动态负载模式：同样的离线目标会被改派到在线机器（对照上面两个用例）。"""
    online = INFER[:2]
    r = plan(
        aoi_ids=AOI[:1],
        infer_ids=online,
        capacity=4,
        sticky={AOI[0]: INFER[5]},
        failover=True,
        known_infer=INFER,
    )
    assert r["assign"][AOI[0]] in online


# ---------------------------------------------------------------------------
# 直连模式：endpoint 回填（推理机与主服务同机时上报回环地址）
# ---------------------------------------------------------------------------


def test_endpoint_rewritten_to_caller_host_for_loopback_infer():
    """同机推理机报 127.0.0.1 时，用 AOI 访问主服务用的地址回填，保证直连可用。"""
    from app.services.load_balance import endpoint_for_caller

    assert endpoint_for_caller("127.0.0.1:9101", "192.168.1.10") == "192.168.1.10:9101"
    assert endpoint_for_caller("localhost:9101", "10.0.0.9") == "10.0.0.9:9101"


def test_endpoint_kept_when_infer_on_other_host():
    """推理机在别的机器（非回环地址）时原样返回。"""
    from app.services.load_balance import endpoint_for_caller

    assert endpoint_for_caller("192.168.1.30:9101", "192.168.1.10") == "192.168.1.30:9101"


def test_endpoint_kept_without_caller_host():
    """拿不到请求 Host（如内部调用）时不动。"""
    from app.services.load_balance import endpoint_for_caller

    assert endpoint_for_caller("127.0.0.1:9101", "") == "127.0.0.1:9101"
    assert endpoint_for_caller("127.0.0.1:9101", None) == "127.0.0.1:9101"
