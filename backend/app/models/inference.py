"""推理任务与结果的 ORM 模型（Phase 3 推理服务分离使用）。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class InferenceResult(Base):
    """单 ROI 推理结果（AI 复判结论）。"""

    __tablename__ = "inference_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    record_id: Mapped[int] = mapped_column(
        ForeignKey("inspection_records.id"), index=True
    )
    model_version: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(64), default="")
    category_name: Mapped[str] = mapped_column(String(64), default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    bbox: Mapped[list] = mapped_column(JSON, default=list)
    is_defect: Mapped[bool] = mapped_column(Boolean, default=True)
    inferred_at: Mapped[str] = mapped_column(String(32), default="")


class InferenceTask(Base):
    """推理任务（提交给推理服务，异步）。"""

    __tablename__ = "inference_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    record_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|done
    model_version: Mapped[str] = mapped_column(String(64), default="")
    total: Mapped[int] = mapped_column(default=0)
    overkill_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)
