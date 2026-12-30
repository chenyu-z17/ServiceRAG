"""问答接口的请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.search.schemas import ImageRef

# 助手拒答原因允许值。
RefusalReason = Literal["insufficient_evidence", "permission_denied"]


class ChatRequest(BaseModel):
    """问答请求；禁止客户端提交 tenant_id、role 等权限字段。"""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        max_length=2000,
        description="用户问题，去首尾空白后 1~2000 个字符",
    )
    session_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]{1,64}$",
        description="多轮会话 ID，仅允许字母、数字、下划线和连字符；不传时由服务端生成 UUID",
    )
    stream: bool = Field(default=False, description="是否使用 SSE 流式返回")

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value: object) -> object:
        """去除问题首尾空白。"""
        # 1. 纯空白问题在长度校验阶段按空字符串失败。
        return value.strip() if isinstance(value, str) else value

    @field_validator("session_id", mode="before")
    @classmethod
    def normalize_session_id(cls, value: object) -> object:
        """把空字符串视为未传，其余字符串去除首尾空白。"""
        # 1. 空字符串按未传处理，纯空白字符串会在长度校验阶段失败。
        if isinstance(value, str):
            if value == "":
                return None
            return value.strip()
        return value


class Citation(BaseModel):
    """回答引用的本轮检索父块。"""

    index: int = Field(description="引用编号，从 1 开始")
    doc_id: str = Field(description="所属文档 ID")
    parent_id: str = Field(description="父块 ID")
    title: str = Field(description="父块或文档标题")
    source_type: str = Field(description="来源类型 product_doc / sop / ticket")
    edition: str = Field(description="适用版本 cloud / self-host / both")
    heading_path: list[str] = Field(description="标题路径")
    source_url: str | None = Field(default=None, description="来源链接")
    quote: str | None = Field(default=None, description="命中的子块摘录")


class ChatResponse(BaseModel):
    """带引用的知识库问答结果。"""

    session_id: str = Field(description="本轮会话 ID")
    answer: str = Field(description="回答文本；拒答时为固定拒答文案")
    citations: list[Citation] = Field(description="引用列表；拒答时为空数组")
    images: list[ImageRef] = Field(description="通过 ACL 的图片列表；拒答时为空数组")
    refused: bool = Field(description="是否拒答")
    refusal_reason: RefusalReason | None = Field(
        default=None,
        description="拒答原因",
    )
    trace_id: str = Field(description="请求级追踪 ID")


class ChatSessionSummary(BaseModel):
    """对话记录摘要，供侧边栏列表展示。"""

    model_config = ConfigDict(from_attributes=True)

    session_id: str = Field(description="会话 ID，后续问答与详情接口原样使用")
    title: str = Field(description="会话标题，由首轮问题生成")
    message_count: int = Field(description="会话内用户与助手消息总数")
    created_at: datetime = Field(description="创建时间（ISO 8601 UTC）")
    updated_at: datetime = Field(description="最近一轮问答完成时间（ISO 8601 UTC）")


class ChatSessionMessage(BaseModel):
    """对话详情中的单条消息。"""

    id: str = Field(description="消息 ID")
    role: Literal["user", "assistant"] = Field(description="消息角色")
    content: str = Field(description="消息正文")
    created_at: datetime = Field(description="消息创建时间（ISO 8601 UTC）")
    citations: list[Citation] = Field(default_factory=list, description="助手回答引用")
    images: list[ImageRef] = Field(default_factory=list, description="助手回答相关图片")
    refused: bool = Field(default=False, description="助手是否拒答；用户消息固定 false")
    refusal_reason: RefusalReason | None = Field(
        default=None,
        description="拒答原因；用户消息固定 null",
    )
    trace_id: str | None = Field(default=None, description="助手回答追踪 ID；用户消息固定 null")


class ChatSessionDetail(ChatSessionSummary):
    """对话详情：会话摘要与按时间正序排列的完整消息。"""

    messages: list[ChatSessionMessage] = Field(default_factory=list, description="会话消息列表")
