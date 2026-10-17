"""训练服务客户端抽象。

主系统通过该客户端「异步」访问训练机（模型训练服务），不感知训练
在进程内（mock）还是远程（HTTP）。后续替换为 HTTP 客户端即可对接
独立部署的训练服务。
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class TrainingClient(ABC):
    """训练服务客户端接口（提交 / 轮询 / 取结果）。"""

    name: str = "base"

    @abstractmethod
    async def submit(self, scenario: str, dataset_size: int, params: dict) -> dict:
        """提交训练任务，返回任务对象（含 id / status）。"""
        raise NotImplementedError

    @abstractmethod
    async def poll(self, task_id: int) -> str:
        """查询任务状态：pending / running / done / not_found。"""
        raise NotImplementedError

    @abstractmethod
    async def fetch_result(self, task_id: int) -> dict:
        """获取训练结果（模型名 + 评估指标 + 训练过程）。"""
        raise NotImplementedError


class MockTrainingClient(TrainingClient):
    """进程内 mock 训练客户端（开发阶段）。"""

    name = "mock"

    def __init__(self) -> None:
        from app.training.service import service

        self._service = service

    async def submit(self, scenario: str, dataset_size: int, params: dict) -> dict:
        return await self._service.submit(scenario, dataset_size, params)

    async def poll(self, task_id: int) -> str:
        return await self._service.poll(task_id)

    async def fetch_result(self, task_id: int) -> dict:
        return await self._service.fetch_result(task_id)


_client: TrainingClient | None = None


def get_training_client() -> TrainingClient:
    """返回训练客户端（后续按配置切换 mock / http）。"""
    global _client
    if _client is None:
        _client = MockTrainingClient()
    return _client
