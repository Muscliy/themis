"""设备接入 API：AOI 客户端 / Infer 推理端 的注册、心跳与列表。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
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


class UnregisterIn(BaseModel):
    """注销请求体。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")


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


@router.post("/aoi/unregister", response_model=ApiResponse, summary="AOI 设备注销")
async def aoi_unregister(payload: UnregisterIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    """注销设备：删除设备记录并级联清理负载分配（含手动绑定）。"""
    try:
        data = await device_service.unregister(db, "aoi", payload.model_dump())
    except LookupError as exc:
        # 用 410 而不是 404：404 会和「接口不存在」混淆，导致旧客户端误判为已删除
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="AOI 设备已注销")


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


@router.post("/infer/unregister", response_model=ApiResponse, summary="Infer 端注销")
async def infer_unregister(payload: UnregisterIn, db: AsyncSession = Depends(get_db)) -> ApiResponse:
    try:
        data = await device_service.unregister(db, "infer", payload.model_dump())
    except LookupError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="Infer 设备已注销")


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


class BindingIn(BaseModel):
    """手动绑定请求体：把某台 AOI 固定到某台推理机。"""

    infer_device_id: str = Field(..., min_length=1, max_length=64, description="目标推理机 device_id")
    note: str = Field("", max_length=256, description="备注（可选）")


@router.get("/load-balance/bindings", response_model=ApiResponse, summary="手动绑定列表")
async def list_bindings(db: AsyncSession = Depends(get_db)) -> ApiResponse:
    return ok(data=await load_balance.list_bindings(db))


@router.put(
    "/load-balance/bindings/{aoi_device_id}",
    response_model=ApiResponse,
    summary="手动指定 AOI 的推理机",
)
async def set_binding(
    aoi_device_id: str,
    payload: BindingIn,
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    try:
        data = await load_balance.set_binding(db, aoi_device_id, payload.infer_device_id, payload.note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="手动指定已生效")


@router.delete(
    "/load-balance/bindings/{aoi_device_id}",
    response_model=ApiResponse,
    summary="解除手动指定",
)
async def remove_binding(
    aoi_device_id: str, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    removed = await load_balance.remove_binding(db, aoi_device_id)
    if not removed:
        raise HTTPException(status_code=404, detail="该 AOI 没有手动指定")
    return ok(data={"aoi_device_id": aoi_device_id}, message="已解除手动指定")


@router.get("/aoi/{device_id}/infer-node", response_model=ApiResponse, summary="查询 AOI 的推理机")
async def aoi_infer_node(
    device_id: str, request: Request, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """给 AOI 客户端用：直连模式下知道自己该把推理请求发到哪台推理机。

    与注册/心跳无关，只决定「推理 API 打到哪个地址」。带上请求 Host，
    是为了在推理机与主服务同机（上报 127.0.0.1）时把 endpoint 换成
    AOI 自己也连得上的地址。
    """
    caller_host = request.url.hostname or ""
    return ok(data=await load_balance.resolve_node(db, device_id, caller_host=caller_host))
