"""应用配置：通过 pydantic-settings 从环境变量 / .env 读取。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # 数据库：开发默认 SQLite，生产用 PostgreSQL（Docker）
    # 例：postgresql+asyncpg://themis:themis@localhost:5432/themis
    database_url: str = "sqlite+aiosqlite:///./themis.db"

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


@lru_cache
def get_settings() -> Settings:
    """返回单例配置对象。"""
    return Settings()
