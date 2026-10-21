"""场景与缺陷类型注册表。

场景（Scenario）是一等公民，贯穿缺陷字典、模型路由与分析维度。

**缺陷类型与场景不是互斥关系**：炉前（贴片后/回流前）与炉后（回流后）
都可能出现位置、极性、焊接等各类缺陷，因此两个场景共用同一套 22 类字典。
场景只影响统计维度与模型路由，不限制可选缺陷类型。

缺陷 code 与业务方提供的英文定义严格对齐（共 22 类，按业务方表格顺序）。
"""

from __future__ import annotations

from typing import Any


class Scenario(str):
    """场景枚举（字符串常量，便于序列化）。"""

    PRE_REFLOW = "pre_reflow"
    POST_REFLOW = "post_reflow"


# 全部缺陷类型（业务方定义，22 类）
ALL_DEFECTS: list[dict[str, Any]] = [
    {"code": "Missing", "name": "缺件"},
    {"code": "Shift", "name": "偏移"},
    {"code": "Billboard", "name": "侧立"},
    {"code": "Tombstone", "name": "立碑"},
    {"code": "Flipover", "name": "反贴"},
    {"code": "WrongPart", "name": "错件"},
    {"code": "Polarity", "name": "极反"},
    {"code": "NoSolder", "name": "缺锡"},
    {"code": "ExesSolder", "name": "多锡"},
    {"code": "DryJoint", "name": "虚焊"},
    {"code": "LiftLead", "name": "翘脚"},
    {"code": "Bridge", "name": "桥连"},
    {"code": "Broken", "name": "破损"},
    {"code": "Scratch", "name": "刮痕"},
    {"code": "PeelOff", "name": "凹陷"},
    {"code": "ExesComp", "name": "多件"},
    {"code": "SolderBall", "name": "锡珠"},
    {"code": "Particle", "name": "异物"},
    {"code": "Copper", "name": "漏铜"},
    {"code": "ExcessGlue", "name": "溢胶"},
    {"code": "FalseSolder", "name": "假焊"},
    {"code": "SolderSpike", "name": "拉尖"},
]

# 兼容旧引用
PRE_REFLOW_DEFECTS = ALL_DEFECTS
POST_REFLOW_DEFECTS = ALL_DEFECTS

# 场景注册表（两场景共用全量缺陷字典）
SCENARIOS: dict[str, dict[str, Any]] = {
    Scenario.PRE_REFLOW: {
        "name": "炉前",
        "defects": ALL_DEFECTS,
    },
    Scenario.POST_REFLOW: {
        "name": "炉后",
        "defects": ALL_DEFECTS,
    },
}

# 旧版 code → 新版 code（用于历史数据迁移）
LEGACY_CODE_MAP: dict[str, str] = {
    "missing_component": "Missing",
    "offset": "Shift",
    "wrong_component": "WrongPart",
    "reversed_polarity": "Polarity",
    "tombstone": "Tombstone",
    "paste_bridge": "Bridge",
    "insufficient_paste": "NoSolder",
    "bridge": "Bridge",
    "insufficient_solder": "NoSolder",
    "cold_joint": "DryJoint",
    "solder_ball": "SolderBall",
    "lifted_lead": "LiftLead",
    "cold_solder": "FalseSolder",
    "void": "PeelOff",
}

# 全部缺陷（code → 中文名）
ALL_DEFECT_NAMES: dict[str, str] = {d["code"]: d["name"] for d in ALL_DEFECTS}


def scenario_name(scenario: str) -> str:
    """返回场景中文名，未知场景原样返回。"""
    return SCENARIOS.get(scenario, {}).get("name", scenario)


def defects_of(scenario: str) -> list[dict[str, Any]]:
    """返回某场景的缺陷类型列表（两场景均为全量 22 类）。"""
    return SCENARIOS.get(scenario, {}).get("defects", [])


def defect_name(scenario: str, code: str) -> str:
    """按场景 + code 返回缺陷中文名；场景未命中时回退到全量字典，再回退 code。"""
    for d in defects_of(scenario):
        if d["code"] == code:
            return d["name"]
    return ALL_DEFECT_NAMES.get(code, code)


def normalize_code(code: str) -> str:
    """把历史 code 归一化为新 code（未知 code 原样返回）。"""
    return LEGACY_CODE_MAP.get(code, code)
