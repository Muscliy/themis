"""场景与缺陷类型注册表。

场景（Scenario）是一等公民，贯穿缺陷字典、模型路由与分析维度。
炉前（pre_reflow）关注锡膏/贴片类缺陷，炉后（post_reflow）关注焊接类缺陷。
"""

from __future__ import annotations

from typing import Any


class Scenario(str):
    """场景枚举（字符串常量，便于序列化）。"""

    PRE_REFLOW = "pre_reflow"
    POST_REFLOW = "post_reflow"


# 炉前缺陷类型（锡膏 / 贴片）
PRE_REFLOW_DEFECTS: list[dict[str, Any]] = [
    {"code": "missing_component", "name": "漏件"},
    {"code": "offset", "name": "偏位"},
    {"code": "wrong_component", "name": "错件"},
    {"code": "reversed_polarity", "name": "极性反"},
    {"code": "tombstone", "name": "立碑"},
    {"code": "paste_bridge", "name": "锡膏桥连"},
    {"code": "insufficient_paste", "name": "锡膏不足"},
]

# 炉后缺陷类型（焊接）
POST_REFLOW_DEFECTS: list[dict[str, Any]] = [
    {"code": "bridge", "name": "桥连"},
    {"code": "insufficient_solder", "name": "少锡"},
    {"code": "cold_joint", "name": "虚焊"},
    {"code": "solder_ball", "name": "锡珠"},
    {"code": "lifted_lead", "name": "浮起"},
    {"code": "cold_solder", "name": "冷焊"},
    {"code": "void", "name": "空洞"},
]

# 场景注册表
SCENARIOS: dict[str, dict[str, Any]] = {
    Scenario.PRE_REFLOW: {
        "name": "炉前",
        "defects": PRE_REFLOW_DEFECTS,
    },
    Scenario.POST_REFLOW: {
        "name": "炉后",
        "defects": POST_REFLOW_DEFECTS,
    },
}


def scenario_name(scenario: str) -> str:
    """返回场景中文名，未知场景原样返回。"""
    return SCENARIOS.get(scenario, {}).get("name", scenario)


def defects_of(scenario: str) -> list[dict[str, Any]]:
    """返回某场景的缺陷类型列表，未知场景返回空列表。"""
    return SCENARIOS.get(scenario, {}).get("defects", [])


def defect_name(scenario: str, code: str) -> str:
    """按场景 + code 返回缺陷中文名，未知时返回 code 本身。"""
    for d in defects_of(scenario):
        if d["code"] == code:
            return d["name"]
    return code
