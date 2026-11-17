"""设备适配器抽象（Canonical Schema + Adapter 接口）。

不同 AOI 厂商（明锐理想、振华兴、德律、矩子、KohYoung、Omron、Saki 等）
导出格式、字段命名、图片组织方式各不相同。通过适配器转换为统一的
Canonical Schema，核心业务只认统一规范，新增厂商仅需新增一个 adapter。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class CanonicalROI:
    """统一 ROI 规范。"""

    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    defect_type: str = ""
    # AOI 上报的缺陷图（jpeg/png…）；为空时落库会生成占位 SVG
    image: bytes | None = None
    image_content_type: str = ""


@dataclass
class CanonicalRecord:
    """统一检测记录规范。"""

    board_serial: str
    scenario: str
    defect_type: str
    defect_name: str = ""
    panel_id: str = ""
    station_id: str = ""
    line: str = ""
    part_ref: str = ""
    detected_at: str = ""
    # ---- 设备上报的扩展元数据 ----
    part_no: str = ""  # 料号
    offset_x: float = 0.0  # X 偏移(mm)
    offset_y: float = 0.0  # Y 偏移(mm)
    distance: float = 0.0  # 距离(mm)
    angle: float = 0.0  # 角度(°)
    barcode: str = ""  # 条形码
    ng_name: str = ""  # NG 名称
    extra: dict = field(default_factory=dict)  # 其他扩展信息
    rois: list[CanonicalROI] = field(default_factory=list)


class DeviceAdapter(ABC):
    """设备适配器基类。"""

    name: str = "base"

    @abstractmethod
    def parse(self, payload: dict) -> list[CanonicalRecord]:
        """将厂商原始数据解析为 CanonicalRecord 列表。"""
        raise NotImplementedError


# 适配器注册表：name -> adapter 类
_ADAPTERS: dict[str, type[DeviceAdapter]] = {}


def register_adapter(name: str, adapter: type[DeviceAdapter]) -> None:
    _ADAPTERS[name] = adapter


def get_adapter(name: str) -> DeviceAdapter:
    """按名称返回适配器实例，未知返回通用适配器。"""
    cls = _ADAPTERS.get(name)
    if cls is None:
        from app.adapters.generic_json import GenericJsonAdapter

        return GenericJsonAdapter()
    return cls()
