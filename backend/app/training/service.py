"""Mock 训练服务（异步，逐 epoch 实时进度）。

曲线特征参考真实 TensorBoard 训练数据（resource/runs/v1.x）：
- acc 起点较高（train ≈0.91 / val ≈0.97），前 2 个 epoch 快速收敛；
- 第 2~3 epoch 有明显回弹，之后全程持续小幅波动（不是平滑曲线）；
- loss 从 ≈0.33 快速降到 ≈0.09，再缓慢衰减；val loss 后期可能回升（过拟合迹象）；
- lr 采用 cosine 衰减到 0。

训练过程按 epoch 逐步推进并暴露实时进度，前端可轮询绘制（TensorBoard 式实时增长）。
"""

from __future__ import annotations

import asyncio
import math
import random
from datetime import datetime

from app.domain.defect_registry import defects_of

# 模拟训练总耗时（秒），按 epoch 均分
_TRAIN_DURATION = (3.5, 5.5)

# 训练参数默认值（epochs 取 20，贴近真实训练数据）
DEFAULT_PARAMS: dict = {
    "epochs": 20,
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
    """最终评估指标（贴近真实训练分布：acc ≈0.99）。"""
    epochs = int(params.get("epochs", 20))
    base = min(0.975, 0.86 + dataset_size * 0.0004 + min(epochs, 50) * 0.001)
    return {
        "acc": round(min(0.998, base + random.uniform(0.008, 0.018)), 3),
        "map": round(min(0.995, base + random.uniform(-0.015, 0.03)), 3),
        "precision": round(min(0.995, base + random.uniform(0.0, 0.04)), 3),
        "recall": round(min(0.995, max(0.6, base - random.uniform(0.0, 0.04))), 3),
        "overkill_rate": round(
            max(0.008, 0.12 - dataset_size * 0.0003 + random.uniform(-0.015, 0.015)), 3
        ),
    }


def _gen_point(epoch: int, epochs: int, lr0: float) -> dict:
    """生成单个 epoch 的指标点（参考真实 TensorBoard 曲线特征）。"""
    if epoch == 1:
        acc_tr = random.uniform(0.900, 0.922)
        acc_va = random.uniform(0.963, 0.978)
        loss_tr = random.uniform(0.30, 0.36)
        loss_va = random.uniform(0.10, 0.13)
    elif epoch == 2:
        acc_tr = random.uniform(0.970, 0.982)
        acc_va = random.uniform(0.944, 0.962)  # val 回落
        loss_tr = random.uniform(0.082, 0.102)
        loss_va = random.uniform(0.140, 0.162)  # val 回弹
    else:
        progress = (epoch - 2) / max(1, epochs - 2)
        base_tr = 0.976 + (0.9945 - 0.976) * (1 - math.exp(-3.2 * progress))
        base_va = 0.955 + (0.9917 - 0.955) * (1 - math.exp(-3.0 * progress))
        base_ltr = 0.09 * math.exp(-2.6 * progress) + 0.018
        base_lva = 0.15 * math.exp(-2.0 * progress) + 0.036

        acc_tr = base_tr + random.uniform(-0.0075, 0.0075)
        acc_va = base_va + random.uniform(-0.0075, 0.0075)
        loss_tr = base_ltr * (1 + random.uniform(-0.30, 0.30))
        loss_va = base_lva * (1 + random.uniform(-0.22, 0.22))

        # 后期 val loss 回升（过拟合迹象，概率性出现）
        if progress > 0.55 and random.random() < 0.35:
            loss_va *= random.uniform(1.12, 1.35)

    lr = lr0 * 0.5 * (1 + math.cos(math.pi * (epoch - 1) / max(1, epochs - 1)))

    return {
        "epoch": epoch,
        "acc_train": round(min(0.999, max(0.5, acc_tr)), 4),
        "acc_val": round(min(0.999, max(0.5, acc_va)), 4),
        "loss_train": round(max(0.008, loss_tr), 4),
        "loss_val": round(max(0.012, loss_va), 4),
        "lr": round(lr, 8),
    }


def _mock_confusion(scenario: str, epochs: int) -> tuple[list[str], list[list[int]]]:
    defect_names = [d["name"] for d in defects_of(scenario)][:5]
    classes = ["正常", *defect_names]
    diag = int(80 + 25 * min(1.0, epochs / 20))
    matrix = []
    for i in range(len(classes)):
        row = []
        for j in range(len(classes)):
            row.append(
                random.randint(diag, diag + 30) if i == j else random.randint(0, 6)
            )
        matrix.append(row)
    return classes, matrix


class MockTrainingService:
    """进程内 mock 训练机（逐 epoch 异步推进）。"""

    async def submit(self, scenario: str, dataset_size: int, params: dict) -> dict:
        global _seq
        _seq += 1
        epochs = max(8, min(200, int(params.get("epochs", 20))))
        task: dict = {
            "id": _seq,
            "scenario": scenario,
            "dataset_size": dataset_size,
            "params": params,
            "status": "pending",
            "result": {},
            "progress": {"status": "pending", "epoch": 0, "total": epochs, "epochs": []},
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
        epochs = max(8, min(200, int(params.get("epochs", 20))))
        lr0 = float(params.get("learning_rate", 0.001))
        step_delay = random.uniform(*_TRAIN_DURATION) / epochs

        points: list[dict] = []
        for e in range(1, epochs + 1):
            await asyncio.sleep(step_delay)
            points.append(_gen_point(e, epochs, lr0))
            task["progress"] = {
                "status": "running",
                "epoch": e,
                "total": epochs,
                "epochs": points,
            }

        classes, confusion = _mock_confusion(scenario, epochs)
        task["result"] = {
            "model_name": f"{scenario}-{params.get('model_arch', 'model')}".lower(),
            "metrics": _mock_metrics(dataset_size, params),
            "history": {
                "epochs": points,
                "classes": classes,
                "confusion_matrix": confusion,
            },
        }
        task["status"] = "done"
        task["progress"] = {
            "status": "done",
            "epoch": epochs,
            "total": epochs,
            "epochs": points,
        }
        task["finished_at"] = _now()

    async def poll(self, task_id: int) -> str:
        task = _tasks.get(task_id)
        return task["status"] if task else "not_found"

    async def fetch_result(self, task_id: int) -> dict:
        task = _tasks.get(task_id)
        return task["result"] if task else {}

    def get_progress(self, task_id: int) -> dict:
        task = _tasks.get(task_id)
        if not task:
            return {"status": "not_found", "epoch": 0, "total": 0, "epochs": []}
        return task["progress"]


service = MockTrainingService()
