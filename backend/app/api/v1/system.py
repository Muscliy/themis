"""系统设置 API：运行期系统参数（JSON 文件持久化）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core import system_config
from app.schemas.common import ApiResponse, ok
from app.services import load_balance

router = APIRouter()


class SystemConfigPatch(BaseModel):
    """系统参数更新（字段均可选，只更新传入项）。"""

    run_mode: str | None = Field(None, description="运行模式：dynamic_load / direct")
    load_policy: str | None = Field(None, description="负载策略：1 台推理机服务 N 台 AOI，形如 1:4")


class SystemConfigPatchBody(BaseModel):
    """按模块分组提交，保持与 JSON 文件结构一致。"""

    system: SystemConfigPatch


@router.get("/config", response_model=ApiResponse, summary="读取系统配置")
async def get_system_config() -> ApiResponse:
    system_config.load_config()  # 触发首次读取（文件不存在时不影响，仅返回默认值）
    return ok(data=system_config.snapshot())


@router.put("/config", response_model=ApiResponse, summary="更新系统配置")
async def update_system_config(payload: SystemConfigPatchBody) -> ApiResponse:
    patch = payload.system.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail="没有可更新的字段")
    if "run_mode" in patch and patch["run_mode"] not in system_config.RUN_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"未知运行模式：{patch['run_mode']}（可选 {', '.join(system_config.RUN_MODES)}）",
        )
    if "load_policy" in patch and patch["load_policy"] not in system_config.LOAD_POLICIES:
        raise HTTPException(
            status_code=400,
            detail=f"未知负载策略：{patch['load_policy']}（可选 1:1 ~ 1:{system_config.LOAD_POLICY_MAX}）",
        )

    system_config.save_config({"system": patch})
    # 策略管理器同步更新：清空旧分配，下次查询按新策略重排
    load_balance.manager.on_config_changed(patch.get("load_policy"))
    return ok(data=system_config.snapshot(), message="系统参数已保存")
