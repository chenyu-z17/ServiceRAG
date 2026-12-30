from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from typing import Any

import pytest
from langfuse import Langfuse
from pydantic import SecretStr

import app.observability.tracing as tracing_module
from app.core.config import LangfuseSettings


class _FakeObservation:
    """记录 update 调用的 Langfuse 观察替身。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self.updates: list[dict[str, Any]] = []

    def update(self, **kwargs: Any) -> None:
        """记录更新内容。"""
        self.updates.append(kwargs)


class _FakeLangfuseClient:
    """记录观察和分数调用的 Langfuse 客户端替身。"""

    def __init__(self) -> None:
        self.start_calls: list[dict[str, Any]] = []
        self.score_calls: list[dict[str, Any]] = []
        self.observations: list[_FakeObservation] = []
        self.score_error: Exception | None = None

    @contextmanager
    def start_as_current_observation(self, **kwargs: Any) -> Iterator[_FakeObservation]:
        """记录观察参数并返回假观察对象。"""
        observation = _FakeObservation(str(kwargs.get("name", "")))
        self.start_calls.append(kwargs)
        self.observations.append(observation)
        yield observation

    def create_score(self, **kwargs: Any) -> None:
        """记录分数参数或抛出预设异常。"""
        self.score_calls.append(kwargs)
        if self.score_error is not None:
            raise self.score_error


def _make_settings(
    *,
    enabled: bool,
    public_key: str = "",
    secret_key: str = "",
) -> SimpleNamespace:
    """构造 Langfuse 初始化测试配置。"""
    return SimpleNamespace(
        app=SimpleNamespace(env="test"),
        langfuse=LangfuseSettings(
            enabled=enabled,
            host="https://langfuse.example",
            public_key=SecretStr(public_key),
            secret_key=SecretStr(secret_key),
        ),
    )


def test_tracing_disabled_is_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证默认关闭时所有追踪入口均为空操作。"""
    # 1. 关闭状态下不返回回调、不创建观察，也不抛异常。
    monkeypatch.setattr(tracing_module, "_client", None)
    assert tracing_module.is_tracing_enabled() is False
    assert tracing_module.get_callback_handler() is None
    with tracing_module.trace_span(trace_id="trace_x", name="chat") as observation:
        observation.update(output={"ok": True})
    with tracing_module.child_span(name="retrieval") as observation:
        observation.update(output={"ok": True})
    tracing_module.record_feedback_score("trace_x", "up")

    # 2. 配置未启用时不创建客户端。
    monkeypatch.setattr(
        tracing_module,
        "get_settings",
        lambda: _make_settings(enabled=False, public_key="pub", secret_key="sec"),
    )
    assert tracing_module.init_tracing() is False
    assert tracing_module._client is None


def test_init_tracing_missing_keys_disables_and_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证启用但缺少密钥时自动降级并记录告警。"""
    # 1. 启用但缺少密钥时不初始化客户端。
    monkeypatch.setattr(
        tracing_module,
        "get_settings",
        lambda: _make_settings(enabled=True, public_key="", secret_key=""),
    )
    caplog.set_level(logging.WARNING, logger="app.observability.tracing")

    assert tracing_module.init_tracing() is False
    assert tracing_module._client is None
    assert "缺少 PUBLIC_KEY 或 SECRET_KEY" in caplog.text


def test_init_and_shutdown_tracing_with_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证启用时创建客户端并在关闭时刷新释放。"""
    # 1. 使用假客户端替换 Langfuse 构造器。
    created: list[Any] = []

    class _FakeLangfuse:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.flushed = 0
            self.shutdown_called = 0
            created.append(self)

        def flush(self) -> None:
            self.flushed += 1

        def shutdown(self) -> None:
            self.shutdown_called += 1

    monkeypatch.setattr(tracing_module, "Langfuse", _FakeLangfuse)
    monkeypatch.setattr(
        tracing_module,
        "get_settings",
        lambda: _make_settings(enabled=True, public_key="pub", secret_key="sec"),
    )

    # 2. 初始化成功并保存客户端，关闭时刷新并释放。
    assert tracing_module.init_tracing() is True
    client = tracing_module._client
    assert client is created[0]
    assert client.kwargs == {
        "public_key": "pub",
        "secret_key": "sec",
        "host": "https://langfuse.example",
        "environment": "test",
    }

    tracing_module.shutdown_tracing()
    assert tracing_module._client is None
    assert client.flushed == 1
    assert client.shutdown_called == 1


