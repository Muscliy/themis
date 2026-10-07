"""Mock 推理引擎与场景路由。

Mock 阶段用规则化 + 随机的方式模拟 AI 复判：
- 大部分 ROI 判为真缺陷（保留或微调缺陷类别）；
- 少部分判为「过杀 / 非缺陷」（模拟 AI 压低 AOI 误报）。

场景路由：炉前 / 炉后 → 不同模型实例（后续可替换为真实模型）。
"""

from __future__ import annotations

import random

from app.domain.defect_registry import Scenario, defect_name, defects_of
from app.inference.base import InferenceEngine, InferenceResult

# 过杀概率：AI 判定为「非缺陷 / 误报」的比例
OVERKILL_RATE = 0.15
# 与 AOI 原始判定保持一致的占比
AGREE_RATE = 0.8


class MockEngine(InferenceEngine):
    """规则化 mock 推理引擎。"""

    def __init__(self, scenario: str) -> None:
        self.name = f"mock-{scenario}"
        self.scenario = scenario

    def predict(self, scenario: str, roi: dict) -> InferenceResult:
        defects = defects_of(scenario)
        original = roi.get("defect_type")
        valid_codes = [d["code"] for d in defects]

        is_defect = random.random() > OVERKILL_RATE

        if is_defect:
            if original in valid_codes and random.random() < AGREE_RATE:
                category = original
            else:
                category = random.choice(defects)["code"]
            confidence = round(random.uniform(0.65, 0.99), 3)
            name = defect_name(scenario, category)
        else:
            category = "overkill"
            confidence = round(random.uniform(0.30, 0.60), 3)
            name = "非缺陷（过杀）"

        x, y = roi.get("x", 0), roi.get("y", 0)
        w, h = roi.get("w", 64), roi.get("h", 64)

        return InferenceResult(
            category=category,
            category_name=name,
            confidence=confidence,
            bbox=[x, y, w, h],
            is_defect=is_defect,
        )


# 场景 → 引擎路由（后续替换为真实模型时仅需替换此映射）
_ENGINES: dict[str, InferenceEngine] = {
    Scenario.PRE_REFLOW: MockEngine(Scenario.PRE_REFLOW),
    Scenario.POST_REFLOW: MockEngine(Scenario.POST_REFLOW),
}


def get_engine(scenario: str) -> InferenceEngine:
    """按场景返回推理引擎，未知场景回退炉前。"""
    return _ENGINES.get(scenario, _ENGINES[Scenario.PRE_REFLOW])
