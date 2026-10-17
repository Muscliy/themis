"""Mock 训练服务（异步）。

模拟独立的 GPU 训练机：提交训练任务后立即返回 task_id，后台异步「训练」
（模拟 GPU 延迟），完成后产出评估指标 + 训练过程数据（TensorBoard 式曲线）。

Phase 5 之后可替换为独立部署的训练服务（HTTP），接口语义保持一致。
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime

from app.domain.defect_registry import defects_of

# 模拟训练延迟范围（秒）
_TRAIN_DELAY = (2.0, 4.5)

_tasks: dict[int, dict] = {}
_seq = 0


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _mock_metrics(dataset_size: int) -> dict:
    """根据数据集规模模拟最终评估指标（样本越多越好）。"""
    base = min(0.95, 0.70 + dataset_size * 0.0015)
    return {
        "map": round(min(0.99, base + random.uniform(-0.03, 0.05)), 3),
        "precision": round(min(0.99, base + random.uniform(0.0, 0.05)), 3),
        "recall": round(max(0.5, base - random.uniform(0.0, 0.05)), 3),
        "overkill_rate": round(
            max(0.015, 0.15 - dataset_size * 0.0005 + random.uniform(-0.02, 0.02)), 3
        ),
    }


def _mock_history(scenario: str) -> dict:
    """模拟训练过程（每个 epoch 的 acc/loss/lr）+ 最终混淆矩阵。"""
    epochs = random.randint(18, 26)
    defect_names = [d["name"] for d in defects_of(scenario)][:5]
    classes = ["正常", *defect_names]
    n_classes = len(classes)

    acc_train = 0.60
    acc_val = 0.55
    loss_train = 1.20
    loss_val = 1.30
    points: list[dict] = []
    for e in range(1, epochs + 1):
        progress = e / epochs
        acc_train = min(0.995, 0.60 + progress * 0.36 + random.uniform(-0.008, 0.008))
        acc_val = min(0.985, 0.55 + progress * 0.40 + random.uniform(-0.012, 0.012))
        loss_train = max(0.02, 1.20 - progress * 1.08 + random.uniform(-0.02, 0.02))
        loss_val = max(0.03, 1.30 - progress * 1.12 + random.uniform(-0.03, 0.03))
        lr = 0.001 * (0.5 ** (e // 8))  # 学习率阶梯衰减
        points.append(
            {
                "epoch": e,
                "acc_train": round(acc_train, 4),
                "acc_val": round(acc_val, 4),
                "loss_train": round(loss_train, 4),
                "loss_val": round(loss_val, 4),
                "lr": round(lr, 6),
            }
        )

    # 混淆矩阵：对角线为主，少量误判
    confusion = []
    for i in range(n_classes):
        row = []
        for j in range(n_classes):
            row.append(random.randint(80, 120) if i == j else random.randint(0, 8))
        confusion.append(row)

    return {"epochs": points, "classes": classes, "confusion_matrix": confusion}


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
            "history": _mock_history(scenario),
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
