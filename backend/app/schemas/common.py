"""统一 API 响应体。"""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """统一响应结构：code=0 表示成功。"""

    code: int = 0
    message: str = "ok"
    data: T | None = None


def ok(data: T | None = None, message: str = "ok") -> ApiResponse[T]:
    """构造成功响应。"""
    return ApiResponse[T](code=0, message=message, data=data)


def fail(code: int, message: str) -> ApiResponse[None]:
    """构造失败响应。"""
    return ApiResponse[None](code=code, message=message, data=None)
