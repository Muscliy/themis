"""通用 JSON 适配器。

演示设备适配器模式：解析一种标准 JSON 格式的 AOI 导出数据，
转换为统一的 Canonical Schema。新增厂商时仿照此实现一个新的 adapter。
"""

from __future__ import annotations

from app.adapters.base import CanonicalROI, CanonicalRecord, DeviceAdapter, register_adapter
from app.domain.defect_registry import defect_name, defects_of


class GenericJsonAdapter(DeviceAdapter):
    """解析通用 JSON 格式。"""

    name = "generic_json"

    def parse(self, payload: dict) -> list[CanonicalRecord]:
        records: list[CanonicalRecord] = []
        for raw in payload.get("records", []):
            scenario = raw.get("scenario", "")
            defect_type = raw.get("defect_type", "")
            rois = [
                CanonicalROI(
                    x=r.get("x", 0),
                    y=r.get("y", 0),
                    w=r.get("w", 0),
                    h=r.get("h", 0),
                    defect_type=defect_type,
                )
                for r in raw.get("rois", [])
            ]
            records.append(
                CanonicalRecord(
                    board_serial=raw.get("board_serial", ""),
                    scenario=scenario,
                    defect_type=defect_type,
                    defect_name=defect_name(scenario, defect_type),
                    panel_id=raw.get("panel_id", ""),
                    station_id=raw.get("station_id", ""),
                    line=raw.get("line", ""),
                    part_ref=raw.get("part_ref", ""),
                    detected_at=raw.get("detected_at", ""),
                    rois=rois,
                )
            )
        return records


register_adapter(GenericJsonAdapter.name, GenericJsonAdapter)
