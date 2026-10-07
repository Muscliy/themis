"""ORM 模型包。"""

from app.models.inference import InferenceResult, InferenceTask
from app.models.record import InspectionRecord, ROI

__all__ = ["InspectionRecord", "ROI", "InferenceResult", "InferenceTask"]
