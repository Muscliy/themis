"""设备接入 API：AOI 客户端 / Infer 推理端 的注册、心跳与列表。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.common import ApiResponse, ok
from app.services import devices as device_service
from app.services import load_balance

router = APIRouter()


class DeviceRegisterIn(BaseModel):
    """注册请求体（AOI / Infer 通用）。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    name: str = Field("", description="设备名称")
    host: str = Field("", description="主机地址")
    port: int = Field(0, description="服务端口")
    version: str = Field("", description="客户端版本")


class HeartbeatIn(BaseModel):
    """心跳请求体。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    name: str = ""
    host: str = ""
    port: int = 0
    version: str = ""


# ---------- AOI 客户端 ----------


@router.post("/aoi/register", response_model=ApiResponse, summary="AOI 设备注册")
async def aoi_register(payload: DeviceRegisterIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    try:
        data = await device_service.register(db, "aoi", payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="AOI 设备注册成功")


@router.post("/aoi/heartbeat", response_model=ApiResponse, summary="AOI 心跳上报")
async def aoi_heartbeat(payload: HeartbeatIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    try:
        data = await device_service.heartbeat(db, "aoi", payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="心跳已接收")


# ---------- Infer 推理端 ----------


@router.post("/infer/register", response_model=ApiResponse, summary="Infer 端注册")
async def infer_register(payload: DeviceRegisterIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    try:
        data = await device_service.register(db, "infer", payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="Infer 端注册成功")


@router.post("/infer/heartbeat", response_model=ApiResponse, summary="Infer 心跳上报")
async def infer_heartbeat(payload: HeartbeatIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    try:
        data = await device_service.heartbeat(db, "infer", payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="心跳已接收")


# ---------- 列表 ----------


@router.get("", response_model=ApiResponse, summary="设备列表")
async def list_devices(
    kind: str | None = Query(None, description="aoi / infer，缺省为全部"),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    data = await device_service.list_devices(db, kind)
    return ok(data=data)


# ---------- 负载管理（策略管理器） ----------


@router.get("/load-balance", response_model=ApiResponse, summary="推理机负载分配状态")
async def load_balance_state(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """按「负载策略」把在线 AOI 分配到在线推理机，返回当前分配结果。"""
    return ok(data=await load_balance.get_state(db))


@router.get("/aoi/{device_id}/infer-node", response_model=ApiResponse, summary="查询 AOI 的推理机")
async def aoi_infer_node(
    device_id: str, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """给 AOI 客户端用：直连模式下知道自己该把推理请求发到哪台推理机。"""
    return ok(data=await load_balance.resolve_node(db, device_id))
