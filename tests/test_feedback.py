from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.chat.models import ChatTrace
from app.modules.chat.repository import ChatSessionRepository
from app.modules.feedback.exceptions import FeedbackSubmitError
from app.modules.feedback.models import Feedback
from app.modules.feedback.router import router as feedback_router
from app.modules.feedback.schemas import FeedbackRequest
from app.modules.feedback.service import FeedbackService
from app.observability import tracing as tracing_module

TEST_SCOPE = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))
TEST_CREATED_AT = datetime(2026, 12, 28, 10, 5, tzinfo=UTC)


class _FakeResult:
    """模拟 SQLAlchemy Result 的 scalar_one_or_none 方法。"""

    def __init__(self, trace: ChatTrace | None) -> None:
        self._trace = trace

    def scalar_one_or_none(self) -> ChatTrace | None:
        """返回预设 trace 归属记录。"""
        return self._trace


class _FakeSession:
    """提供反馈查询与写入所需最小能力的数据库会话替身。"""

    def __init__(self, trace: ChatTrace | None) -> None:
        self.trace = trace
        self.statements: list[Any] = []
        self.added: list[Any] = []
        self.committed = 0
        self.rolled_back = 0
        self._next_id = 101

    async def execute(self, statement: Any) -> _FakeResult:
        """记录查询语句并返回预设 trace 记录。"""
        # 1. 反馈流程只有 trace 归属查询使用 execute。
        self.statements.append(statement)
        return _FakeResult(self.trace)

    def add(self, instance: Any) -> None:
        """记录待写入的 ORM 对象。"""
        # 1. 保存反馈对象供 flush 填充主键与创建时间。
        self.added.append(instance)

    async def flush(self) -> None:
        """为待写入对象模拟数据库生成主键和创建时间。"""
        # 1. 模拟 BIGSERIAL 和服务端 created_at 默认值。
        for instance in self.added:
            if instance.feedback_id is None:
                instance.feedback_id = self._next_id
                self._next_id += 1
            if instance.created_at is None:
                instance.created_at = TEST_CREATED_AT

    async def refresh(self, instance: Any) -> None:
        """模拟刷新 ORM 对象。"""
        # 1. 假会话在 flush 阶段已经填充字段，无需额外操作。
        return None

    async def commit(self) -> None:
        """记录事务提交次数。"""
        self.committed += 1

    async def rollback(self) -> None:
        """记录事务回滚次数。"""
        self.rolled_back += 1


class _FakeRepository:
    """可控制 trace 查询与写入异常的反馈仓储替身。"""

    def __init__(
        self,
        trace: ChatTrace | None,
        *,
        create_error: Exception | None = None,
    ) -> None:
        self.trace = trace
        self.create_error = create_error
        self.trace_queries: list[dict[str, Any]] = []
        self.create_calls: list[dict[str, Any]] = []

    async def get_trace_by_owner(self, **kwargs: Any) -> ChatTrace | None:
        """记录 trace 归属查询参数并返回预设结果。"""
        # 1. 保存服务端传入的 trace_id、租户和用户主键。
        self.trace_queries.append(kwargs)
        return self.trace

    async def create(self, **kwargs: Any) -> Feedback:
        """记录反馈写入参数或抛出预设异常。"""
        # 1. 模拟写入失败，或构造带主键和时间的反馈对象。
        self.create_calls.append(kwargs)
        if self.create_error is not None:
            raise self.create_error
        return Feedback(
            feedback_id=101,
            trace_id=kwargs["trace_id"],
            tenant_id=kwargs["tenant_id"],
            user_id=kwargs["user_id"],
            rating=kwargs["rating"],
            reason=kwargs["reason"],
            comment=kwargs["comment"],
            created_at=TEST_CREATED_AT,
        )


class _RecordingSession:
    """记录执行 SQL 语句的会话替身。"""

    def __init__(self) -> None:
        self.statements: list[Any] = []

    async def execute(self, statement: Any) -> None:
        """记录 SQL 语句。"""
        self.statements.append(statement)


def _make_trace(
    *,
    trace_id: str = "trace_1",
    tenant_id: str = "tenant-a",
    user_id: int = 2,
) -> ChatTrace:
    """构造问答 trace 归属测试对象。"""
    return ChatTrace(
        trace_id=trace_id,
        tenant_id=tenant_id,
        user_id=user_id,
        session_id="session-1",
    )


