"""系统运行配置（JSON 文件持久化）。

与 `core/config.py` 的区别：
- `core/config.py` 是**进程启动期**配置（数据库、端口、CORS），来自环境变量，改了要重启；
- 本模块是**运行期**可改的系统参数，由「系统设置」页读写，落盘为 JSON 文件，保存即生效。

文件默认位于 `backend/data/system_config.json`（已被 .gitignore 排除），
可用环境变量 `THEMIS_SYSTEM_CONFIG` 指定其他路径（Docker 挂载常用）。
"""

from __future__ import annotations

import json
import logging
import os
import threading
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# 运行模式：动态负载 / 直连
RUN_MODE_DYNAMIC = "dynamic_load"
RUN_MODE_DIRECT = "direct"

RUN_MODES: dict[str, dict[str, str]] = {
    RUN_MODE_DYNAMIC: {
        "label": "动态负载",
        "desc": "AOI 的推理请求先发给主服务，由主服务按「负载策略」转发到对应的推理机。",
        "detail": "主服务统一排队、调度与结果回传，AOI 只需知道主服务地址。",
    },
    RUN_MODE_DIRECT: {
        "label": "直连",
        "desc": "AOI 的推理请求直接发往「负载策略」分配给它的推理机，不经过主服务转发。",
        "detail": "链路最短、时延最低；分配结果由主服务的策略管理器下发。",
    },
}

# 负载策略：1 台推理机服务 N 台 AOI 设备
LOAD_POLICY_MAX = 10
LOAD_POLICIES: list[str] = [f"1:{n}" for n in range(1, LOAD_POLICY_MAX + 1)]
DEFAULT_LOAD_POLICY = "1:4"

DEFAULT_CONFIG: dict[str, Any] = {
    "version": 2,
    "system": {
        "run_mode": RUN_MODE_DYNAMIC,
        # 1 台推理机服务 N 台 AOI 设备，形如 "1:4"
        "load_policy": DEFAULT_LOAD_POLICY,
    },
}

_lock = threading.Lock()


def config_path() -> Path:
    """返回系统配置文件路径。"""
    env = os.getenv("THEMIS_SYSTEM_CONFIG", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    # backend/app/core/system_config.py → backend/
    backend_dir = Path(__file__).resolve().parents[2]
    return backend_dir / "data" / "system_config.json"


def _merge(defaults: Any, loaded: Any) -> Any:
    """递归合并：以 defaults 为骨架，用 loaded 覆盖，忽略未知字段。"""
    if not isinstance(defaults, dict) or not isinstance(loaded, dict):
        return loaded
    out = deepcopy(defaults)
    for key, value in loaded.items():
        if key in out:
            out[key] = _merge(out[key], value)
    return out


def policy_label(policy: str) -> str:
    """把 "1:4" 转成展示文案 "1拖4"。"""
    if ":" in policy:
        return "1拖" + policy.split(":")[-1]
    return policy


def policy_capacity(policy: str) -> int:
    """单台推理机可承载的 AOI 数量。"""
    try:
        n = int(str(policy).split(":")[-1])
    except (TypeError, ValueError):
        return 1
    return max(1, min(n, LOAD_POLICY_MAX))


def _normalize(cfg: dict[str, Any]) -> dict[str, Any]:
    """修正非法值，保证返回的配置总是可用的。"""
    system = cfg.setdefault("system", {})
    if system.get("run_mode") not in RUN_MODES:
        system["run_mode"] = RUN_MODE_DYNAMIC
    if system.get("load_policy") not in LOAD_POLICIES:
        system["load_policy"] = DEFAULT_LOAD_POLICY
    return cfg


def load_config() -> dict[str, Any]:
    """读取配置：文件不存在或损坏时返回默认值（不覆盖原文件）。"""
    path = config_path()
    if not path.exists():
        return deepcopy(DEFAULT_CONFIG)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("系统配置读取失败，使用默认值：%s", exc)
        return deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        logger.warning("系统配置格式错误（非对象），使用默认值")
        return deepcopy(DEFAULT_CONFIG)
    cfg = _normalize(_merge(DEFAULT_CONFIG, raw))
    # updated_at 不在 DEFAULT_CONFIG 骨架里，单独保留
    if isinstance(raw.get("updated_at"), str):
        cfg["updated_at"] = raw["updated_at"]
    return cfg


def save_config(patch: dict[str, Any]) -> dict[str, Any]:
    """合并保存（只覆盖传入的字段），原子写入，返回新配置。"""
    with _lock:
        cfg = load_config()
        for key, value in patch.items():
            if key in ("version", "updated_at"):
                continue
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
        cfg = _normalize(cfg)
        cfg["version"] = DEFAULT_CONFIG["version"]
        cfg["updated_at"] = datetime.now().isoformat(timespec="seconds")

        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)  # 原子替换，避免读到半截文件
        return cfg


def get_run_mode() -> str:
    """当前运行模式（供推理调度等模块读取）。"""
    return load_config()["system"]["run_mode"]


def get_load_policy() -> str:
    """当前负载策略（1 台推理机服务 N 台 AOI），供策略管理器读取。"""
    return load_config()["system"]["load_policy"]


def snapshot() -> dict[str, Any]:
    """配置 + 元信息，供 API 返回。"""
    path = config_path()
    cfg = load_config()
    try:
        updated_at = datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
    except OSError:
        updated_at = None
    return {
        "config": cfg,
        "path": str(path),
        "exists": path.exists(),
        "updated_at": cfg.get("updated_at") or updated_at,
        "modes": [{"value": k, **v} for k, v in RUN_MODES.items()],
        "policies": [
            {
                "value": p,
                "label": policy_label(p),
                "desc": f"1 台推理机服务 {policy_capacity(p)} 台 AOI 设备",
            }
            for p in LOAD_POLICIES
        ],
        "defaults": deepcopy(DEFAULT_CONFIG),
    }
