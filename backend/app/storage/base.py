"""存储抽象：ROI 图片 / 模型 / 数据集的对象存储。

开发默认本地文件，生产替换为 MinIO（S3 兼容）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Storage(ABC):
    """对象存储接口。"""

    @abstractmethod
    async def put(self, key: str, data: bytes, content_type: str = "") -> str:
        """写入对象，返回 key。"""
        raise NotImplementedError

    @abstractmethod
    async def get(self, key: str) -> bytes | None:
        """读取对象，不存在返回 None。"""
        raise NotImplementedError

    @abstractmethod
    async def delete(self, key: str) -> None:
        """删除对象。"""
        raise NotImplementedError


_storage: Storage | None = None


def get_storage() -> Storage:
    """按配置返回存储实现（local / minio）。"""
    global _storage
    if _storage is None:
        from app.core.config import get_settings
        from app.storage.local import LocalStorage

        settings = get_settings()
        if settings.storage_backend == "minio":
            from app.storage.minio import MinioStorage

            _storage = MinioStorage(
                endpoint=settings.minio_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                bucket=settings.minio_bucket,
            )
        else:
            _storage = LocalStorage(settings.storage_local_dir)
    return _storage