def _make_current_user(
    *,
    tenant_id: str = "tenant-a",
    role: str = "agent",
    editions: tuple[str, ...] = ("cloud",),
) -> CurrentUser:
    """构造服务端认证上下文中的当前用户。"""
    return CurrentUser(
        user_id=2,
        username=f"{role}-{tenant_id}",
        email=f"{role}-{tenant_id}@example.com",
        display_name="Test User",
        avatar_key=None,
        tenant_id=tenant_id,
        role=role,
        editions=editions,
    )


def _build_client(
    *,
    current_user: CurrentUser | None = None,
    session: Any = None,
    override_auth: bool = True,
) -> TestClient:
    """构造仅挂载反馈路由的轻量 FastAPI 测试客户端。"""
    # 1. 创建独立应用并注册统一异常处理器和反馈路由。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(feedback_router)
    fake_session = session or _FakeSession(_make_trace())

    async def fake_current_user() -> CurrentUser:
        """返回预设当前用户。"""
        return current_user or _make_current_user()

    async def fake_session_dependency() -> AsyncIterator[Any]:
        """产出预设数据库会话替身。"""
        yield fake_session

    # 2. 覆盖请求级会话和当前用户依赖。
    test_app.dependency_overrides[get_session] = fake_session_dependency
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


def test_feedback_request_normalizes_fields_and_rejects_invalid_values() -> None:
    """验证反馈请求的去空白、空值归一化和非法字段校验。"""
    # 1. 合法的去空白、空 reason 和空 comment 按契约归一化。
    request = FeedbackRequest(
        trace_id="  trace_1  ",
        rating="down",
        reason="",
        comment="  引用的段落没有包含答案  ",
    )
    assert request.trace_id == "trace_1"
    assert request.reason is None
    assert request.comment == "引用的段落没有包含答案"
    assert FeedbackRequest(trace_id="trace_1", rating="up", comment="   ").comment is None

    # 2. 非法字段均校验失败，包括未定义归属字段。
    invalid_payloads = [
        {"trace_id": "   ", "rating": "up"},
        {"trace_id": "trace_1", "rating": "neutral"},
        {"trace_id": "trace_1", "rating": "down", "reason": "unknown"},
        {"trace_id": "trace_1", "rating": "down", "comment": "x" * 1001},
        {"trace_id": "trace_1", "rating": "up", "tenant_id": "tenant-b"},
        {"trace_id": "trace_1", "rating": "up", "user_id": 99},
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            FeedbackRequest.model_validate(payload)


async def test_chat_repository_upsert_trace_uses_conflict_do_nothing() -> None:
    """验证问答 trace 归属写入使用 ON CONFLICT DO NOTHING 且幂等。"""
    # 1. 执行仓储写入并编译 SQL 检查目标表和冲突处理。
    session = _RecordingSession()
    await ChatSessionRepository(session).upsert_trace(  # type: ignore[arg-type]
        trace_id="trace_1",
        tenant_id="tenant-a",
        user_id=2,
        session_id="session-1",
    )

    assert len(session.statements) == 1
    sql = str(session.statements[0].compile(dialect=postgresql.dialect()))
    assert "INSERT INTO chat_traces" in sql
    assert "ON CONFLICT (trace_id) DO NOTHING" in sql


def test_feedback_endpoint_creates_feedback_for_owner_trace() -> None:
    """验证登录用户对自己的 trace 提交反馈返回 201 和完整响应。"""
    # 1. 构造返回当前用户 trace 的数据库会话并发送请求。
    session = _FakeSession(_make_trace())
    client = _build_client(session=session)

    response = client.post(
        "/api/v1/feedback",
        json={
            "trace_id": "  trace_1  ",
            "rating": "down",
            "reason": "citation_error",
            "comment": "  引用的段落没有包含答案  ",
        },
    )

    # 2. 校验 201 响应结构与字段。
    assert response.status_code == 201
    assert response.json() == {
        "code": "OK",
        "message": "success",
        "data": {
            "feedback_id": 101,
            "trace_id": "trace_1",
            "created_at": "2026-12-28T10:05:00Z",
        },
    }
    assert session.committed == 1

    # 3. 写入字段使用服务端租户和用户，并保存去空白后的反馈内容。
    assert len(session.added) == 1
    feedback = session.added[0]
    assert feedback.trace_id == "trace_1"
    assert feedback.tenant_id == "tenant-a"
    assert feedback.user_id == 2
    assert feedback.rating == "down"
    assert feedback.reason == "citation_error"
    assert feedback.comment == "引用的段落没有包含答案"

    # 4. 归属查询同时限制 trace_id、当前租户和当前用户。
    query_sql = str(
        session.statements[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "chat_traces.trace_id = 'trace_1'" in query_sql
    assert "chat_traces.tenant_id = 'tenant-a'" in query_sql
    assert "chat_traces.user_id = 2" in query_sql


@pytest.mark.parametrize(
    "current_user",
    [
        _make_current_user(tenant_id="tenant-b"),
        _make_current_user(tenant_id="tenant-a"),
    ],
)
def test_feedback_endpoint_returns_404_for_missing_or_foreign_trace(
    current_user: CurrentUser,
) -> None:
    """验证 trace 不存在、属于其他用户或其他租户时统一返回 404。"""
    # 1. 数据库归属查询无匹配记录时返回统一 NOT_FOUND，不泄漏 trace 是否存在。
    session = _FakeSession(None)
    client = _build_client(current_user=current_user, session=session)

    response = client.post(
        "/api/v1/feedback",
        json={"trace_id": "trace_other", "rating": "up"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "code": "NOT_FOUND",
        "message": "反馈对应的回答不存在或无权访问",
        "data": None,
    }
    assert session.added == []
    assert session.committed == 0


def test_feedback_endpoint_validates_payload_and_requires_login() -> None:
    """验证非法请求返回 422 字段错误，未登录返回 401。"""
    # 1. 未登录访问返回 401。
    unauthenticated = _build_client(override_auth=False)
    unauthorized = unauthenticated.post(
        "/api/v1/feedback",
        json={"trace_id": "trace_1", "rating": "up"},
    )
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "UNAUTHORIZED"

    # 2. 非法字段返回 422，字段路径与请求字段一致。
    client = _build_client()
    cases = [
        ({"trace_id": "   ", "rating": "up"}, "trace_id"),
        ({"trace_id": "trace_1", "rating": "neutral"}, "rating"),
        ({"trace_id": "trace_1", "rating": "down", "reason": "unknown"}, "reason"),
        ({"trace_id": "trace_1", "rating": "down", "comment": "x" * 1001}, "comment"),
        ({"trace_id": "trace_1", "rating": "up", "tenant_id": "tenant-b"}, "tenant_id"),
    ]
    for payload, field in cases:
        response = client.post("/api/v1/feedback", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert body["data"]["errors"][0]["field"] == field


async def test_feedback_service_rolls_back_and_redacts_comment_on_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证反馈写入异常时回滚事务，且日志和响应不泄漏补充说明内容。"""
    # 1. 使用写入必失败的仓储并捕获错误日志。
    secret_comment = "secret-comment-do-not-log"
    repository = _FakeRepository(
        _make_trace(),
        create_error=RuntimeError(secret_comment),
    )
    session = _FakeSession(_make_trace())
    service = FeedbackService(session, repository=repository)  # type: ignore[arg-type]
    caplog.set_level(logging.ERROR, logger="app.modules.feedback.service")

    # 2. 服务抛出统一 500 错误，会话回滚且日志仅记录异常类型。
    with pytest.raises(FeedbackSubmitError) as exc_info:
        await service.submit(
            TEST_SCOPE,
            2,
            FeedbackRequest(
                trace_id="trace_1",
                rating="down",
                comment=secret_comment,
            ),
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.code == "INTERNAL_ERROR"
    assert session.rolled_back == 1
    assert session.committed == 0
    assert "反馈写入失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text
    assert secret_comment not in caplog.text


async def test_feedback_service_records_langfuse_score(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证反馈提交成功后把评价写入对应 Langfuse trace 分数。"""
    # 1. 注入假 Langfuse 客户端并提交一条带原因的负向反馈。
    from langfuse import Langfuse

    class _ScoreClient:
        def __init__(self) -> None:
            self.score_calls: list[dict[str, Any]] = []

        def create_score(self, **kwargs: Any) -> None:
            """记录分数参数。"""
            self.score_calls.append(kwargs)

    score_client = _ScoreClient()
    monkeypatch.setattr(tracing_module, "_client", score_client)
    repository = _FakeRepository(_make_trace(trace_id="trace_1"))
    session = _FakeSession(_make_trace(trace_id="trace_1"))
    service = FeedbackService(session, repository=repository)  # type: ignore[arg-type]

    response = await service.submit(
        TEST_SCOPE,
        2,
        FeedbackRequest(trace_id="trace_1", rating="down", reason="citation_error"),
    )

    # 2. 分数关联到问答 trace 的确定性 Langfuse ID，只携带评价原因枚举。
    assert response.feedback_id == 101
    assert score_client.score_calls == [
        {
            "trace_id": Langfuse.create_trace_id(seed="trace_1"),
            "name": "user_feedback",
            "value": 0.0,
            "data_type": "NUMERIC",
            "metadata": {"reason": "citation_error"},
        }
    ]
