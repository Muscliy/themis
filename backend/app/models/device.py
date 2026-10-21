"""接入设备（AOI 客户端 / Infer 推理端）的注册与心跳模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Device(Base):
    """已接入的设备实例（kind: aoi | infer）。

    在线判定不落库，由 `last_heartbeat_at` 与当前时间计算：
    连续 90 秒（3 × 30s）无心跳即视为离线。
    """

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # aoi | infer
    name: Mapped[str] = mapped_column(String(128), default="")
    host: Mapped[str] = mapped_column(String(128), default="")
    port: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[str] = mapped_column(String(32), default="")
    registered_at: Mapped[datetime] = mapped_column(default=datetime.now)
    last_heartbeat_at: Mapped[datetime] = mapped_column(default=datetime.now)
