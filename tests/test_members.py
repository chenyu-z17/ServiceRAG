from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

import app.modules.members.router as members_router_module
from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import PageResult
from app.core.security import hash_activation_token, verify_password
from app.infra.database import get_session
from app.modules.audit.models import AuditLog
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import ActivationToken, User
from app.modules.auth.schemas import ActivationInfo
from app.modules.auth.service import CurrentUser
from app.modules.members.exceptions import (
    LastAdminProtectedError,
    MemberAdminForbiddenError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    MemberNotPendingActivationError,
    MemberOperationBadRequestError,
)
from app.modules.members.router import router as member_router
from app.modules.members.schemas import (
    CreateMemberRequest,
    CreateMemberResponse,
    MemberInfo,
    UpdateMemberRequest,
)
from app.modules.members.service import MemberService


def _admin_scope(tenant_id: str = "tenant-a") -> AccessScope:
    """返回租户管理员权限范围。"""
    return AccessScope(tenant_id=tenant_id, role="admin", editions=("cloud",))


def _make_user(
    user_id: int = 5,
    *,
    tenant_id: str = "tenant-a",
    username: str = "agent-tenant-a",
    role: str = "agent",
    status: str = "active",
) -> User:
    """构造带创建时间的测试成员。"""
    user = User(
        id=user_id,
        tenant_id=tenant_id,
        username=username,
        email=f"{username}@example.com",
        password_hash="hashed-placeholder",
        token_version=0,
        display_name=f"{username} 展示名",
        role=role,
        status=status,
    )
    user.created_at = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    return user


class _FakeTransaction:
    """记录事务进入与回滚的异步事务替身。"""

    def __init__(self, session: _FakeSession) -> None:
        self._session = session

    async def __aenter__(self) -> _FakeTransaction:
        """进入事务。"""
        self._session.transaction_entered += 1
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """记录异常回滚。"""
        if exc is not None:
            self._session.rollback_count += 1
        return False


