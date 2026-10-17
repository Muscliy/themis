"""训练数据集 API。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.domain.defect_registry import SCENARIOS
from app.schemas.common import ApiResponse, ok
from app.services import datasets as dataset_service

router = APIRouter()


class DatasetUpload(BaseModel):
    name: str = Field(..., description="数据集名称")
    scenario: str = Field("pre_reflow", description="pre_reflow / post_reflow / mixed")
    sample_count: int = Field(100, ge=1, description="样本数（mock）")
    description: str = ""


@router.get("", response_model=ApiResponse)
async def list_datasets(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """数据集列表：昨日 AOI 产出（虚拟）+ 训练集快照 + 上传。"""
    return ok(data=await dataset_service.list_datasets(db))


@router.post("", response_model=ApiResponse)
async def upload_dataset(
    payload: DatasetUpload, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """手动上传数据集（mock：记录元数据）。"""
    if payload.scenario not in SCENARIOS and payload.scenario != "mixed":
        raise HTTPException(status_code=400, detail="未知场景")
    dataset = await dataset_service.create_dataset(
        db, payload.name, payload.scenario, payload.sample_count, payload.description
    )
    return ok(data=dataset, message="数据集已上传")
