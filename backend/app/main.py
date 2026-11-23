"""Themis 后端应用装配入口。

运行：uv run uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.db import get_session_factory, init_db
from app.core.logging import setup_logging
from app.core.project_config import mask_dsn
from app.models import InspectionRecord
from app.services import datasets as dataset_service
from app.services import inference as inference_service
from app.services import records as record_service
from app.services import review as review_service

settings = get_settings()
setup_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时建表、seed mock 数据，并异步预热复判，保证首屏即有完整数据。"""
    logger.info("数据库：%s", mask_dsn(settings.database_url))
    await init_db()
    factory = get_session_factory()
    async with factory() as db:
        count = await db.scalar(select(func.count()).select_from(InspectionRecord))
        if not count:
            await record_service.seed_records(db)
            await inference_service.pre_infer_all(db)
            review_service.spawn_pending_review(40)
        else:
            # 老库：缺陷 code 迁移为业务方定义 + 回填扩展元数据
            await record_service.migrate_legacy_records(db)
        await dataset_service.seed_datasets(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AOI 智能复判系统后端 API",
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"name": settings.app_name, "version": settings.app_version}
