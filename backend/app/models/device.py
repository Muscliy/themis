"""接入设备（AOI 客户端 / Infer 推理端）的注册与心跳模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Device(Base):
    """已接入的设备实例（kind: aoi | infer）。

    在线判定不落库，由 `last_heartbeat_at` 与当前时间计算：
    连续 90 秒（3 × 30s）无心跳即视为离线。

    两种「不靠心跳」的例外：
    - `manual`：手动注册的设备（现场没有部署客户端），**不依赖心跳，默认常在线**；
    - `offline_forced`：人工置为离线（维护中），优先级高于心跳与 manual。
    """

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # aoi | infer
    name: Mapped[str] = mapped_column(String(128), default="")
    host: Mapped[str] = mapped_column(String(128), default="")
    port: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[str] = mapped_column(String(32), default="")
    # 设备自述信息：由客户端配置文件上报（line=线体，description=描述）。
    # 空串 = 没配（老客户端 / 手动登记），前端按「-」展示。
    line: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(String(255), default="")
    registered_at: Mapped[datetime] = mapped_column(default=datetime.now)
    last_heartbeat_at: Mapped[datetime] = mapped_column(default=datetime.now)
    # 手动注册（无需心跳，默认在线）；老库补列后为 NULL，代码侧按 False 处理
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    # 人工强制离线（维护中）：为 True 时不参与负载分配，也不受心跳影响
    offline_forced: Mapped[bool] = mapped_column(Boolean, default=False)
    # 设备验证码：注册时由服务端签发，设备侧落盘。
    # 主动下线（stop）与注销（rm）都要带上它，避免别的机器拿同名 device_id 乱停设备。
    # 空串 = 老数据 / 手动登记，此时不做校验（向后兼容）。
    token: Mapped[str] = mapped_column(String(64), default="")