class _FakeSession:
    """提供 begin、flush 的事务会话替身。"""

    def __init__(self, repository: Any = None, flush_error: Exception | None = None) -> None:
        self.repository = repository
        self.flush_error = flush_error
        self.transaction_entered = 0
        self.rollback_count = 0
        self.flush_count = 0
        self.added_objects: list[Any] = []

    def add(self, obj: Any) -> None:
        """记录加入会话的审计等对象。"""
        self.added_objects.append(obj)

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。"""
        return _FakeTransaction(self)

    async def flush(self) -> None:
        """记录 flush，并为新成员补齐自增主键和创建时间。"""
        self.flush_count += 1
        if self.flush_error is not None:
            raise self.flush_error
        if self.repository is not None:
            for user in self.repository.added_users:
                if user.id is None:
                    user.id = 31
                if getattr(user, "created_at", None) is None:
                    user.created_at = datetime.now(UTC)


class _FakeMemberRepository:
    """成员服务单元测试使用的内存仓储替身。"""

    def __init__(self) -> None:
        self.rows: list[User] = []
        self.total = 0
        self.list_calls: list[dict[str, Any]] = []
        self.member_exists_result = False
        self.members: dict[tuple[str, int], User] = {}
        self.get_calls: list[tuple[str, int, bool]] = []
        self.active_admins = 1
        self.added_users: list[User] = []
        self.added_tokens: list[ActivationToken] = []
        self.invalidated: list[tuple[int, datetime]] = []

    async def list_members(
        self,
        tenant_id: str,
        *,
        page: int,
        page_size: int,
        role: str | None = None,
        status: str | None = None,
    ) -> tuple[list[User], int]:
        """记录列表参数并返回预设成员。"""
        self.list_calls.append(
            {
                "tenant_id": tenant_id,
                "page": page,
                "page_size": page_size,
                "role": role,
                "status": status,
            }
        )
        return self.rows, self.total

    async def get_member(
        self,
        tenant_id: str,
        user_id: int,
        *,
        for_update: bool = False,
    ) -> User | None:
        """记录查询参数并返回当前租户成员。"""
        self.get_calls.append((tenant_id, user_id, for_update))
        return self.members.get((tenant_id, user_id))

    async def member_exists(self, username: str, email: str) -> bool:
        """返回预设用户名/邮箱冲突结果。"""
        return self.member_exists_result

    async def count_active_admins(self, tenant_id: str) -> int:
        """返回预设有效管理员数量。"""
        return self.active_admins

    async def invalidate_unused_activation_tokens(
        self,
        user_id: int,
        used_at: datetime,
    ) -> None:
        """记录旧激活令牌失效操作。"""
        self.invalidated.append((user_id, used_at))

    def add_user(self, user: User) -> None:
        """记录新增成员。"""
        self.added_users.append(user)

    def add_activation_token(self, activation_token: ActivationToken) -> None:
        """记录新增激活令牌。"""
        self.added_tokens.append(activation_token)


def _sample_create_request(**overrides: Any) -> CreateMemberRequest:
    """构造合法的创建成员请求。"""
    payload: dict[str, Any] = {
        "username": "agent-tenant-a-new",
        "email": "agent-tenant-a-new@example.com",
        "display_name": "New Agent",
        "role": "agent",
    }
    payload.update(overrides)
    return CreateMemberRequest.model_validate(payload)


def test_member_schemas_validation_and_normalization() -> None:
    """验证成员创建和调整请求的规范化与字段约束。"""
    request = CreateMemberRequest.model_validate(
        {
            "username": " Agent-New ",
            "email": " AGENT-NEW@Example.COM ",
            "display_name": "   ",
            "role": "agent",
        }
    )
    assert request.username == "agent-new"
    assert str(request.email) == "agent-new@example.com"
    assert request.display_name is None
    assert request.role == "agent"

    invalid_creates = [
        {"username": "agent-new", "email": "agent-new@example.com", "role": "platform_admin"},
        {
            "username": "agent-new",
            "email": "agent-new@example.com",
            "role": "agent",
            "tenant_id": "tenant-b",
        },
        {"username": "a", "email": "agent-new@example.com", "role": "agent"},
        {"username": "agent-new", "email": "bad-email", "role": "agent"},
    ]
    for payload in invalid_creates:
        with pytest.raises(ValidationError):
            CreateMemberRequest.model_validate(payload)

    update = UpdateMemberRequest.model_validate({"role": "admin", "status": "disabled"})
    assert update.role == "admin"
    assert update.status == "disabled"
    for payload in ({}, {"role": None}, {"status": None}, {"role": "platform_admin"}, {"extra": 1}):
        with pytest.raises(ValidationError):
            UpdateMemberRequest.model_validate(payload)


@pytest.mark.asyncio
async def test_list_members_requires_tenant_admin_and_uses_scope_tenant() -> None:
    """验证成员列表角色限制、租户隔离和筛选参数透传。"""
    repository = _FakeMemberRepository()
    member = _make_user()
    repository.rows = [member]
    repository.total = 1
    service = MemberService(_FakeSession(repository), repository)

    for role in ("platform_admin", "agent", "customer"):
        with pytest.raises(MemberAdminForbiddenError):
            await service.list_members(
                AccessScope(tenant_id="tenant-a", role=role, editions=("cloud",))
            )

    result = await service.list_members(
        _admin_scope(),
        page=2,
        page_size=10,
        role="agent",
        status="active",
    )
    assert repository.list_calls == [
        {
            "tenant_id": "tenant-a",
            "page": 2,
            "page_size": 10,
            "role": "agent",
            "status": "active",
        }
    ]
    assert result.total == 1
    assert result.page == 2
    assert result.page_size == 10
    assert result.items[0].id == member.id
    assert result.items[0].username == "agent-tenant-a"
    assert result.items[0].role == "agent"
    assert result.items[0].status == "active"
    assert "password_hash" not in result.items[0].model_dump()


@pytest.mark.asyncio
async def test_create_member_creates_pending_user_and_activation_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证创建成员在同一事务内写入待激活用户和一次性激活令牌。"""
    repository = _FakeMemberRepository()
    session = _FakeSession(repository)
    service = MemberService(session, repository)
    request = _sample_create_request(
        display_name=None,
        role="admin",
    )

    with caplog.at_level(logging.INFO):
        result = await service.create_member(
            _admin_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    assert session.transaction_entered == 1
    assert session.rollback_count == 0
    assert len(repository.added_users) == 1
    user = repository.added_users[0]
    assert user.tenant_id == "tenant-a"
    assert user.username == "agent-tenant-a-new"
    assert user.email == "agent-tenant-a-new@example.com"
    assert user.display_name == "agent-tenant-a-new"
    assert user.role == "admin"
    assert user.status == "pending_activation"
    assert not verify_password("", user.password_hash)
    assert len(repository.added_tokens) == 1
    activation = repository.added_tokens[0]
    assert activation.token_hash == hash_activation_token(result.activation.activation_token)
    assert activation.token_hash != result.activation.activation_token
    assert activation.user_id == user.id
    assert activation.used_at is None
    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "member.created"
    assert audit_logs[0].tenant_id == "tenant-a"
    assert audit_logs[0].actor_username == "admin-tenant-a"
    assert audit_logs[0].details == {"username": "agent-tenant-a-new", "role": "admin"}
    assert result.member.id == user.id
    assert result.member.status == "pending_activation"
    assert result.member.role == "admin"
    delta = result.activation.expires_at - datetime.now(UTC)
    assert timedelta(minutes=1439) < delta <= timedelta(minutes=1440)
    assert result.activation.activation_token not in caplog.text


@pytest.mark.asyncio
async def test_create_member_rejects_non_admin_and_conflicts() -> None:
    """验证非租户管理员、重复用户名/邮箱和并发唯一约束冲突。"""
    repository = _FakeMemberRepository()
    session = _FakeSession(repository)
    service = MemberService(session, repository)
    request = _sample_create_request()

    with pytest.raises(MemberAdminForbiddenError):
        await service.create_member(
            AccessScope(tenant_id="platform", role="platform_admin", editions=("cloud",)),
            request,
            operator_user_id=1,
            operator_username="admin-platform",
        )
    assert session.transaction_entered == 0

    repository.member_exists_result = True
    with pytest.raises(MemberAlreadyExistsError):
        await service.create_member(
            _admin_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )
    assert session.rollback_count == 1

    repository.member_exists_result = False
    failing_session = _FakeSession(
        repository,
        flush_error=IntegrityError(
            "INSERT INTO users",
            {},
            Exception('duplicate key value violates unique constraint "users_email_key"'),
        ),
    )
    with pytest.raises(MemberAlreadyExistsError):
        await MemberService(failing_session, repository).create_member(
            _admin_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )
    assert failing_session.rollback_count == 1
    assert [obj for obj in session.added_objects if isinstance(obj, AuditLog)] == []


@pytest.mark.asyncio
async def test_update_member_rules_and_last_admin_protection() -> None:
    """验证成员调整的租户归属、待激活限制、自停用和最后管理员保护。"""
    repository = _FakeMemberRepository()
    session = _FakeSession(repository)
    service = MemberService(session, repository)
    target = _make_user(user_id=5, role="agent", status="active")
    repository.members[("tenant-a", 5)] = target

    with pytest.raises(MemberNotFoundError):
        await service.update_member(
            _admin_scope(),
            99,
            UpdateMemberRequest(role="agent"),
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    pending = _make_user(user_id=6, role="agent", status="pending_activation")
    repository.members[("tenant-a", 6)] = pending
    with pytest.raises(MemberOperationBadRequestError):
        await service.update_member(
            _admin_scope(),
            6,
            UpdateMemberRequest(status="active"),
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )
    role_only = await service.update_member(
        _admin_scope(),
        6,
        UpdateMemberRequest(role="admin"),
        operator_user_id=1,
        operator_username="admin-tenant-a",
    )
    assert role_only.role == "admin"
    assert pending.status == "pending_activation"
    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "member.updated"
    assert audit_logs[0].details == {
        "role_from": "agent",
        "role_to": "admin",
        "status_from": "pending_activation",
        "status_to": "pending_activation",
    }

    with pytest.raises(MemberOperationBadRequestError):
        await service.update_member(
            _admin_scope(),
            5,
            UpdateMemberRequest(status="disabled"),
            operator_user_id=5,
            operator_username="agent-tenant-a",
        )

    admin = _make_user(user_id=7, role="admin", status="active")
    repository.members[("tenant-a", 7)] = admin
    repository.active_admins = 1
    with pytest.raises(LastAdminProtectedError):
        await service.update_member(
            _admin_scope(),
            7,
            UpdateMemberRequest(role="agent"),
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )
    with pytest.raises(LastAdminProtectedError):
        await service.update_member(
            _admin_scope(),
            7,
            UpdateMemberRequest(status="disabled"),
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    repository.active_admins = 2
    updated = await service.update_member(
        _admin_scope(),
        7,
        UpdateMemberRequest(status="disabled"),
        operator_user_id=1,
        operator_username="admin-tenant-a",
    )
    assert updated.status == "disabled"
    assert admin.status == "disabled"
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 2

    disabled = await service.update_member(
        _admin_scope(),
        5,
        UpdateMemberRequest(status="disabled"),
        operator_user_id=1,
        operator_username="admin-tenant-a",
    )
    assert disabled.status == "disabled"
    assert target.status == "disabled"
    assert repository.get_calls[-1] == ("tenant-a", 5, True)
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 3

    # 角色和状态都未变化时不追加审计记录。
    unchanged = await service.update_member(
        _admin_scope(),
        5,
        UpdateMemberRequest(status="disabled"),
        operator_user_id=1,
        operator_username="admin-tenant-a",
    )
    assert unchanged.status == "disabled"
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 3


@pytest.mark.asyncio
async def test_resend_activation_invalidates_old_tokens(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证重发激活令牌仅允许待激活成员并使旧令牌失效。"""
    repository = _FakeMemberRepository()
    session = _FakeSession(repository)
    service = MemberService(session, repository)
    pending = _make_user(user_id=6, role="agent", status="pending_activation")
    repository.members[("tenant-a", 6)] = pending

    with pytest.raises(MemberNotFoundError):
        await service.resend_activation(
            _admin_scope(),
            99,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    active = _make_user(user_id=5, role="agent", status="active")
    repository.members[("tenant-a", 5)] = active
    with pytest.raises(MemberNotPendingActivationError):
        await service.resend_activation(
            _admin_scope(),
            5,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    with caplog.at_level(logging.INFO):
        result = await service.resend_activation(
            _admin_scope(),
            6,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "member.activation_resent"
    assert audit_logs[0].details == {"expires_at": result.expires_at.isoformat()}
    assert len(repository.invalidated) == 1
    assert repository.invalidated[0][0] == 6
    assert isinstance(repository.invalidated[0][1], datetime)
    assert len(repository.added_tokens) == 1
    activation = repository.added_tokens[0]
    assert activation.token_hash == hash_activation_token(result.activation_token)
    assert activation.user_id == 6
    assert pending.status == "pending_activation"
    assert pending.role == "agent"
    delta = result.expires_at - datetime.now(UTC)
    assert timedelta(minutes=1439) < delta <= timedelta(minutes=1440)
    assert result.activation_token not in caplog.text


class _FakeMemberRouteService:
    """记录成员路由调用并返回预设结果的替身。"""

    list_result: Any = None
    create_result: Any = None
    update_result: Any = None
    activation_result: Any = None
    error: Exception | None = None
    calls: list[dict[str, Any]] = []

    def __init__(self, session: Any) -> None:
        self.session = session

    async def list_members(self, scope: AccessScope, **kwargs: Any) -> Any:
        """记录列表调用。"""
        self.__class__.calls.append({"method": "list", "scope": scope, **kwargs})
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.list_result

    async def create_member(self, scope: AccessScope, request: Any, **kwargs: Any) -> Any:
        """记录创建调用。"""
        self.__class__.calls.append(
            {"method": "create", "scope": scope, "request": request, **kwargs}
        )
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.create_result

    async def update_member(
        self,
        scope: AccessScope,
        user_id: int,
        request: Any,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> Any:
        """记录调整调用。"""
        self.__class__.calls.append(
            {
                "method": "update",
                "scope": scope,
                "user_id": user_id,
                "request": request,
                "operator_user_id": operator_user_id,
                "operator_username": operator_username,
            }
        )
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.update_result

    async def resend_activation(
        self,
        scope: AccessScope,
        user_id: int,
        **kwargs: Any,
    ) -> Any:
        """记录重发调用。"""
        self.__class__.calls.append(
            {"method": "resend", "scope": scope, "user_id": user_id, **kwargs}
        )
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.activation_result


def _make_current_user() -> CurrentUser:
    """构造租户管理员当前用户。"""
    return CurrentUser(
        user_id=1,
        username="admin-tenant-a",
        email="admin-tenant-a@example.com",
        display_name="Tenant A Admin",
        avatar_key=None,
        tenant_id="tenant-a",
        role="admin",
        editions=("cloud",),
    )


def _build_member_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """挂载成员路由并注入替身依赖。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(member_router)

    async def fake_user() -> CurrentUser:
        """返回预设租户管理员。"""
        return _make_current_user()

    async def fake_session() -> AsyncIterator[Any]:
        """返回空会话替身。"""
        yield SimpleNamespace()

    test_app.dependency_overrides[get_current_user] = fake_user
    test_app.dependency_overrides[get_session] = fake_session
    monkeypatch.setattr(members_router_module, "MemberService", _FakeMemberRouteService)
    return TestClient(test_app)


@pytest.fixture(autouse=True)
def _reset_route_fakes() -> None:
    """重置成员路由测试替身。"""
    _FakeMemberRouteService.calls = []
    _FakeMemberRouteService.error = None


def test_member_routes_list_create_update_and_resend(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证成员四个路由的参数、状态码和统一响应结构。"""
    member = MemberInfo(
        id=5,
        username="agent-tenant-a",
        email="agent-tenant-a@example.com",
        display_name="Agent A",
        role="agent",
        status="active",
        created_at=datetime(2026, 12, 20, 8, 0, tzinfo=UTC),
    )
    _FakeMemberRouteService.list_result = PageResult[MemberInfo](
        items=[member],
        page=1,
        page_size=10,
        total=1,
    )
    _FakeMemberRouteService.create_result = CreateMemberResponse(
        member=member.model_copy(
            update={"id": 6, "status": "pending_activation", "role": "customer"}
        ),
        activation=ActivationInfo(
            activation_token="act_once",
            expires_at=datetime(2026, 12, 30, 8, 0, tzinfo=UTC),
        ),
    )
    _FakeMemberRouteService.update_result = member.model_copy(update={"role": "admin"})
    _FakeMemberRouteService.activation_result = ActivationInfo(
        activation_token="act_new",
        expires_at=datetime(2026, 12, 30, 8, 0, tzinfo=UTC),
    )
    client = _build_member_client(monkeypatch)

    listed = client.get("/api/v1/tenant/members?page=1&page_size=10&role=agent&status=active")
    assert listed.status_code == 200
    assert listed.json()["data"]["items"][0]["username"] == "agent-tenant-a"
    assert _FakeMemberRouteService.calls[0]["scope"].tenant_id == "tenant-a"
    assert _FakeMemberRouteService.calls[0]["role"] == "agent"
    assert _FakeMemberRouteService.calls[0]["status"] == "active"

    created = client.post(
        "/api/v1/tenant/members",
        json={
            "username": "agent-tenant-a-new",
            "email": "agent-tenant-a-new@example.com",
            "role": "customer",
        },
    )
    assert created.status_code == 201
    assert created.json()["data"]["activation"]["activation_token"] == "act_once"
    assert created.json()["data"]["member"]["status"] == "pending_activation"
    assert _FakeMemberRouteService.calls[1]["request"].role == "customer"
    assert _FakeMemberRouteService.calls[1]["operator_username"] == "admin-tenant-a"

    updated = client.patch(
        "/api/v1/tenant/members/5",
        json={"role": "admin"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["role"] == "admin"
    assert _FakeMemberRouteService.calls[2]["user_id"] == 5
    assert _FakeMemberRouteService.calls[2]["operator_user_id"] == 1
    assert _FakeMemberRouteService.calls[2]["operator_username"] == "admin-tenant-a"

    resent = client.post("/api/v1/tenant/members/6/activation")
    assert resent.status_code == 200
    assert resent.json()["data"]["activation_token"] == "act_new"
    assert _FakeMemberRouteService.calls[3]["user_id"] == 6
    assert _FakeMemberRouteService.calls[3]["operator_username"] == "admin-tenant-a"

    invalid_query = client.get("/api/v1/tenant/members?role=platform_admin")
    assert invalid_query.status_code == 422
    assert invalid_query.json()["code"] == "VALIDATION_ERROR"

    invalid_create = client.post(
        "/api/v1/tenant/members",
        json={
            "username": "agent-new",
            "email": "agent-new@example.com",
            "role": "platform_admin",
        },
    )
    assert invalid_create.status_code == 422

    invalid_update = client.patch("/api/v1/tenant/members/5", json={})
    assert invalid_update.status_code == 422
    assert invalid_update.json()["code"] == "VALIDATION_ERROR"

    invalid_user_id = client.patch("/api/v1/tenant/members/not-int", json={"role": "agent"})
    assert invalid_user_id.status_code == 422


def test_member_routes_map_business_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证成员路由把业务异常映射为统一错误响应。"""
    client = _build_member_client(monkeypatch)

    _FakeMemberRouteService.error = MemberAdminForbiddenError()
    forbidden = client.get("/api/v1/tenant/members")
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    _FakeMemberRouteService.error = MemberNotFoundError()
    missing = client.patch("/api/v1/tenant/members/99", json={"role": "agent"})
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    _FakeMemberRouteService.error = LastAdminProtectedError()
    protected = client.patch("/api/v1/tenant/members/7", json={"status": "disabled"})
    assert protected.status_code == 409
    assert protected.json()["code"] == "LAST_ADMIN_PROTECTED"

    _FakeMemberRouteService.error = MemberNotPendingActivationError()
    not_pending = client.post("/api/v1/tenant/members/5/activation")
    assert not_pending.status_code == 409
    assert not_pending.json()["code"] == "MEMBER_NOT_PENDING_ACTIVATION"

    _FakeMemberRouteService.error = MemberOperationBadRequestError(
        "待激活成员不能直接调整状态，请重发激活令牌"
    )
    bad_request = client.patch("/api/v1/tenant/members/6", json={"status": "active"})
    assert bad_request.status_code == 400
    assert bad_request.json()["code"] == "BAD_REQUEST"
