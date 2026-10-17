"""训练任务与模型版本的 ORM 模型（Phase 5 训练服务分离使用）。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TrainingJob(Base):
    """训练任务（提交给训练服务，异步）。"""

    __tablename__ = "training_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    dataset_size: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|done|failed
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    model_version_id: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)


class ModelVersion(Base):
    """模型版本（可保留多版本，支持发布 / 回滚 / 下发）。"""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    version: Mapped[str] = mapped_column(String(32))  # v1 / v2 …
    name: Mapped[str] = mapped_column(String(128), default="")
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    # 训练过程数据（TensorBoard 式）：epochs 指标曲线 + 混淆矩阵
    history: Mapped[dict] = mapped_column(JSON, default=dict)
    # candidate（候选）/ active（生产/激活）/ archived（历史归档）
    status: Mapped[str] = mapped_column(String(16), default="candidate")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    source_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("training_jobs.id"), nullable=True
    )
    deployed_to: Mapped[str] = mapped_column(String(128), default="")
    deployed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
