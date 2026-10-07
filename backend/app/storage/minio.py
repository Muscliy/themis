"""MinIO 对象存储（生产实现，需安装 minio 依赖）。"""

from __future__ import annotations

from app.storage.base import Storage


class MinioStorage(Storage):
    """S3 兼容对象存储，生产环境使用。Phase 2 预留，按需引入 minio 依赖。"""

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str) -> None:
        try:
            from minio import Minio  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "MinIO 生产存储需要安装 minio 依赖：uv add minio"
            ) from exc

        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket = bucket
        self._client = None

    async def put(self, key: str, data: bytes, content_type: str = "") -> str:
        raise NotImplementedError("MinIO 生产实现将在部署阶段补齐")

    async def get(self, key: str) -> bytes | None:
        raise NotImplementedError("MinIO 生产实现将在部署阶段补齐")

    async def delete(self, key: str) -> None:
        raise NotImplementedError("MinIO 生产实现将在部署阶段补齐")
