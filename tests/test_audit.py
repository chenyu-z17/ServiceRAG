from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.modules.audit.router as audit_router_module
from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import PageResult
from app.infra.database import get_session
from app.modules.audit.exceptions import AuditForbiddenError
from app.modules.audit.models import AuditLog
from app.modules.audit.repository import AuditRepository
from app.modules.audit.router import router as audit_router
from app.modules.audit.schemas import AuditLogItem
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser


def _scope(role: str, tenant_id: str = "tenant-a") -> AccessScope:
    """返回指定角色的服务端权限范围。"""
    return AccessScope(tenant_id=tenant_id, role=role, editions=("cloud",))


def _make_log(log_id: int = 1) -> AuditLog:
    """构造带时间字段的测试审计记录。"""
    log = AuditLog(
        id=log_id,
        tenant_id="tenant-a",
        actor_user_id=1,
        actor_username="admin-tenant-a",
        actor_role="admin",
        action="member.updated",
        target_type="member",
        target_id="5",
        details={"role_from": "customer", "role_to": "agent"},
    )
    log.created_at = datetime(2026, 12, 29, 8, 0, tzinfo=UTC)
    return log


class _FakeAuditRepository:
    """审计服务单元测试使用的内存仓储替身。"""

    def __init__(self, logs: list[AuditLog] | None = None, total: int | None = None) -> None:
        self.logs = logs or []
        self.total = len(self.logs) if total is None else total
        self.list_calls: list[dict[str, Any]] = []

    async def list_logs(
        self,
        *,
        tenant_id: str | None,
        action: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]:
        """记录查询参数并返回预设日志。"""
        self.list_calls.append(
            {
                "tenant_id": tenant_id,
                "action": action,
                "page": page,
                "page_size": page_size,
            }
        )
        return self.logs, self.total


class _FakeResult:
    """模拟 SQLAlchemy Result 的 scalars().all()。"""

    def __init__(self, logs: list[AuditLog]) -> None:
        self._logs = logs

    def scalars(self) -> _FakeResult:
        """返回自身，支持链式调用。"""
        return self

    def all(self) -> list[AuditLog]:
        """返回预设日志列表。"""
        return self._logs


class _FakeQuerySession:
    """记录审计仓储执行的查询语句和参数。"""

    def __init__(self, logs: list[AuditLog], total: int) -> None:
        self.logs = logs
        self.total = total
        self.scalar_statement: Any = None
        self.execute_statement: Any = None

    async def scalar(self, statement: Any) -> int:
        """返回过滤后的总条数。"""
        self.scalar_statement = statement
        return self.total

    async def execute(self, statement: Any) -> _FakeResult:
        """返回预设当前页日志。"""
        self.execute_statement = statement
        return _FakeResult(self.logs)


@pytest.mark.asyncio
async def test_audit_service_scope_isolation_and_action_filter() -> None:
    """验证平台管理员看全部、租户管理员看本租户、其他角色返回 403。"""
    log = _make_log()
    repository = _FakeAuditRepository([log], total=1)
    service = AuditService(SimpleNamespace(), repository)  # type: ignore[arg-type]

    platform_result = await service.list_logs(
        _scope("platform_admin", "platform"),
        action="member.updated",
        page=2,
        page_size=10,
    )
    assert repository.list_calls[-1] == {
        "tenant_id": None,
        "action": "member.updated",
        "page": 2,
        "page_size": 10,
    }
    assert platform_result.total == 1
    assert platform_result.page == 2
    assert platform_result.page_size == 10
    assert platform_result.items[0].action == "member.updated"
    assert platform_result.items[0].details == {"role_from": "customer", "role_to": "agent"}

    await service.list_logs(_scope("admin", "tenant-a"))
    assert repository.list_calls[-1]["tenant_id"] == "tenant-a"

    for role in ("customer", "agent"):
        with pytest.raises(AuditForbiddenError):
            await service.list_logs(_scope(role))