def test_trace_span_sets_trace_context_and_marks_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证 trace_span 映射 trace_id、传播属性并记录异常状态。"""
    # 1. 使用假客户端和假属性传播记录调用参数。
    client = _FakeLangfuseClient()
    propagate_calls: list[dict[str, Any]] = []

    @contextmanager
    def fake_propagate(**kwargs: Any) -> Iterator[None]:
        propagate_calls.append(kwargs)
        yield

    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "propagate_attributes", fake_propagate)

    with tracing_module.trace_span(
        trace_id="trace_abc",
        name="chat",
        as_type="agent",
        input={"question": "如何排查 429？"},
        metadata={"tenant_id": "tenant-a"},
        user_id="tenant-a:2",
        session_id="session-1",
        trace_name="chat",
        tags=["chat"],
        trace_metadata={"tenant_id": "tenant-a"},
    ) as observation:
        observation.update(output={"answer": "ok"})

    assert client.start_calls[0]["trace_context"] == {
        "trace_id": Langfuse.create_trace_id(seed="trace_abc")
    }
    assert client.start_calls[0]["name"] == "chat"
    assert client.start_calls[0]["as_type"] == "agent"
    assert client.start_calls[0]["input"] == {"question": "如何排查 429？"}
    assert propagate_calls == [
        {
            "user_id": "tenant-a:2",
            "session_id": "session-1",
            "trace_name": "chat",
            "tags": ["chat"],
            "metadata": {"tenant_id": "tenant-a"},
        }
    ]
    assert observation.updates == [{"output": {"answer": "ok"}}]

    # 2. 业务异常时记录 ERROR 级别并继续抛出。
    with pytest.raises(RuntimeError):
        with tracing_module.trace_span(trace_id="trace_err", name="chat"):
            raise RuntimeError("boom")
    assert client.observations[-1].updates[-1] == {
        "level": "ERROR",
        "status_message": "RuntimeError",
    }


def test_child_span_and_callback_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证子观察不带 trace_context，并返回 Langfuse 回调处理器。"""
    # 1. 在已有 trace 中创建子观察并记录输出。
    client = _FakeLangfuseClient()
    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "CallbackHandler", lambda: "callback-handler")

    with tracing_module.child_span(
        name="retrieval",
        as_type="retriever",
        input={"queries": ["q"]},
        metadata={"tenant_id": "tenant-a"},
    ) as observation:
        observation.update(output={"result_count": 1})

    assert "trace_context" not in client.start_calls[0]
    assert client.start_calls[0]["name"] == "retrieval"
    assert client.start_calls[0]["as_type"] == "retriever"
    assert client.observations[0].updates == [{"output": {"result_count": 1}}]
    assert tracing_module.get_callback_handler() == "callback-handler"


def test_record_feedback_score_maps_trace_and_swallows_errors(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证反馈分数使用确定性 trace ID，且上报失败不影响业务。"""
    # 1. down 写入 0 分并携带原因，up 写入 1 分且不携带元数据。
    client = _FakeLangfuseClient()
    monkeypatch.setattr(tracing_module, "_client", client)

    tracing_module.record_feedback_score("trace_abc", "down", "citation_error")
    tracing_module.record_feedback_score("trace_abc", "up")

    expected_trace_id = Langfuse.create_trace_id(seed="trace_abc")
    assert client.score_calls[0] == {
        "trace_id": expected_trace_id,
        "name": "user_feedback",
        "value": 0.0,
        "data_type": "NUMERIC",
        "metadata": {"reason": "citation_error"},
    }
    assert client.score_calls[1]["value"] == 1.0
    assert client.score_calls[1]["metadata"] is None

    # 2. 上报异常只记录告警，不向调用方抛出。
    client.score_error = RuntimeError("langfuse down")
    caplog.set_level(logging.WARNING, logger="app.observability.tracing")
    tracing_module.record_feedback_score("trace_abc", "up")
    assert "Langfuse 反馈分数写入失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text
    assert "langfuse down" not in caplog.text


def test_trace_span_without_attributes_uses_nullcontext(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证没有 trace 级属性时不调用 propagate_attributes。"""
    # 1. 不传用户、会话和标签时直接使用空上下文。
    client = _FakeLangfuseClient()
    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "propagate_attributes", lambda **kwargs: nullcontext())

    with tracing_module.trace_span(trace_id="trace_min", name="search"):
        pass

    assert client.start_calls[0]["trace_context"]["trace_id"] == Langfuse.create_trace_id(
        seed="trace_min"
    )
