"""Themis 后端应用装配入口。

运行：uv run uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.data.mock_seed import seed
from app.data.mock_store import store
from app.inference.mock_engine import get_engine

settings = get_settings()
setup_logging(debug=settings.debug)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时生成 mock 数据并预推理，保证首屏即有完整数据。"""
    seed(store)
    now = datetime.now().isoformat(timespec="seconds")
    for record in store.all_records():
        engine = get_engine(record["scenario"])
        for roi in store.rois_of(record["id"]):
            result = engine.predict(record["scenario"], roi)
            store.add_result(
                record["id"],
                {
                    "record_id": record["id"],
                    "model_version": engine.name,
                    "category": result.category,
                    "category_name": result.category_name,
                    "confidence": result.confidence,
                    "bbox": result.bbox,
                    "is_defect": result.is_defect,
                    "inferred_at": now,
                },
            )
        record["status"] = "inferred"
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
