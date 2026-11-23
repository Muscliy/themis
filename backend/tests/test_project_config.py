"""统一配置加载：DSN 生成、路径解析、来源优先级。"""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import Settings
from app.core.project_config import (
    database_url,
    load_project_config,
    mask_dsn,
    settings_overrides,
)


def _write(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_postgres_dsn_from_sections():
    cfg = {
        "database": {
            "driver": "postgresql",
            "host": "db.local",
            "port": 6543,
            "name": "themis_prod",
            "user": "aoi",
            "password": "p@ss word/1",
        }
    }
    url = database_url(cfg)
    assert url.startswith("postgresql+asyncpg://aoi:")
    assert url.endswith("@db.local:6543/themis_prod")
    # 特殊字符必须转义，否则 DSN 解析会错位
    assert "p%40ss%20word%2F1" in url


def test_sqlite_driver_resolves_against_project_root():
    cfg = {"database": {"driver": "sqlite", "sqlite_path": "backend/legacy.db"}}
    url = database_url(cfg)
    assert url.startswith("sqlite+aiosqlite:////")
    assert url.endswith("/backend/legacy.db")


def test_explicit_url_is_normalized():
    cfg = {"database": {"url": "postgres://u:p@h:5432/d"}}
    assert database_url(cfg) == "postgresql+asyncpg://u:p@h:5432/d"

    cfg = {"database": {"url": "sqlite:///./x.db"}}
    assert database_url(cfg).startswith("sqlite+aiosqlite:///")


def test_settings_overrides_map_nested_config():
    cfg = {
        "app": {"name": "Themis-Test", "debug": True},
        "api": {"host": "127.0.0.1", "port": 9000, "prefix": "/api/v2"},
        "database": {"driver": "postgresql", "pool_size": 3, "pool_pre_ping": False},
        "storage": {
            "backend": "minio",
            "local_dir": "backend/data/roi",
            "minio": {"endpoint": "minio:9000", "bucket": "b1"},
        },
    }
    out = settings_overrides(cfg)
    assert out["app_name"] == "Themis-Test" and out["debug"] is True
    assert out["host"] == "127.0.0.1" and out["port"] == 9000
    assert out["api_prefix"] == "/api/v2"
    assert out["db_pool_size"] == 3 and out["db_pool_pre_ping"] is False
    assert out["storage_backend"] == "minio"
    assert out["minio_endpoint"] == "minio:9000" and out["minio_bucket"] == "b1"
    assert Path(out["storage_local_dir"]).is_absolute()


def test_missing_config_returns_empty(tmp_path):
    missing = tmp_path / "nope.json"
    assert load_project_config(missing) == {}


def test_config_file_is_used_by_settings(tmp_path, monkeypatch):
    cfg_path = _write(
        tmp_path / "themis.json",
        {
            "database": {
                "driver": "postgresql",
                "host": "127.0.0.1",
                "port": 5433,
                "name": "cfg_db",
                "user": "cfg_user",
                "password": "cfg_pw",
            },
            "api": {"port": 8123},
        },
    )
    monkeypatch.setenv("THEMIS_CONFIG", str(cfg_path))
    monkeypatch.delenv("THEMIS_DATABASE_URL", raising=False)
    monkeypatch.delenv("THEMIS_PORT", raising=False)

    settings = Settings()
    assert settings.database_url == (
        "postgresql+asyncpg://cfg_user:cfg_pw@127.0.0.1:5433/cfg_db"
    )
    assert settings.port == 8123


def test_env_overrides_config_file(tmp_path, monkeypatch):
    cfg_path = _write(
        tmp_path / "themis.json",
        {"database": {"driver": "postgresql", "name": "from_file", "port": 5432}},
    )
    monkeypatch.setenv("THEMIS_CONFIG", str(cfg_path))
    monkeypatch.setenv(
        "THEMIS_DATABASE_URL", "postgresql+asyncpg://env:env@127.0.0.1:6000/env_db"
    )
    settings = Settings()
    assert settings.database_url.endswith("/env_db")


def test_mask_dsn_hides_password():
    masked = mask_dsn("postgresql+asyncpg://themis:secret@127.0.0.1:5432/themis")
    assert "secret" not in masked
    assert masked == "postgresql+asyncpg://themis:***@127.0.0.1:5432/themis"
    assert mask_dsn("sqlite+aiosqlite:///./themis.db") == "sqlite+aiosqlite:///./themis.db"
