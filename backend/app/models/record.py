"""检测记录与 ROI 的 ORM 模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class InspectionRecord(Base):
    """AOI 检测记录（含场景、缺陷、线体等元数据 + 复判状态）。"""

    __tablename__ = "inspection_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    board_serial: Mapped[str] = mapped_column(String(64), index=True)
    panel_id: Mapped[str] = mapped_column(String(32), default="")
    scenario: Mapped[str] = mapped_column(String(32), index=True)
    station_id: Mapped[str] = mapped_column(String(64), default="")
    line: Mapped[str] = mapped_column(String(32), index=True, default="")
    defect_type: Mapped[str] = mapped_column(String(64), index=True)
    defect_name: Mapped[str] = mapped_column(String(64), default="")
    part_ref: Mapped[str] = mapped_column(String(32), index=True, default="")
    detected_at: Mapped[str] = mapped_column(String(32), index=True, default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    # ---- 设备 / AOI 上报的扩展元数据 ----
    part_no: Mapped[str] = mapped_column(String(64), default="")  # 料号
    offset_x: Mapped[float] = mapped_column(Float, default=0.0)  # X 偏移(mm)
    offset_y: Mapped[float] = mapped_column(Float, default=0.0)  # Y 偏移(mm)
    distance: Mapped[float] = mapped_column(Float, default=0.0)  # 距离(mm)
    angle: Mapped[float] = mapped_column(Float, default=0.0)  # 角度(°)
    barcode: Mapped[str] = mapped_column(String(128), default="")  # 条形码
    ng_name: Mapped[str] = mapped_column(String(64), default="")  # NG 名称（AOI 原始上报）
    extra: Mapped[dict] = mapped_column(JSON, default=dict)  # 其他扩展信息

    # ---- 复判状态机：pending → submitted → auto_reviewed / pending_review → reviewed ----
    review_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    # AI 复判结果
    ai_category: Mapped[str] = mapped_column(String(64), default="")
    ai_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    ai_is_defect: Mapped[bool] = mapped_column(Boolean, default=True)
    # 人工标注（review_label: confirmed / overkill / corrected）
    review_label: Mapped[str] = mapped_column(String(16), default="")
    review_category: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[str] = mapped_column(String(32), default="")


class ROI(Base):
    """ROI 区域（缺陷裁剪图 + 坐标）。"""

    __tablename__ = "rois"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    record_id: Mapped[int] = mapped_column(
        ForeignKey("inspection_records.id"), index=True
    )
    x: Mapped[int] = mapped_column(Integer, default=0)
    y: Mapped[int] = mapped_column(Integer, default=0)
    w: Mapped[int] = mapped_column(Integer, default=0)
    h: Mapped[int] = mapped_column(Integer, default=0)
    defect_type: Mapped[str] = mapped_column(String(64), default="")
    image_key: Mapped[str] = mapped_column(String(256), default="")
