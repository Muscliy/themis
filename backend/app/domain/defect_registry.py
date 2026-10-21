"""场景与缺陷类型注册表。

场景（Scenario）是一等公民，贯穿缺陷字典、模型路由与分析维度。
炉前（pre_reflow）关注锡膏/贴片类缺陷，炉后（post_reflow）关注焊接/外观类缺陷。

注：两个场景的缺陷类型**存在交集**（如 Shift 偏移、WrongPart 错件、Polarity 极反
在炉后同样会出现），因此不是互斥关系；场景仅作为统计维度与模型路由。
"""

from __future__ import annotations

from typing import Any


class Scenario(str):
    """场景枚举（字符串常量，便于序列化）。"""

    PRE_REFLOW = "pre_reflow"
    POST_REFLOW = "post_reflow"


# 炉前缺陷类型（锡膏 / 贴片）
PRE_REFLOW_DEFECTS: list[dict[str, Any]] = [
    {"code": "Missing", "name": "缺件"},
    {"code": "Shift", "name": "偏移"},
    {"code": "Billboard", "name": "侧立"},
    {"code": "Tombstone", "name": "立碑"},
    {"code": "Flipover", "name": "反贴"},
    {"code": "WrongPart", "name": "错件"},
    {"code": "Polarity", "name": "极反"},
    {"code": "NoSolder", "name": "缺锡"},
    {"code": "ExesSolder", "name": "多锡"},
    {"code": "ExesComp", "name": "多件"},
    {"code": "ExcessGlue", "name": "溢胶"},
]

# 炉后缺陷类型（焊接 / 外观；含与炉前共有的元件类问题）
POST_REFLOW_DEFECTS: list[dict[str, Any]] = [
    {"code": "DryJoint", "name": "虚焊"},
    {"code": "LiftLead", "name": "翘脚"},
    {"code": "Bridge", "name": "桥连"},
    {"code": "Broken", "name": "破损"},
    {"code": "Scratch", "name": "刮痕"},
    {"code": "PeelOff", "name": "凹陷"},
    {"code": "SolderBall", "name": "锡珠"},
    {"code": "Particle", "name": "异物"},
    {"code": "Copper", "name": "漏铜"},
    {"code": "FalseSolder", "name": "假焊"},
    {"code": "SolderSpike", "name": "拉尖"},
    # 元件类问题在炉后同样可见
    {"code": "Shift", "name": "偏移"},
    {"code": "WrongPart", "name": "错件"},
    {"code": "Polarity", "name": "极反"},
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

# 全部缺陷（code → 中文名），用于跨场景查名
ALL_DEFECT_NAMES: dict[str, str] = {
    d["code"]: d["name"] for d in PRE_REFLOW_DEFECTS + POST_REFLOW_DEFECTS
}


def scenario_name(scenario: str) -> str:
    """返回场景中文名，未知场景原样返回。"""
    return SCENARIOS.get(scenario, {}).get("name", scenario)


def defects_of(scenario: str) -> list[dict[str, Any]]:
    """返回某场景的缺陷类型列表，未知场景返回空列表。"""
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
