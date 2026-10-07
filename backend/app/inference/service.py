"""Mock AI 复判推理服务（异步）。

模拟独立的 GPU 推理机：提交任务后立即返回 task_id，后台异步执行推理
（模拟 GPU 延迟），完成后可查询结果。

Phase 3 将替换为独立部署的 HTTP 推理服务（可多实例横向扩展），
本模块的「提交 / 轮询 / 取结果」接口语义与远程服务保持一致。
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime

from app.inference.mock_engine import get_engine

# 模拟 GPU 推理延迟范围（秒）
_INFER_DELAY = (0.8, 2.0)

_tasks: dict[int, dict] = {}
_seq = 0


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class MockInferenceService:
    """进程内 mock 推理机（异步任务处理）。"""

    async def submit(self, scenario: str, rois: list[dict]) -> dict:
        """提交复判任务，立即返回任务对象（status=pending）。"""
        global _seq
        _seq += 1
        task: dict = {
            "id": _seq,
            "scenario": scenario,
            "status": "pending",
            "results": [],
            "submitted_at": _now(),
            "finished_at": None,
        }
        _tasks[_seq] = task
        asyncio.create_task(self._process(_seq, scenario, rois))
        return task

    async def _process(self, task_id: int, scenario: str, rois: list[dict]) -> None:
        task = _tasks[task_id]
        task["status"] = "running"
        await asyncio.sleep(random.uniform(*_INFER_DELAY))
        engine = get_engine(scenario)
        results = []
        for roi in rois:
            r = engine.predict(scenario, roi)
            results.append(
                {
                    "category": r.category,
                    "category_name": r.category_name,
                    "confidence": r.confidence,
                    "bbox": r.bbox,
                    "is_defect": r.is_defect,
                }
            )
        task["results"] = results
        task["status"] = "done"
        task["finished_at"] = _now()

    async def poll(self, task_id: int) -> str:
        task = _tasks.get(task_id)
        return task["status"] if task else "not_found"

    async def fetch_results(self, task_id: int) -> list[dict]:
        task = _tasks.get(task_id)
        return task["results"] if task else []


service = MockInferenceService()
