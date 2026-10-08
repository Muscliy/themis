"""训练服务：训练任务编排 + 模型版本管理 + 下发推理机。

状态机：训练任务 pending → running → done；模型版本 candidate → active / archived。
- 创建任务后异步调用训练机，训练完成产出候选模型版本；
- 激活某版本 = 切换当前使用版本（回退即激活历史版本）；
- 下发 = 把版本推送到推理机（mock）。
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session_factory
from app.models import InspectionRecord, ModelVersion, TrainingJob
from app.training.client import get_training_client

_POLL_TIMES = 120
_POLL_INTERVAL = 0.5

# 模拟的推理机列表（下发目标）
INFERENCE_NODES = ["inference-1", "inference-2", "inference-3", "inference-4"]

_background_tasks: set[asyncio.Task] = set()


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def _job_to_dict(job: TrainingJob) -> dict:
    return {
        "id": job.id,
        "scenario": job.scenario,
        "dataset_size": job.dataset_size,
        "status": job.status,
        "metrics": job.metrics or {},
        "model_version_id": job.model_version_id,
        "created_at": job.created_at.isoformat(timespec="seconds"),
        "finished_at": job.finished_at.isoformat(timespec="seconds") if job.finished_at else None,
    }


def _version_to_dict(v: ModelVersion) -> dict:
    return {
        "id": v.id,
        "scenario": v.scenario,
        "version": v.version,
        "name": v.name,
        "metrics": v.metrics or {},
        "status": v.status,
        "is_active": v.is_active,
        "source_job_id": v.source_job_id,
        "deployed_to": v.deployed_to,
        "deployed_at": v.deployed_at.isoformat(timespec="seconds") if v.deployed_at else None,
        "created_at": v.created_at.isoformat(timespec="seconds"),
    }


async def _dataset_size(db: AsyncSession, scenario: str) -> int:
    """由已复判记录数推导数据集规模（mock）。"""
    count = (
        await db.scalar(
            select(func.count())
            .select_from(InspectionRecord)
            .where(
                InspectionRecord.scenario == scenario,
                InspectionRecord.review_status == "reviewed",
            )
        )
        or 0
    )
    return max(20, count * 5)


async def create_job(db: AsyncSession, scenario: str, dataset_size: int | None = None) -> dict:
    """创建训练任务：提交训练机并异步回收产出模型版本。"""
    size = dataset_size if dataset_size else await _dataset_size(db, scenario)
    client = get_training_client()
    task = await client.submit(scenario, size)

    job = TrainingJob(scenario=scenario, dataset_size=size, status="running")
    db.add(job)
    await db.commit()
    await db.refresh(job)

    _spawn(_collect_results(job.id, task["id"]))
    return _job_to_dict(job)


async def _collect_results(job_id: int, task_id: int) -> None:
    """后台任务：轮询训练机，完成后产出模型版本。"""
    client = get_training_client()
    status = "running"
    for _ in range(_POLL_TIMES):
        status = await client.poll(task_id)
        if status in ("done", "not_found", "failed"):
            break
        await asyncio.sleep(_POLL_INTERVAL)

    factory = get_session_factory()
    async with factory() as db:
        job = await db.get(TrainingJob, job_id)
        if job is None:
            return
        if status != "done":
            job.status = "failed"
            job.finished_at = datetime.now()
            await db.commit()
            return

        result = await client.fetch_result(task_id)
        metrics = result.get("metrics", {})

        version_no = (
            await db.scalar(
                select(func.count())
                .select_from(ModelVersion)
                .where(ModelVersion.scenario == job.scenario)
            )
            or 0
        )
        version = ModelVersion(
            scenario=job.scenario,
            version=f"v{version_no + 1}",
            name=result.get("model_name", ""),
            metrics=metrics,
            status="candidate",
            source_job_id=job.id,
        )
        db.add(version)
        await db.flush()

        job.status = "done"
        job.metrics = metrics
        job.model_version_id = version.id
        job.finished_at = datetime.now()
        await db.commit()


async def list_jobs(db: AsyncSession, scenario: str | None = None) -> dict:
    stmt = select(TrainingJob)
    if scenario:
        stmt = stmt.where(TrainingJob.scenario == scenario)
    stmt = stmt.order_by(TrainingJob.id.desc()).limit(50)
    jobs = (await db.scalars(stmt)).all()
    return {"items": [_job_to_dict(j) for j in jobs], "total": len(jobs)}


async def list_versions(db: AsyncSession, scenario: str | None = None) -> dict:
    stmt = select(ModelVersion)
    if scenario:
        stmt = stmt.where(ModelVersion.scenario == scenario)
    stmt = stmt.order_by(ModelVersion.id.desc())
    versions = (await db.scalars(stmt)).all()
    return {"items": [_version_to_dict(v) for v in versions], "total": len(versions)}


async def activate_version(db: AsyncSession, version_id: int) -> dict:
    """激活某版本（回退即激活历史版本）：同场景其他版本归档。"""
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")

    same_scenario = (
        await db.scalars(select(ModelVersion).where(ModelVersion.scenario == version.scenario))
    ).all()
    for v in same_scenario:
        if v.id == version.id:
            v.is_active = True
            v.status = "active"
        else:
            v.is_active = False
            v.status = "archived"

    await db.commit()
    await db.refresh(version)
    return _version_to_dict(version)


async def deploy_version(db: AsyncSession, version_id: int) -> dict:
    """下发模型到推理机（mock：推送到全部模拟推理机节点）。"""
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")

    version.deployed_to = ",".join(INFERENCE_NODES)
    version.deployed_at = datetime.now()
    await db.commit()
    await db.refresh(version)
    return _version_to_dict(version)


async def training_stats(db: AsyncSession) -> dict:
    """训练概览统计。"""
    jobs = (await db.scalars(select(TrainingJob))).all()
    versions = (await db.scalars(select(ModelVersion))).all()
    active = [v for v in versions if v.is_active]
    return {
        "jobs": len(jobs),
        "running": sum(1 for j in jobs if j.status == "running"),
        "versions": len(versions),
        "active_versions": len(active),
        "deployed": sum(1 for v in versions if v.deployed_to),
    }
