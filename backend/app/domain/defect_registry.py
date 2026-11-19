"""场景与缺陷类型注册表。

场景（Scenario）是一等公民，贯穿缺陷字典、模型路由与分析维度。

缺陷类型与场景**不是互斥关系**：
- 炉前（贴片后/回流前）关注元件贴装类问题（缺件、偏移、侧立、立碑、错件、极反、多件）。
- 炉后（回流后）除了焊接类问题，同样能看到上述元件类问题，并额外包含溢胶。
因此炉前的类型是炉后的子集。
"""

from __future__ import annotations

from typing import Any


class Scenario(str):
    """场景枚举（字符串常量，便于序列化）。"""

    PRE_REFLOW = "pre_reflow"
    POST_REFLOW = "post_reflow"


# 炉前缺陷类型（贴片 / 元件类，7 类）
PRE_REFLOW_DEFECTS: list[dict[str, Any]] = [
    {"code": "Missing", "name": "缺件"},
    {"code": "Shift", "name": "偏移"},
    {"code": "Billboard", "name": "侧立"},
    {"code": "Tombstone", "name": "立碑"},
    {"code": "WrongPart", "name": "错件"},
    {"code": "Polarity", "name": "极反"},
    {"code": "ExesComp", "name": "多件"},
]

# 炉后缺陷类型（焊接 / 外观 11 类 + 元件类 8 类 = 19 类）
POST_REFLOW_DEFECTS: list[dict[str, Any]] = [
    # 焊接 / 外观
    {"code": "DryJoint", "name": "虚焊"},
    {"code": "NoSolder", "name": "缺锡"},
    {"code": "LiftLead", "name": "翘脚"},
    {"code": "Bridge", "name": "桥连"},
    {"code": "Short", "name": "短路"},
    {"code": "Broken", "name": "破损"},
    {"code": "Scratch", "name": "刮痕"},
    {"code": "PeelOff", "name": "凹陷"},
    {"code": "SolderBall", "name": "锡珠"},
    {"code": "Particle", "name": "异物"},
    {"code": "Copper", "name": "漏铜"},
    {"code": "FalseSolder", "name": "假焊"},
    {"code": "SolderSpike", "name": "拉尖"},
    # 与炉前共有的元件类
    {"code": "Missing", "name": "缺件"},
    {"code": "Shift", "name": "偏移"},
    {"code": "Billboard", "name": "侧立"},
    {"code": "Tombstone", "name": "立碑"},
    {"code": "WrongPart", "name": "错件"},
    {"code": "Polarity", "name": "极反"},
    {"code": "ExesComp", "name": "多件"},
    {"code": "ExcessGlue", "name": "溢胶"},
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

# 业务方全量缺陷名（22 类）—— 供历史数据查名（含暂未挂到场景的 Flipover / NoSolder / ExesSolder）
FULL_DEFECT_NAMES: dict[str, str] = {
    "Missing": "缺件",
    "Shift": "偏移",
    "Billboard": "侧立",
    "Tombstone": "立碑",
    "Flipover": "反贴",
    "WrongPart": "错件",
    "Polarity": "极反",
    "NoSolder": "缺锡",
    "ExesSolder": "多锡",
    "DryJoint": "虚焊",
    "LiftLead": "翘脚",
    "Bridge": "桥连",
    "Short": "短路",
    "Broken": "破损",
    "Scratch": "刮痕",
    "PeelOff": "凹陷",
    "ExesComp": "多件",
    "SolderBall": "锡珠",
    "Particle": "异物",
    "Copper": "漏铜",
    "ExcessGlue": "溢胶",
    "FalseSolder": "假焊",
    "SolderSpike": "拉尖",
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
ALL_DEFECT_NAMES: dict[str, str] = FULL_DEFECT_NAMES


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


# 中文名 → code（外部数据导入用：xlsx / AOI 上报的缺陷名）
DEFECT_CODE_BY_NAME: dict[str, str] = {
    **{name: code for code, name in FULL_DEFECT_NAMES.items()},
    # 常见别名
    "桥接": "Bridge",
    "连锡": "Bridge",
    "多锡": "ExesSolder",
    "偏位": "Shift",
    "极性反": "Polarity",
}


def code_by_name(name: str) -> str:
    """中文缺陷名 → code；字典里没有的原样返回（宁可保留原始名称，也不丢数据）。"""
    n = (name or "").strip()
    if not n:
        return ""
    if n in DEFECT_CODE_BY_NAME:
        return DEFECT_CODE_BY_NAME[n]
    # 兼容「错件、错件」这类多值串，取第一个能识别的
    for part in n.replace("，", "、").split("、"):
        part = part.strip()
        if part in DEFECT_CODE_BY_NAME:
            return DEFECT_CODE_BY_NAME[part]
    return n
