"""问答 Agent 的状态定义与运行时上下文。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope


class ChatState(TypedDict, total=False):
    """LangGraph 问答状态，随 checkpointer 保存为会话快照。"""

    messages: Annotated[list[AnyMessage], add_messages]  # 多轮对话消息
    question: str  # 本轮用户问题
    trace_id: str  # 本轮请求追踪 ID
    intent: Literal["greeting", "chitchat", "business"]  # 本轮意图
    chitchat_count: int  # 当前会话已调用闲聊 agent 的次数
    contexts: list[dict[str, Any]]  # 本轮检索命中的父块上下文
    evidence_sufficient: bool  # 是否有足够证据回答
    answer: str  # 本轮回答文本
    citations: list[dict[str, Any]]  # 本轮引用列表
    images: list[dict[str, Any]]  # 本轮通过 ACL 的图片引用
    refused: bool  # 是否拒答
    refusal_reason: str | None  # 拒答原因


@dataclass(frozen=True, slots=True)
class ChatContext:
    """单次问答的运行时上下文，由服务端注入且不写入 checkpoint。"""

    scope: AccessScope  # 服务端权限范围
    user_id: int  # 当前登录用户主键，用于隔离会话快照
    session_id: str  # 当前会话 ID，用于可选的会话请求头
    session: AsyncSession  # 请求级数据库会话，用于查询图片绑定
