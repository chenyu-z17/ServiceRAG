"""Langfuse 追踪封装：可选启用、失败降级，统一提供 span、回调与反馈分数。"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from typing import Any

from langfuse import Langfuse, propagate_attributes
from langfuse.langchain import CallbackHandler

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# 全局 Langfuse 客户端；None 表示追踪未启用或初始化失败。
_client: Langfuse | None = None


class _NoopObservation:
    """追踪关闭时使用的空观察对象，保持调用方代码一致。"""

    def update(self, **kwargs: Any) -> None:
        """忽略所有更新参数。"""
        # 1. 追踪关闭时不执行任何操作。
        return None


@contextmanager
def _noop_span() -> Iterator[_NoopObservation]:
    """返回空观察对象的上下文管理器。"""
    # 1. 追踪关闭时直接产出一个空观察对象。
    yield _NoopObservation()


def init_tracing() -> bool:
    """按配置初始化 Langfuse 客户端。

    参数:
        无。

    返回值:
        True 表示追踪已启用，False 表示关闭或初始化失败。
    """
    global _client
    settings = get_settings()
    langfuse_settings = settings.langfuse
    # 1. 显式关闭时直接保持空客户端，不创建任何后台资源。
    if not langfuse_settings.enabled:
        _client = None
        return False

    # 2. 启用但缺少 key 时自动降级，避免影响应用启动。
    public_key = langfuse_settings.public_key.get_secret_value().strip()
    secret_key = langfuse_settings.secret_key.get_secret_value().strip()
    if not public_key or not secret_key:
        logger.warning("Langfuse 已启用但缺少 PUBLIC_KEY 或 SECRET_KEY，追踪已关闭")
        _client = None
        return False

    # 3. 创建全局客户端，异常时降级为关闭状态，不记录密钥。
    try:
        _client = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=langfuse_settings.host,
            environment=settings.app.env,
        )
    except Exception as exc:
        logger.warning("Langfuse 初始化失败，追踪已关闭 error_type=%s", type(exc).__name__)
        _client = None
        return False

    logger.info(
        "Langfuse 追踪已启用 host=%s environment=%s",
        langfuse_settings.host,
        settings.app.env,
    )
    return True


def shutdown_tracing() -> None:
    """刷新并关闭 Langfuse 客户端。"""
    global _client
    # 1. 先取出客户端并清空全局引用，再刷新队列和关闭后台资源。
    client = _client
    _client = None
    if client is None:
        return
    try:
        client.flush()
        client.shutdown()
    except Exception as exc:
        logger.warning("Langfuse 关闭失败 error_type=%s", type(exc).__name__)


def is_tracing_enabled() -> bool:
    """返回当前是否启用 Langfuse 追踪。"""
    # 1. 仅客户端初始化成功时视为启用。
    return _client is not None


def get_callback_handler() -> CallbackHandler | None:
    """返回当前 trace 下的 LangChain 回调处理器。

    参数:
        无。

    返回值:
        启用追踪时返回 CallbackHandler；关闭时返回 None。
    """
    # 1. 追踪关闭时不构造回调，避免 Langfuse SDK 产生告警或网络请求。
    if _client is None:
        return None
    return CallbackHandler()


@contextmanager
def trace_span(
    *,
    trace_id: str,
    name: str,
    as_type: str = "span",
    input: Any = None,
    metadata: dict[str, Any] | None = None,
    user_id: str | None = None,
    session_id: str | None = None,
    trace_name: str | None = None,
    tags: list[str] | None = None,
    trace_metadata: dict[str, str] | None = None,
) -> Iterator[Any]:
    """创建根 trace 观察，并把业务 trace_id 映射为 Langfuse trace ID。

    参数:
        trace_id: 业务请求追踪 ID。
        name: 观察名称。
        as_type: Langfuse 观察类型，例如 agent / span / retriever。
        input: 观察输入数据。
        metadata: 观察元数据。
        user_id: Langfuse 用户标识。
        session_id: Langfuse 会话标识。
        trace_name: trace 名称。
        tags: trace 标签列表。
        trace_metadata: 需要传播到子观察的简短 trace 元数据。

    返回值:
        观察对象上下文；追踪关闭时返回空观察对象。
    """
    # 1. 追踪关闭时返回空上下文，不改变业务流程。
    client = _client
    if client is None:
        with _noop_span() as observation:
            yield observation
        return

    # 2. 使用业务 trace_id 生成确定的 Langfuse trace ID，保证反馈分数能关联同一条 trace。
    langfuse_trace_id = Langfuse.create_trace_id(seed=trace_id)
    attributes: dict[str, Any] = {}
    if user_id:
        attributes["user_id"] = user_id
    if session_id:
        attributes["session_id"] = session_id
    if trace_name:
        attributes["trace_name"] = trace_name
    if tags:
        attributes["tags"] = tags
    if trace_metadata:
        attributes["metadata"] = trace_metadata

    # 3. 创建观察并传播 trace 级属性；业务异常只记录异常类型并继续抛出。
    with client.start_as_current_observation(
        trace_context={"trace_id": langfuse_trace_id},
        name=name,
        as_type=as_type,  # type: ignore[arg-type]
        input=input,
        metadata=metadata,
    ) as observation:
        attribute_context = propagate_attributes(**attributes) if attributes else nullcontext()
        with attribute_context:
            try:
                yield observation
            except Exception as exc:
                observation.update(level="ERROR", status_message=type(exc).__name__)
                raise


@contextmanager
def child_span(
    *,
    name: str,
    as_type: str = "span",
    input: Any = None,
    metadata: dict[str, Any] | None = None,
) -> Iterator[Any]:
    """在当前 trace 内创建子观察。

    参数:
        name: 观察名称。
        as_type: Langfuse 观察类型。
        input: 观察输入数据。
        metadata: 观察元数据。

    返回值:
        观察对象上下文；追踪关闭时返回空观察对象。
    """
    # 1. 追踪关闭时返回空上下文。
    client = _client
    if client is None:
        with _noop_span() as observation:
            yield observation
        return

    # 2. 在当前活动观察下创建子观察，业务异常只记录异常类型并继续抛出。
    with client.start_as_current_observation(
        name=name,
        as_type=as_type,  # type: ignore[arg-type]
        input=input,
        metadata=metadata,
    ) as observation:
        try:
            yield observation
        except Exception as exc:
            observation.update(level="ERROR", status_message=type(exc).__name__)
            raise


def record_feedback_score(
    trace_id: str,
    rating: str,
    reason: str | None = None,
) -> None:
    """把用户回答反馈写入对应 Langfuse trace 的分数。

    参数:
        trace_id: 问答接口返回的业务 trace_id。
        rating: 反馈评价 up / down。
        reason: 反馈原因枚举，可为空。

    返回值:
        无返回值；追踪关闭或上报失败时忽略。
    """
    # 1. 追踪关闭时不做任何操作。
    client = _client
    if client is None:
        return
    # 2. 使用与问答 trace 相同的确定性 ID 写入数值分数，不记录用户补充说明原文。
    try:
        langfuse_trace_id = Langfuse.create_trace_id(seed=trace_id)
        client.create_score(
            trace_id=langfuse_trace_id,
            name="user_feedback",
            value=1.0 if rating == "up" else 0.0,
            data_type="NUMERIC",
            metadata={"reason": reason} if reason else None,
        )
    except Exception as exc:
        logger.warning(
            "Langfuse 反馈分数写入失败 trace_id=%s error_type=%s",
            trace_id,
            type(exc).__name__,
        )
