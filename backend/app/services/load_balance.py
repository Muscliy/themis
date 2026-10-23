"""负载策略管理器：把在线 AOI 设备分配到在线推理机。

职责
----
- 读取系统配置中的「负载策略」（`1:4` = 1 台推理机服务 4 台 AOI），按容量把
  AOI 设备分组挂到推理机上；
- **只依赖负载策略**，与运行模式（动态负载 / 直连）无关：运行模式只决定 AOI 把
  推理请求发给主服务还是直接发给推理机；
- 系统设置更新后由 `on_config_changed()` 同步失效并重算；
- 分配是 sticky 的：AOI 重启、新增设备、心跳抖动都不会打乱已有分配，只有拓扑
  或策略变化时才迁移，避免推理机频繁换模型；
- 所有状态在进程内维护，重启后按当前拓扑重新计算。

分配算法
--------
1. 收集在线 AOI、在线推理机，按 device_id 排序（保证结果确定）；
2. 保留仍然有效的历史分配（AOI 与推理机都还在线，且推理机未超额）；
3. 推理机超容量时，多出的 AOI（按 device_id 倒序）先释放；
4. 未分配的 AOI 依次挂到「负载最小且未满」的推理机上，平局按 device_id；
5. 没有可用容量时进入 `unassigned`，由前端提示扩推理机或调大策略。
"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Iterable

from app.core import system_config


class LoadPolicyManager:
    """推理机分配策略管理器（进程内单例）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._policy: str = ""
        self._assign: dict[str, str] = {}  # aoi device_id → infer device_id
        self._revision = 0
        self._changed_at: str | None = None

    # ---------- 策略同步 ----------

    def on_config_changed(self, policy: str | None = None) -> None:
        """系统设置更新后调用，下次读取时按新策略重算。

        只有「负载策略」变化才需要重排；仅切换运行模式时保留已有分配，
        避免无谓地让推理机换模型。
        """
        with self._lock:
            target = policy or system_config.get_load_policy()
            if target == self._policy:
                return  # 策略没变：保留现有分配
            self._policy = ""
            self._assign = {}
            # revision / changed_at 由下一次 assign() 按实际结果更新

    # ---------- 核心分配 ----------

    def _plan(
        self, policy: str, aoi_ids: list[str], infer_ids: list[str]
    ) -> dict[str, str]:
        """纯函数式重排：返回 aoi → infer 的映射。调用方需持有锁。"""
        capacity = system_config.policy_capacity(policy)
        aoi_set = set(aoi_ids)
        infer_set = set(infer_ids)

        # 1) 保留仍有效的历史分配
        keep = {
            aoi: node
            for aoi, node in self._assign.items()
            if aoi in aoi_set and node in infer_set
        }

        # 2) 推理机超容量（例如策略从 1:8 改成 1:2）时释放多出来的
        load: dict[str, int] = {n: 0 for n in infer_ids}
        for node in keep.values():
            load[node] += 1
        for node in infer_ids:
            if load[node] <= capacity:
                continue
            # 同一推理机上按 device_id 倒序释放，保留编号靠前的
            members = sorted([a for a, n in keep.items() if n == node], reverse=True)
            for aoi in members[: load[node] - capacity]:
                keep.pop(aoi, None)
                load[node] -= 1

        # 3) 未分配的 AOI 依次挂到负载最小的推理机
        for aoi in sorted(aoi_set - set(keep)):
            candidates = [n for n in infer_ids if load[n] < capacity]
            if not candidates:
                break
            node = min(candidates, key=lambda n: (load[n], n))
            keep[aoi] = node
            load[node] += 1

        return keep

    def assign(
        self, policy: str, aoi_ids: Iterable[str], infer_ids: Iterable[str]
    ) -> dict[str, str]:
        """按策略重算并缓存分配结果。"""
        aoi_list = sorted(set(aoi_ids))
        infer_list = sorted(set(infer_ids))
        with self._lock:
            if policy != self._policy:
                # 策略变更：上一版分配的容量假设已失效，整体重排
                self._assign = {}
            new_assign = self._plan(policy, aoi_list, infer_list)
            if policy != self._policy or new_assign != self._assign:
                self._revision += 1
                self._changed_at = datetime.now().isoformat(timespec="seconds")
            self._policy = policy
            self._assign = new_assign
            return dict(new_assign)

    # ---------- 查询 ----------

    @property
    def revision(self) -> int:
        return self._revision

    @property
    def changed_at(self) -> str | None:
        return self._changed_at

    def current(self) -> dict[str, str]:
        with self._lock:
            return dict(self._assign)


manager = LoadPolicyManager()


async def get_state(db) -> dict:
    """读取设备表 → 按当前策略分配 → 返回「负载管理」展示所需结构。"""
    from app.services import devices as device_service

    aoi = (await device_service.list_devices(db, "aoi"))["items"]
    infer = (await device_service.list_devices(db, "infer"))["items"]

    policy = system_config.get_load_policy()
    capacity = system_config.policy_capacity(policy)
    online_aoi = [d for d in aoi if d["online"]]
    online_infer = [d for d in infer if d["online"]]

    assign = manager.assign(
        policy, [d["device_id"] for d in online_aoi], [d["device_id"] for d in online_infer]
    )

    def aoi_item(d: dict) -> dict:
        return {
            "device_id": d["device_id"],
            "name": d["name"],
            "online": d["online"],
            "endpoint": f"{d['host']}:{d['port']}" if d["host"] else "",
        }

    by_id = {d["device_id"]: d for d in online_aoi}
    nodes = []
    for node in online_infer:
        members = sorted([a for a, n in assign.items() if n == node["device_id"]])
        nodes.append(
            {
                "device_id": node["device_id"],
                "name": node["name"],
                "endpoint": f"{node['host']}:{node['port']}" if node["host"] else "",
                "version": node["version"],
                "capacity": capacity,
                "load": len(members),
                "assigned": [aoi_item(by_id[m]) for m in members if m in by_id],
            }
        )
    nodes.sort(key=lambda n: n["device_id"])

    unassigned = [aoi_item(by_id[a]) for a in sorted(set(by_id) - set(assign))]

    return {
        "policy": policy,
        "policy_label": system_config.policy_label(policy),
        "capacity": capacity,
        "run_mode": system_config.get_run_mode(),
        "revision": manager.revision,
        "updated_at": manager.changed_at,
        "nodes": nodes,
        "unassigned": unassigned,
        "aoi_online": len(online_aoi),
        "infer_online": len(online_infer),
    }


async def resolve_node(db, aoi_device_id: str) -> dict:
    """查询某台 AOI 当前被分配到哪台推理机（供 AOI 直连模式使用）。"""
    state = await get_state(db)
    for node in state["nodes"]:
        for aoi in node["assigned"]:
            if aoi["device_id"] == aoi_device_id:
                return {
                    "aoi_device_id": aoi_device_id,
                    "assigned": True,
                    "infer_device_id": node["device_id"],
                    "endpoint": node["endpoint"],
                    "policy": state["policy"],
                    "run_mode": state["run_mode"],
                }
    return {
        "aoi_device_id": aoi_device_id,
        "assigned": False,
        "infer_device_id": "",
        "endpoint": "",
        "policy": state["policy"],
        "run_mode": state["run_mode"],
    }
