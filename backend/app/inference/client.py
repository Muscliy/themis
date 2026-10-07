"""推理服务客户端抽象。

主系统通过该客户端「异步」访问推理机（AI 复判服务），不感知推理
在进程内（mock）还是远程（HTTP）。Phase 3 替换为 HTTP 客户端即可对接
独立部署、可横向扩展的推理服务。
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class InferenceClient(ABC):
    """推理服务客户端接口（提交 / 轮询 / 取结果）。"""

    name: str = "base"

    @abstractmethod
    async def submit(self, scenario: str, rois: list[dict]) -> dict:
        """提交复判任务，返回任务对象（含 id / status）。"""
        raise NotImplementedError

    @abstractmethod
    async def poll(self, task_id: int) -> str:
        """查询任务状态：pending / running / done / not_found。"""
        raise NotImplementedError

    @abstractmethod
    async def fetch_results(self, task_id: int) -> list[dict]:
        """获取任务结果列表。"""
        raise NotImplementedError


class MockInferenceClient(InferenceClient):
    """进程内 mock 推理客户端（开发阶段）。"""

    name = "mock"

    def __init__(self) -> None:
        from app.inference.service import service

        self._service = service

    async def submit(self, scenario: str, rois: list[dict]) -> dict:
        return await self._service.submit(scenario, rois)

    async def poll(self, task_id: int) -> str:
        return await self._service.poll(task_id)

    async def fetch_results(self, task_id: int) -> list[dict]:
        return await self._service.fetch_results(task_id)


_client: InferenceClient | None = None


def get_inference_client() -> InferenceClient:
    """返回推理客户端（Phase 3 按配置切换 mock / http）。"""
    global _client
    if _client is None:
        _client = MockInferenceClient()
    return _client
