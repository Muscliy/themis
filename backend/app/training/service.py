"""Mock 训练服务（异步）。

模拟独立的 GPU 训练机：提交训练任务后立即返回 task_id，后台异步「训练」，
完成后产出评估指标 + 符合机器学习特征的训练过程曲线（TensorBoard 式）。

曲线特征：
- acc 对数式增长（前期快、后期趋稳），train 略高于 val；
- loss 指数衰减，val 略高于 train；
- lr 采用 cosine 衰减，起始值由训练参数决定。
"""

from __future__ import annotations

import asyncio
import math
import random
from datetime import datetime

from app.domain.defect_registry import defects_of

# 模拟训练延迟范围（秒）
_TRAIN_DELAY = (2.0, 4.5)

# 训练参数默认值
DEFAULT_PARAMS: dict = {
    "epochs": 100,
    "batch_size": 32,
    "learning_rate": 0.001,
    "optimizer": "Adam",
    "model_arch": "YOLOv8",
    "augmentation": True,
}

_tasks: dict[int, dict] = {}
_seq = 0


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _mock_metrics(dataset_size: int, params: dict) -> dict:
    """模拟最终评估指标（数据集越大、训练轮数越多，表现越好）。"""
    epochs = int(params.get("epochs", 100))
    base = min(0.95, 0.68 + dataset_size * 0.0012 + min(epochs, 200) * 0.0004)
    return {
        "acc": round(min(0.99, base + random.uniform(0.0, 0.03)), 3),
        "map": round(min(0.99, base + random.uniform(-0.02, 0.04)), 3),
        "precision": round(min(0.99, base + random.uniform(0.0, 0.05)), 3),
        "recall": round(max(0.5, base - random.uniform(0.0, 0.05)), 3),
        "overkill_rate": round(
            max(0.015, 0.15 - dataset_size * 0.0005 + random.uniform(-0.02, 0.02)), 3
        ),
    }


def _mock_history(scenario: str, params: dict) -> dict:
    """生成符合机器学习特征的训练过程曲线 + 混淆矩阵。"""
    epochs = max(8, min(200, int(params.get("epochs", 100))))
    lr0 = float(params.get("learning_rate", 0.001))
    optimizer = params.get("optimizer", "Adam")
    augmentation = bool(params.get("augmentation", True))

    # 优化器 / 数据增强影响收敛速度
    speed = {"Adam": 1.0, "AdamW": 1.04, "SGD": 0.72}.get(optimizer, 1.0)
    if augmentation:
        speed *= 0.94

    defect_names = [d["name"] for d in defects_of(scenario)][:5]
    classes = ["正常", *defect_names]
    n_classes = len(classes)

    points: list[dict] = []
    for e in range(1, epochs + 1):
        t = e / epochs

        # acc：对数增长（1 - exp(-k t)），后期趋稳
        acc_train = 0.60 + (0.985 - 0.60) * (1 - math.exp(-4.2 * speed * t))
        acc_val = 0.55 + (0.955 - 0.55) * (1 - math.exp(-3.6 * speed * t))
        # loss：指数衰减
        loss_train = 0.02 + (1.55 - 0.02) * math.exp(-4.6 * speed * t)
        loss_val = 0.045 + (1.85 - 0.045) * math.exp(-4.0 * speed * t)

        # 噪声：前期大、后期小
        noise = 0.012 * (1 - t) + 0.002
        acc_train += random.uniform(-noise, noise)
        acc_val += random.uniform(-noise * 1.3, noise * 1.3)
        loss_train += random.uniform(-0.015, 0.015) * (1 - t + 0.2)
        loss_val += random.uniform(-0.02, 0.02) * (1 - t + 0.2)

        # lr：cosine 衰减
        lr = lr0 * 0.5 * (1 + math.cos(math.pi * t))

        points.append(
            {
                "epoch": e,
                "acc_train": round(min(0.999, max(0.0, acc_train)), 4),
                "acc_val": round(min(0.99, max(0.0, acc_val)), 4),
                "loss_train": round(max(0.001, loss_train), 4),
                "loss_val": round(max(0.001, loss_val), 4),
                "lr": round(lr, 8),
            }
        )

    # 混淆矩阵：对角线为主（训练越充分越集中）
    diag_base = int(70 + 40 * min(1.0, epochs / 100))
    confusion = []
    for i in range(n_classes):
        row = []
        for j in range(n_classes):
            row.append(
                random.randint(diag_base, diag_base + 40)
                if i == j
                else random.randint(0, 10)
            )
        confusion.append(row)

    return {"epochs": points, "classes": classes, "confusion_matrix": confusion}


class MockTrainingService:
    """进程内 mock 训练机（异步任务处理）。"""

    async def submit(self, scenario: str, dataset_size: int, params: dict) -> dict:
        global _seq
        _seq += 1
        task: dict = {
            "id": _seq,
            "scenario": scenario,
            "dataset_size": dataset_size,
            "params": params,
            "status": "pending",
            "result": {},
            "submitted_at": _now(),
            "finished_at": None,
        }
        _tasks[_seq] = task
        asyncio.create_task(self._process(_seq, scenario, dataset_size, params))
        return task

    async def _process(
        self, task_id: int, scenario: str, dataset_size: int, params: dict
    ) -> None:
        task = _tasks[task_id]
        task["status"] = "running"
        await asyncio.sleep(random.uniform(*_TRAIN_DELAY))
        task["result"] = {
            "model_name": f"{scenario}-{params.get('model_arch', 'model')}".lower(),
            "metrics": _mock_metrics(dataset_size, params),
            "history": _mock_history(scenario, params),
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
