"""Mock 训练服务（异步）。

模拟独立的 GPU 训练机：提交训练任务后立即返回 task_id，后台异步「训练」
（模拟 GPU 延迟），完成后产出评估指标。

Phase 5 之后可替换为独立部署的训练服务（HTTP），接口语义保持一致。
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime

# 模拟训练延迟范围（秒）
_TRAIN_DELAY = (2.0, 4.5)

_tasks: dict[int, dict] = {}
_seq = 0


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _mock_metrics(dataset_size: int) -> dict:
    """根据数据集规模模拟评估指标（样本越多越好）。"""
    base = min(0.95, 0.70 + dataset_size * 0.0015)
    return {
        "map": round(min(0.99, base + random.uniform(-0.03, 0.05)), 3),
        "precision": round(min(0.99, base + random.uniform(0.0, 0.05)), 3),
        "recall": round(max(0.5, base - random.uniform(0.0, 0.05)), 3),
        "overkill_rate": round(
            max(0.015, 0.15 - dataset_size * 0.0005 + random.uniform(-0.02, 0.02)), 3
        ),
    }


class MockTrainingService:
    """进程内 mock 训练机（异步任务处理）。"""

    async def submit(self, scenario: str, dataset_size: int) -> dict:
        global _seq
        _seq += 1
        task: dict = {
            "id": _seq,
            "scenario": scenario,
            "dataset_size": dataset_size,
            "status": "pending",
            "result": {},
            "submitted_at": _now(),
            "finished_at": None,
        }
        _tasks[_seq] = task
        asyncio.create_task(self._process(_seq, scenario, dataset_size))
        return task

    async def _process(self, task_id: int, scenario: str, dataset_size: int) -> None:
        task = _tasks[task_id]
        task["status"] = "running"
        await asyncio.sleep(random.uniform(*_TRAIN_DELAY))
        task["result"] = {
            "model_name": f"{scenario}-detector",
            "metrics": _mock_metrics(dataset_size),
        }
        task["status"] = "done"
        task["finished_at"] = _now()

    async def poll(self, task_id: int) -> str:
        task = _tasks.get(task_id)
        return task["status"] if task else "not_found"

    async def fetch_result(self, task_id: int) -> dict:
        task = _tasks.get(task_id)
        return task["result"] if task else {}


service = MockTrainingService()
