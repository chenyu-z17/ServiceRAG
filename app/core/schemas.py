"""接口通用响应数据结构。"""

from __future__ import annotations

from pydantic import BaseModel, Field

# 成功响应的默认业务码和提示信息。
SUCCESS_CODE = "OK"
SUCCESS_MESSAGE = "success"


class ApiResponse[T](BaseModel):
    """所有 HTTP 接口统一的响应格式。"""

    code: str = Field(default=SUCCESS_CODE, description="业务状态码，OK 表示成功")
    message: str = Field(default=SUCCESS_MESSAGE, description="响应提示信息")
    data: T | None = Field(default=None, description="业务数据，失败时通常为 null")


class PageResult[T](BaseModel):
    """列表接口统一分页响应。"""

    items: list[T] = Field(default_factory=list, description="当前页数据列表")
    page: int = Field(description="当前页码，从 1 开始")
    page_size: int = Field(description="每页条数")
    total: int = Field(description="总条数")
