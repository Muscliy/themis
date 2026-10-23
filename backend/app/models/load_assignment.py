"""AOI → 推理机 的负载分配记录（手动绑定 + 动态分配落库）。

一张表同时承载两种来源：
- `source=manual`：用户在「负载管理」里手动指定，优先级最高，均衡器永不改动；
- `source=dynamic`：由负载策略动态计算，落库作为 sticky 记忆 —— 保证重启、
  心跳恢复、多 worker 之间，AOI 都不会被重新分配到别处。

动态行只在「确实发生了迁移」时才更新，AOI 下线也不删除，留作下次恢复时的锚点。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class LoadAssignment(Base):
    """负载分配记录。"""

    __tablename__ = "load_assignments"

    aoi_device_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    infer_device_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    source: Mapped[str] = mapped_column(String(16), default="dynamic")  # manual | dynamic
    note: Mapped[str] = mapped_column(String(256), default="")
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
