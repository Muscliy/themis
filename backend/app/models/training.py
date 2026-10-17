"""训练数据集 / 训练任务 / 模型版本的 ORM 模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Dataset(Base):
    """训练数据集。

    kind:
    - yesterday：昨日 AOI 产出（虚拟数据集，动态统计，不落库）
    - snapshot：训练集快照
    - upload：手动上传
    """

    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16), default="snapshot")
    scenario: Mapped[str] = mapped_column(String(32), default="")
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class TrainingJob(Base):
    """训练任务。"""

    __tablename__ = "training_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dataset_id: Mapped[int | None] = mapped_column(nullable=True)
    dataset_name: Mapped[str] = mapped_column(String(128), default="")
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    dataset_size: Mapped[int] = mapped_column(Integer, default=0)
    # basic（基础训练）/ incremental（增量训练）
    training_mode: Mapped[str] = mapped_column(String(16), default="basic")
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    model_version_id: Mapped[int | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    finished_at: Mapped[datetime | None] = mapped_column(nullable=True)


class ModelVersion(Base):
    """模型版本。"""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    version: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(128), default="")
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    # 训练过程数据（TensorBoard 式）：epochs 指标曲线 + 混淆矩阵
    history: Mapped[dict] = mapped_column(JSON, default=dict)
    # candidate（候选）/ active（正式线上）/ archived（历史）
    status: Mapped[str] = mapped_column(String(16), default="candidate")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    training_mode: Mapped[str] = mapped_column(String(16), default="basic")
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    source_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("training_jobs.id"), nullable=True
    )
    # 发布 / 回滚到全部推理机
    deployed_to: Mapped[str] = mapped_column(String(128), default="")
    deployed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    # 下发测试（单台，不参与后续发布）
    test_deployed_to: Mapped[str] = mapped_column(String(128), default="")
    test_deployed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
