"""对话模型初始化与会话请求头绑定。"""

from __future__ import annotations

from typing import Any

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from app.core.config import get_settings


def create_chat_model() -> BaseChatModel:
    """通过 LangChain 的 init_chat_model 初始化 OpenAI 兼容对话模型。

    参数:
        无。

    返回值:
        可用于 LangGraph 节点的对话模型实例。
    """
    # 1. 读取 MODEL__LLM__* 配置，按 OpenAI 兼容协议创建模型客户端。
    llm_settings = get_settings().model.llm
    return init_chat_model(
        llm_settings.model,
        model_provider="openai",
        base_url=llm_settings.base_url,
        api_key=llm_settings.api_key,
        max_tokens=llm_settings.max_tokens,
        timeout=llm_settings.timeout_seconds,
        max_retries=llm_settings.max_retries,
        temperature=0,
    )


def bind_session_llm(llm: BaseChatModel, session_id: str, **kwargs: Any) -> Any:
    """为模型绑定可选的会话请求头和可选生成参数。

    参数:
        llm: 基础对话模型。
        session_id: 当前会话 ID，配置了会话请求头时作为请求头值。
        **kwargs: 需要覆盖到单次请求的模型参数，例如 max_tokens。

    返回值:
        绑定请求头和参数后的可调用模型对象。
    """
    # 1. 读取会话请求头名称；OpenCode Go 使用 x-opencode-session，普通 OpenAI 兼容接口可配置为空。
    header_name = get_settings().model.llm.session_header.strip()

    # 2. 配置了请求头时携带当前会话 ID，否则只绑定本次生成参数。
    if header_name:
        return llm.bind(extra_headers={header_name: session_id}, **kwargs)
    return llm.bind(**kwargs)
