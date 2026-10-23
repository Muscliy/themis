"""API v1 路由聚合。"""

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    dashboard,
    devices,
    datasets,
    health,
    inference,
    models,
    records,
    review,
    system,
    training,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(records.router, prefix="/records", tags=["records"])
api_router.include_router(devices.router, prefix="/devices", tags=["devices"])
api_router.include_router(inference.router, prefix="/inference", tags=["inference"])
api_router.include_router(review.router, prefix="/reviews", tags=["review"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(training.router, prefix="/training", tags=["training"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
