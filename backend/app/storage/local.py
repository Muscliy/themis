"""本地文件存储（开发回退实现）。"""

from __future__ import annotations

import os
from pathlib import Path

from app.storage.base import Storage


class LocalStorage(Storage):
    """将对象存储到本地目录。"""

    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        # 防止路径穿越
        safe = key.replace("..", "_").lstrip("/")
        return self.base_dir / safe

    async def put(self, key: str, data: bytes, content_type: str = "") -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    async def get(self, key: str) -> bytes | None:
        path = self._path(key)
        if not path.exists():
            return None
        return path.read_bytes()

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            os.remove(path)
