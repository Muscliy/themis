"""推理引擎抽象接口。

统一 InferenceEngine 接口，便于后续插拔真实后端：
- ONNX Runtime（默认、跨平台）
- TensorRT（GPU 高吞吐）
- PyTorch（调试 / 研究）
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class InferenceResult:
    """单 ROI 推理结果。"""

    category: str
    category_name: str
    confidence: float
    bbox: list[float] = field(default_factory=list)
    is_defect: bool = True


class InferenceEngine(ABC):
    """推理引擎抽象基类。"""

    name: str = "base"

    @abstractmethod
    def predict(self, scenario: str, roi: dict) -> InferenceResult:
        """对单个 ROI 进行推理。

        Args:
            scenario: 场景（pre_reflow / post_reflow），用于路由缺陷字典与模型。
            roi: ROI 信息（含坐标、缺陷类型提示等）。

        Returns:
            InferenceResult 推理结果。
        """
        raise NotImplementedError
