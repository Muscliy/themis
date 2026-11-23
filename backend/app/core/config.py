"""应用配置：环境变量 / .env / 统一配置文件三级来源。

优先级：环境变量（``THEMIS_*``）> ``backend/.env`` > ``config/themis.config.json`` > 代码默认值。
统一配置文件由前端 vite 与后端共用，说明见 ``app/core/project_config.py``。
"""

from functools import lru_cache
from typing import Any

from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from app.core.project_config import settings_overrides


class ProjectConfigSource(PydanticBaseSettingsSource):
    """把 ``config/themis.config.json`` 转成 pydantic-settings 的取值来源。"""

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        self._data = settings_overrides()

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        value = self._data.get(field_name)
        return value, field_name, False

    def __call__(self) -> dict[str, Any]:
        return {k: v for k, v in self._data.items() if v is not None}


class Settings(BaseSettings):
    """Themis 后端配置。环境变量统一以 THEMIS_ 为前缀。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="THEMIS_",
        extra="ignore",
    )

    # 应用
    app_name: str = "Themis"
    app_version: str = "0.1.0"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000

    # API
    api_prefix: str = "/api/v1"

    # 数据库：默认值仅在没有配置文件时生效
    # （统一配置默认 PostgreSQL；把 database.driver 改成 sqlite 才退回本地文件）
    database_url: str = "sqlite+aiosqlite:///./themis.db"
    db_pool_size: int = 10
    db_pool_pre_ping: bool = True

    # 存储：ROI 图片等对象存储，开发本地目录，生产 MinIO
    storage_backend: str = "local"  # local | minio
    storage_local_dir: str = "./data/roi"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "themis"
    minio_secret_key: str = "themis123"
    minio_bucket: str = "themis"

    # 跨域（前端开发服务器地址）
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """声明来源优先级：构造参数 > 环境变量 > .env > 统一配置 > secrets。"""
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            ProjectConfigSource(settings_cls),
            file_secret_settings,
        )


@lru_cache
def get_settings() -> Settings:
    """返回单例配置对象。"""
    return Settings()
