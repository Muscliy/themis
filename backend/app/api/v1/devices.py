"""设备接入 API：AOI 客户端 / Infer 推理端 的注册、心跳与列表。"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.common import ApiResponse, ok
from app.services import devices as device_service
from app.services import load_balance

router = APIRouter()

# 路径参数只接受这两种设备类型（非法值直接 422，不会打到服务层）
DeviceKind = Literal["aoi", "infer"]


class DeviceRegisterIn(BaseModel):
    """注册请求体（AOI / Infer 通用）。

    `token` 是注册时服务端签发的验证码：新设备留空，重新注册（start/restart）要带上，
    否则服务端会判定为「同名设备被另一台机器抢占」并拒绝。
    """

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    name: str = Field("", description="设备名称")
    host: str = Field("", description="主机地址")
    port: int = Field(0, description="服务端口")
    version: str = Field("", description="客户端版本")
    line: str = Field("", max_length=64, description="线体（如 L1）")
    description: str = Field("", max_length=255, description="设备描述（品牌 / 型号等）")
    token: str = Field("", max_length=64, description="设备验证码（首次注册留空）")


class HeartbeatIn(BaseModel):
    """心跳请求体。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    name: str = ""
    host: str = ""
    port: int = 0
    version: str = ""
    line: str = Field("", max_length=64, description="线体（如 L1）")
    description: str = Field("", max_length=255, description="设备描述")
    token: str = Field("", max_length=64, description="设备验证码（可选）")


class UnregisterIn(BaseModel):
    """注销请求体。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    token: str = Field("", max_length=64, description="设备验证码")


class StopIn(BaseModel):
    """主动下线请求体（设备自己 stop 时调用）。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    token: str = Field("", max_length=64, description="设备验证码")


class ManualDeviceIn(BaseModel):
    """手动注册请求体（现场没部署客户端时占位用）。"""

    device_id: str = Field(..., min_length=1, max_length=64, description="设备唯一标识")
    name: str = Field("", max_length=128, description="设备名称")
    host: str = Field("", max_length=128, description="主机地址（局域网 IP）")
    port: int = Field(0, ge=0, le=65535, description="服务端口")
    version: str = Field("", max_length=32)
    line: str = Field("", max_length=64, description="线体")
    description: str = Field("", max_length=255, description="设备描述")


class PresenceIn(BaseModel):
    """人工切换在线/离线。"""

    online: bool = Field(..., description="true=在线；false=强制离线（不参与负载分配）")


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
    except device_service.TokenError as exc:
        # 409：验证码缺失/不匹配，与「设备不存在（410）」和「参数不合法（400）」区分
        raise HTTPException(status_code=409, detail=str(exc)) from exc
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
    except device_service.TokenError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="Infer 设备已注销")


# ---------- 手动注册 / 在线状态 ----------


@router.post("/{kind}/manual", response_model=ApiResponse, summary="手动注册设备")
async def manual_register(
    kind: DeviceKind, payload: ManualDeviceIn, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """手动登记一台设备（现场没有客户端进程）。

    与自动注册共用同一张设备表，只是不依赖心跳：默认常在线，除非人工置离线。
    """
    try:
        data = await device_service.register_manual(db, kind, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="设备已手动注册")


@router.post("/{kind}/stop", response_model=ApiResponse, summary="设备主动下线")
async def client_stop(
    kind: DeviceKind, payload: StopIn, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """设备自己 stop 时调用：立即置离线，不必等 90s 心跳超时。

    必须带注册时拿到的验证码，否则别的机器拿同名 device_id 也能把设备停掉。
    """
    try:
        data = await device_service.stop_client(db, kind, payload.model_dump())
    except device_service.TokenError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="设备已下线")


@router.patch("/{kind}/{device_id}/presence", response_model=ApiResponse, summary="切换设备在线/离线")
async def update_presence(
    kind: DeviceKind,
    device_id: str,
    payload: PresenceIn,
    db: AsyncSession = Depends(get_db),
) -> ApiResponse:
    """人工把设备置为离线（维护）或切回在线，影响负载分配。"""
    try:
        data = await device_service.set_presence(
            db, kind, {"device_id": device_id, "online": payload.online}
        )
    except LookupError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="已更新在线状态")


@router.delete(
    "/{kind}/{device_id}", response_model=ApiResponse, summary="删除设备（管理侧）"
)
async def admin_delete(
    kind: DeviceKind, device_id: str, db: AsyncSession = Depends(get_db)
) -> ApiResponse:
    """控制台删除设备：不校验设备验证码。

    设备自己注销走 `POST /{kind}/unregister`（必须带验证码）；
    这条是人工在设备管理页清理记录用的，设备验证码丢失时也只能靠它。
    """
    try:
        data = await device_service.delete_device(db, kind, device_id)
    except LookupError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok(data=data, message="设备已删除")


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
