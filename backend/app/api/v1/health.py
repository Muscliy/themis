"""健康检查。"""

from fastapi import APIRouter

from app.core import system_config
from app.core.config import get_settings

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    """健康状态 + 版本 + 当前运行模式（便于外部监控核对生效配置）。"""
    return {
        "status": "ok",
        "version": get_settings().app_version,
        "run_mode": system_config.get_run_mode(),
    }
