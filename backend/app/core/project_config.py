"""项目统一配置（``config/themis.config.json``）。

一个文件同时描述数据库、对象存储、后端 API 与前端开发端口，
后端（pydantic-settings 配置源）与前端（vite.config.ts）读的是同一份。
这样「换数据库」只改一处，不会出现后端连 PG、前端还指旧地址的错位。

优先级（高 → 低）：

1. 环境变量（``THEMIS_*``，如 ``THEMIS_DATABASE_URL``）
2. ``backend/.env``
3. 本配置文件
4. 代码内默认值

配置文件位置：

- 默认 ``<项目根>/config/themis.config.json``
- ``THEMIS_CONFIG=/path/to/x.json`` 可指定其他文件
- ``THEMIS_PROJECT_ROOT`` 可覆盖「项目根」的探测结果

约定：配置文件里的**相对路径一律相对项目根**，与启动目录无关。
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

CONFIG_ENV = "THEMIS_CONFIG"
PROJECT_ROOT_ENV = "THEMIS_PROJECT_ROOT"
CONFIG_RELPATH = Path("config") / "themis.config.json"

_DB_DEFAULTS: dict[str, Any] = {
    "driver": "postgresql",
    "host": "127.0.0.1",
    "port": 5432,
    "name": "themis",
    "user": "themis",
    "password": "themis",
    "sqlite_path": "backend/themis.db",
}


def resolve_project_root() -> Path:
    """定位项目根：优先环境变量，其次向上查找配置文件，最后按代码位置回退。"""
    env_root = os.environ.get(PROJECT_ROOT_ENV)
    if env_root:
        return Path(env_root).expanduser().resolve()

    starts = [Path.cwd().resolve(), Path(__file__).resolve().parent]
    for start in starts:
        for candidate in (start, *start.parents):
            if (candidate / CONFIG_RELPATH).exists():
                return candidate

    # app/core/project_config.py → app/core → app → backend → 项目根
    return Path(__file__).resolve().parents[3]


def resolve_config_path(path: str | Path | None = None) -> Path:
    """返回配置文件路径（不保证存在）。"""
    if path is not None:
        return Path(path).expanduser().resolve()
    env_path = os.environ.get(CONFIG_ENV)
    if env_path:
        return Path(env_path).expanduser().resolve()
    return resolve_project_root() / CONFIG_RELPATH


def load_project_config(path: str | Path | None = None) -> dict[str, Any]:
    """读取统一配置；文件不存在时返回空字典（交由代码默认值兜底）。"""
    target = resolve_config_path(path)
    try:
        mtime = target.stat().st_mtime
    except FileNotFoundError:
        return {}
    return _load_cached(str(target), mtime)


@lru_cache(maxsize=8)
def _load_cached(path: str, _mtime: float) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"配置根节点必须是对象：{path}")
    return data


def clear_config_cache() -> None:
    """清空缓存（测试或运行期热加载用）。"""
    _load_cached.cache_clear()


def as_path(value: str | Path) -> Path:
    """把配置里的相对路径按项目根展开为绝对路径。"""
    path = Path(value).expanduser()
    return path if path.is_absolute() else (resolve_project_root() / path).resolve()


def _normalize_driver_url(url: str) -> str:
    """把常见的同步 DSN 归一化为异步驱动，避免 SQLAlchemy 报 driver 缺失。"""
    url = url.strip()
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    if url.startswith("sqlite:///") and "+aiosqlite" not in url:
        return "sqlite+aiosqlite:///" + url[len("sqlite:///") :]
    return url


def database_url(config: dict[str, Any] | None = None) -> str:
    """按配置生成 SQLAlchemy 异步 DSN。"""
    cfg = config if config is not None else load_project_config()
    section = {**_DB_DEFAULTS, **(cfg.get("database") or {})}

    explicit = str(section.get("url") or "").strip()
    if explicit:
        return _normalize_driver_url(explicit)

    driver = str(section.get("driver") or "postgresql").lower()
    if driver in {"postgres", "postgresql", "pg"}:
        user = quote(str(section["user"]), safe="")
        password = quote(str(section["password"]), safe="")
        auth = f"{user}:{password}" if password else user
        return (
            f"postgresql+asyncpg://{auth}@{section['host']}:{int(section['port'])}"
            f"/{section['name']}"
        )
    if driver in {"sqlite", "sqlite3"}:
        return f"sqlite+aiosqlite:///{as_path(str(section['sqlite_path']))}"
    raise ValueError(f"不支持的数据库类型：{driver}（可选 postgresql / sqlite）")


def mask_dsn(url: str) -> str:
    """隐藏 DSN 中的密码，用于日志输出。"""
    if "://" not in url or "@" not in url:
        return url
    scheme, rest = url.split("://", 1)
    credentials, host = rest.rsplit("@", 1)
    if ":" in credentials:
        credentials = credentials.split(":", 1)[0] + ":***"
    return f"{scheme}://{credentials}@{host}"


def settings_overrides(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """把嵌套配置摊平成 :class:`Settings` 的字段，供 pydantic-settings 读取。"""
    cfg = config if config is not None else load_project_config()
    out: dict[str, Any] = {}

    app = cfg.get("app") or {}
    if app.get("name"):
        out["app_name"] = str(app["name"])
    if "debug" in app:
        out["debug"] = bool(app["debug"])

    api = cfg.get("api") or {}
    if api.get("host"):
        out["host"] = str(api["host"])
    if api.get("port"):
        out["port"] = int(api["port"])
    if api.get("prefix"):
        out["api_prefix"] = str(api["prefix"])
    if api.get("cors_origins"):
        out["cors_origins"] = [str(o) for o in api["cors_origins"]]

    if cfg.get("database"):
        db = {**_DB_DEFAULTS, **cfg["database"]}
        out["database_url"] = database_url(cfg)
        if db.get("pool_size") is not None:
            out["db_pool_size"] = int(db["pool_size"])
        if db.get("pool_pre_ping") is not None:
            out["db_pool_pre_ping"] = bool(db["pool_pre_ping"])

    storage = cfg.get("storage") or {}
    if storage.get("backend"):
        out["storage_backend"] = str(storage["backend"])
    if storage.get("local_dir"):
        out["storage_local_dir"] = str(as_path(str(storage["local_dir"])))
    minio = storage.get("minio") or {}
    for key, field in (
        ("endpoint", "minio_endpoint"),
        ("access_key", "minio_access_key"),
        ("secret_key", "minio_secret_key"),
        ("bucket", "minio_bucket"),
    ):
        if minio.get(key):
            out[field] = str(minio[key])

    return out