@pytest.mark.asyncio
async def test_audit_repository_builds_filters_and_stable_order() -> None:
    """验证审计仓储按租户/事件过滤并按时间和主键倒序分页。"""
    log = _make_log()
    session = _FakeQuerySession([log], total=1)
    repository = AuditRepository(session)  # type: ignore[arg-type]

    logs, total = await repository.list_logs(
        tenant_id="tenant-a",
        action="member.updated",
        page=1,
        page_size=20,
    )
    assert total == 1
    assert logs == [log]
    scalar_sql = str(session.scalar_statement)
    execute_sql = str(session.execute_statement)
    assert "audit_logs.tenant_id" in scalar_sql
    assert "audit_logs.action" in scalar_sql
    assert "ORDER BY audit_logs.created_at DESC, audit_logs.id DESC" in execute_sql

    empty_session = _FakeQuerySession([], total=0)
    empty_repository = AuditRepository(empty_session)  # type: ignore[arg-type]
    empty_logs, empty_total = await empty_repository.list_logs(
        tenant_id=None,
        action=None,
        page=1,
        page_size=20,
    )
    assert empty_logs == []
    assert empty_total == 0
    assert empty_session.execute_statement is None
    assert "audit_logs.tenant_id" not in str(empty_session.scalar_statement)


def _make_current_user(role: str) -> CurrentUser:
    """构造审计路由测试使用的当前用户。"""
    return CurrentUser(
        user_id=1,
        username="admin-platform" if role == "platform_admin" else "admin-tenant-a",
        email="user@example.com",
        display_name="测试用户",
        avatar_key=None,
        tenant_id="platform" if role == "platform_admin" else "tenant-a",
        role=role,
        editions=("cloud",),
    )


class _FakeAuditRouteService:
    """记录审计路由调用并返回预设分页结果。"""

    result: Any = None
    error: Exception | None = None
    calls: list[dict[str, Any]] = []

    def __init__(self, session: Any) -> None:
        self.session = session

    async def list_logs(self, scope: AccessScope, **kwargs: Any) -> Any:
        """记录查询参数，按需抛出异常或返回预设结果。"""
        self.__class__.calls.append({"scope": scope, **kwargs})
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.result


def _build_audit_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    role: str = "platform_admin",
) -> TestClient:
    """挂载审计路由并注入替身依赖。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(audit_router)

    async def fake_user() -> CurrentUser:
        """返回预设当前用户。"""
        return _make_current_user(role)

    async def fake_session() -> AsyncIterator[Any]:
        """返回空会话替身。"""
        yield SimpleNamespace()

    test_app.dependency_overrides[get_current_user] = fake_user
    test_app.dependency_overrides[get_session] = fake_session
    monkeypatch.setattr(audit_router_module, "AuditService", _FakeAuditRouteService)
    return TestClient(test_app)


@pytest.fixture(autouse=True)
def _reset_route_fakes() -> None:
    """重置审计路由测试替身。"""
    _FakeAuditRouteService.calls = []
    _FakeAuditRouteService.error = None


def test_audit_route_returns_page_and_maps_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证审计路由分页响应、事件筛选参数、403 映射和参数校验。"""
    item = AuditLogItem.model_validate(_make_log())
    _FakeAuditRouteService.result = PageResult[AuditLogItem](
        items=[item],
        page=1,
        page_size=20,
        total=1,
    )
    client = _build_audit_client(monkeypatch)

    response = client.get("/api/v1/audit-logs?page=1&page_size=20&action=member.updated")
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == "OK"
    assert payload["data"]["items"][0]["action"] == "member.updated"
    assert payload["data"]["items"][0]["actor_username"] == "admin-tenant-a"
    assert payload["data"]["total"] == 1
    assert _FakeAuditRouteService.calls[0]["scope"].tenant_id == "platform"
    assert _FakeAuditRouteService.calls[0]["action"] == "member.updated"
    assert _FakeAuditRouteService.calls[0]["page"] == 1
    assert _FakeAuditRouteService.calls[0]["page_size"] == 20

    _FakeAuditRouteService.error = AuditForbiddenError()
    forbidden = client.get("/api/v1/audit-logs")
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    invalid_action = client.get("/api/v1/audit-logs?action=unknown")
    assert invalid_action.status_code == 422
    assert invalid_action.json()["code"] == "VALIDATION_ERROR"

    invalid_page = client.get("/api/v1/audit-logs?page_size=101")
    assert invalid_page.status_code == 422
