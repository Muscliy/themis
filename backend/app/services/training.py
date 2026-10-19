"""训练服务：训练任务编排 + 模型版本管理 + 发布 / 回滚 / 下发测试。

状态机：训练任务 pending → running → done；模型版本 candidate → active / archived。
- 训练任务基于「数据集 + 训练参数」创建，完成后产出候选模型版本；
- 发布 = 设为正式线上 + 下发全部推理机；
- 回滚 = 把历史版本重新设为正式线上 + 下发全部推理机；
- 下发测试 = 只推送到指定推理机，不参与发布 / 线上状态。
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session_factory
from app.models import ModelVersion, TrainingJob
from app.services import datasets as dataset_service
from app.training.client import get_training_client
from app.training.service import DEFAULT_PARAMS

_POLL_TIMES = 120
_POLL_INTERVAL = 0.5

# 模拟的推理机列表（下发目标）
INFERENCE_NODES = ["inference-1", "inference-2", "inference-3", "inference-4"]

_background_tasks: set[asyncio.Task] = set()

# 训练任务 id → mock 训练机 task id（用于查询实时训练进度）
_job_task_map: dict[int, int] = {}

# 版本号分配锁（同一场景并发训练时避免撞号）
_version_lock = asyncio.Lock()


def get_job_progress(job_id: int) -> dict:
    """查询训练任务的实时进度（mock 训练机逐 epoch 推进）。"""
    task_id = _job_task_map.get(job_id)
    if task_id is None:
        return {"status": "not_found", "epoch": 0, "total": 0, "epochs": []}
    from app.training.service import service as mock_service

    return mock_service.get_progress(task_id)


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def _job_to_dict(job: TrainingJob) -> dict:
    return {
        "id": job.id,
        "dataset_id": job.dataset_id,
        "dataset_name": job.dataset_name,
        "scenario": job.scenario,
        "dataset_size": job.dataset_size,
        "training_mode": job.training_mode,
        "params": job.params or {},
        "status": job.status,
        "metrics": job.metrics or {},
        "model_version_id": job.model_version_id,
        "created_at": job.created_at.isoformat(timespec="seconds"),
        "finished_at": job.finished_at.isoformat(timespec="seconds") if job.finished_at else None,
    }


def _version_to_dict(v: ModelVersion, include_history: bool = False) -> dict:
    data = {
        "id": v.id,
        "scenario": v.scenario,
        "version": v.version,
        "name": v.name,
        "metrics": v.metrics or {},
        "status": v.status,
        "is_active": v.is_active,
        "training_mode": v.training_mode,
        "params": v.params or {},
        "source_job_id": v.source_job_id,
        "deployed_to": v.deployed_to,
        "deployed_at": v.deployed_at.isoformat(timespec="seconds") if v.deployed_at else None,
        "test_deployed_to": v.test_deployed_to,
        "test_deployed_at": (
            v.test_deployed_at.isoformat(timespec="seconds") if v.test_deployed_at else None
        ),
        "created_at": v.created_at.isoformat(timespec="seconds"),
        "has_history": bool(v.history),
    }
    if include_history:
        data["history"] = v.history or {}
    return data


async def _next_version_no(db: AsyncSession, scenario: str) -> int:
    """版本号按场景（炉前 / 炉后）分别累加：取该场景最大 vN + 1。"""
    versions = (
        await db.scalars(
            select(ModelVersion.version).where(ModelVersion.scenario == scenario)
        )
    ).all()
    nums = [int(v[1:]) for v in versions if v.startswith("v") and v[1:].isdigit()]
    return max(nums, default=0) + 1


async def create_job(
    db: AsyncSession, dataset_id: int, params: dict | None = None
) -> dict:
    """基于数据集 + 训练参数创建训练任务。"""
    ds = await dataset_service.resolve_dataset(db, dataset_id)
    merged_params = {**DEFAULT_PARAMS, **(params or {})}
    # 数据集已按炉前 / 炉后拆分，场景直接使用
    training_mode = "incremental" if ds["kind"] == "yesterday" else "basic"

    # 预分配版本号（按场景累加，并把正在训练的占位计入），供前端训练中立即展示
    async with _version_lock:
        base = await _next_version_no(db, ds["scenario"])
        running = (
            await db.scalar(
                select(func.count())
                .select_from(TrainingJob)
                .where(
                    TrainingJob.scenario == ds["scenario"],
                    TrainingJob.status == "running",
                )
            )
            or 0
        )
        version_label = f"v{base + running}"
    merged_params["_version"] = version_label

    client = get_training_client()
    task = await client.submit(ds["scenario"], ds["sample_count"], merged_params)

    job = TrainingJob(
        dataset_id=dataset_id,
        dataset_name=ds["name"],
        scenario=ds["scenario"],
        dataset_size=ds["sample_count"],
        training_mode=training_mode,
        params=merged_params,
        status="running",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    _job_task_map[job.id] = task["id"]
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
        history = result.get("history", {})

        # 版本号使用创建任务时预分配的值（按场景递增），加锁避免并发训练撞号
        async with _version_lock:
            version_label = (job.params or {}).get("_version") or (
                f"v{await _next_version_no(db, job.scenario)}"
            )
            version = ModelVersion(
                scenario=job.scenario,
                version=version_label,
                name=result.get("model_name", ""),
                metrics=metrics,
                history=history,
                status="candidate",
                training_mode=job.training_mode,
                params=job.params or {},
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

    version_ids = [j.model_version_id for j in jobs if j.model_version_id]
    version_map: dict[int, str] = {}
    if version_ids:
        versions = (
            await db.scalars(select(ModelVersion).where(ModelVersion.id.in_(version_ids)))
        ).all()
        version_map = {v.id: v.version for v in versions}

    items = []
    for job in jobs:
        data = _job_to_dict(job)
        data["model_version"] = version_map.get(job.model_version_id or -1, "")
        items.append(data)
    return {"items": items, "total": len(items)}


async def list_versions(db: AsyncSession, scenario: str | None = None) -> dict:
    stmt = select(ModelVersion)
    if scenario:
        stmt = stmt.where(ModelVersion.scenario == scenario)
    stmt = stmt.order_by(ModelVersion.id.desc())
    versions = (await db.scalars(stmt)).all()
    return {"items": [_version_to_dict(v) for v in versions], "total": len(versions)}


async def get_versions_history(db: AsyncSession, version_ids: list[int]) -> dict:
    """多版本训练过程数据（用于 TensorBoard 多曲线对比）。"""
    if not version_ids:
        return {"items": []}
    versions = (
        await db.scalars(select(ModelVersion).where(ModelVersion.id.in_(version_ids)))
    ).all()
    order = {vid: i for i, vid in enumerate(version_ids)}
    versions = sorted(versions, key=lambda v: order.get(v.id, 0))
    return {
        "items": [_version_to_dict(v, include_history=True) for v in versions],
        "total": len(versions),
    }


async def publish_version(db: AsyncSession, version_id: int) -> dict:
    """发布：设为正式线上 + 下发全部推理机（全局互斥，同时只有一个正式线上）。"""
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")

    all_versions = (await db.scalars(select(ModelVersion))).all()
    now = datetime.now()
    for v in all_versions:
        if v.id == version.id:
            v.is_active = True
            v.status = "active"
            v.deployed_to = ",".join(INFERENCE_NODES)
            v.deployed_at = now
        elif v.is_active:
            # 全局唯一：原正式线上版本归档
            v.is_active = False
            v.status = "archived"

    await db.commit()
    await db.refresh(version)
    return _version_to_dict(version)


async def rollback_version(db: AsyncSession, version_id: int) -> dict:
    """回滚：把指定历史版本重新设为正式线上 + 下发全部推理机。"""
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")
    if version.is_active:
        raise ValueError("该版本已是正式线上")
    return await publish_version(db, version_id)


async def deploy_test(db: AsyncSession, version_id: int, node: str) -> dict:
    """下发测试：推送到指定推理机（不参与发布 / 线上状态）。"""
    if node not in INFERENCE_NODES:
        raise ValueError("未知推理机节点")
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")

    version.test_deployed_to = node
    version.test_deployed_at = datetime.now()
    await db.commit()
    await db.refresh(version)
    return _version_to_dict(version)


async def delete_version(db: AsyncSession, version_id: int) -> dict:
    """删除模型版本。若删除的是正式线上版本，线上将不再有该场景的激活模型。"""
    version = await db.get(ModelVersion, version_id)
    if version is None:
        raise ValueError("模型版本不存在")

    payload = {
        "id": version.id,
        "version": version.version,
        "scenario": version.scenario,
        "was_active": bool(version.is_active),
    }
    await db.delete(version)
    await db.commit()
    return payload


async def training_stats(db: AsyncSession) -> dict:
    """训练概览统计。"""
    jobs = (await db.scalars(select(TrainingJob))).all()
    versions = (await db.scalars(select(ModelVersion))).all()
    return {
        "jobs": len(jobs),
        "running": sum(1 for j in jobs if j.status == "running"),
        "versions": len(versions),
        "active_versions": sum(1 for v in versions if v.is_active),
        "deployed": sum(1 for v in versions if v.deployed_to),
        "test_deployed": sum(1 for v in versions if v.test_deployed_to),
    }
