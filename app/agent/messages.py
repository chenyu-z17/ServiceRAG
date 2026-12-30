"""问答消息构造：把用户和助手消息及本轮元数据写入 checkpointer。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage

# 附加到消息 additional_kwargs 中的服务端元数据键名。
MESSAGE_METADATA_KEY = "servicerag"


def _now_iso() -> str:
    """返回当前 UTC 时间的 ISO 8601 字符串。"""
    # 1. 统一使用 UTC，前端可直接解析并展示本地时间。
    return datetime.now(UTC).isoformat()


def build_user_message(question: str) -> HumanMessage:
    """构造带唯一 ID 和创建时间的用户消息。

    参数:
        question: 用户本轮问题文本。

    返回值:
        写入 checkpointer 的 HumanMessage。
    """
    # 1. 显式生成消息 ID，并记录消息创建时间供详情接口返回。
    return HumanMessage(
        content=question,
        id=f"msg_{uuid4().hex}",
        additional_kwargs={MESSAGE_METADATA_KEY: {"created_at": _now_iso()}},
    )


def attach_assistant_metadata(
    message: AIMessage,
    state: dict[str, Any],
    *,
    refused: bool = False,
    refusal_reason: str | None = None,
) -> AIMessage:
    """为助手消息附加本轮引用、图片、拒答和追踪信息。

    参数:
        message: 模型或节点生成的助手消息。
        state: 当前图状态，提供 trace_id、citations 和 images。
        refused: 本轮是否拒答。
        refusal_reason: 拒答原因。

    返回值:
        带有服务端元数据和唯一消息 ID 的 AIMessage。
    """
    # 1. 保留模型原有的 additional_kwargs，并写入本轮业务元数据。
    metadata = {
        "created_at": _now_iso(),
        "citations": state.get("citations", []),
        "images": state.get("images", []),
        "refused": refused,
        "refusal_reason": refusal_reason,
        "trace_id": state.get("trace_id"),
    }
    additional_kwargs = {**message.additional_kwargs, MESSAGE_METADATA_KEY: metadata}
    return message.model_copy(
        update={
            "id": message.id or f"msg_{uuid4().hex}",
            "additional_kwargs": additional_kwargs,
        }
    )


def build_assistant_message(
    state: dict[str, Any],
    content: str,
    *,
    refused: bool = False,
    refusal_reason: str | None = None,
) -> AIMessage:
    """构造带本轮元数据的助手消息。

    参数:
        state: 当前图状态。
        content: 助手回答文本。
        refused: 本轮是否拒答。
        refusal_reason: 拒答原因。

    返回值:
        可写入 checkpointer 的 AIMessage。
    """
    # 1. 创建基础消息后统一附加元数据。
    return attach_assistant_metadata(
        AIMessage(content=content),
        state,
        refused=refused,
        refusal_reason=refusal_reason,
    )
