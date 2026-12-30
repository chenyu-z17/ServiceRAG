"""回答反馈请求与响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 反馈评价和原因枚举，与接口文档和前端 Mock 保持一致。
FeedbackRating = Literal["up", "down"]
FeedbackReason = Literal[
    "incorrect_answer",
    "insufficient_evidence",
    "citation_error",
    "irrelevant",
    "permission_issue",
    "other",
]


class FeedbackRequest(BaseModel):
    """提交回答反馈请求；禁止客户端附加未定义字段。"""

    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(
        min_length=1,
        max_length=128,
        description="问答响应返回的 trace_id",
    )
    rating: FeedbackRating = Field(description="是否有帮助：up / down")
    reason: FeedbackReason | None = Field(default=None, description="反馈原因")
    comment: str | None = Field(default=None, max_length=1000, description="补充说明")

    @field_validator("trace_id", mode="before")
    @classmethod
    def strip_trace_id(cls, value: object) -> object:
        """去除 trace_id 首尾空白。"""
        # 1. 纯空白字符串会在长度校验阶段按空字符串失败。
        return value.strip() if isinstance(value, str) else value

    @field_validator("reason", mode="before")
    @classmethod
    def normalize_reason(cls, value: object) -> object:
        """把空字符串 reason 按未传处理。"""
        # 1. 保留 None 和非法值，由 Literal 枚举校验处理。
        if value is None or value == "":
            return None
        return value

    @field_validator("comment", mode="before")
    @classmethod
    def normalize_comment(cls, value: object) -> object:
        """去除补充说明首尾空白，空内容转为 None。"""
        # 1. 非字符串交给 Pydantic 做类型校验，空白字符串视为未填写。
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class FeedbackResponse(BaseModel):
    """反馈提交成功后的响应数据。"""

    model_config = ConfigDict(from_attributes=True)

    feedback_id: int = Field(description="反馈记录主键")
    trace_id: str = Field(description="对应的问答 trace_id")
    created_at: datetime = Field(description="反馈创建时间（ISO 8601 UTC）")
