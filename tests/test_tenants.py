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

import app.modules.auth.router as auth_router_module
import app.modules.tenants.router as tenants_router_module
from app.core.access import AccessScope
from app.core.config import clear_settings_cache
from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import PageResult
from app.core.security import (
    decode_access_token_claims,
    hash_activation_token,
    hash_password,
    verify_password,
)
from app.infra.database import get_session
from app.modules.audit.models import AuditLog
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.exceptions import (
    ActivationForbiddenError,
    InvalidActivationTokenError,
)
from app.modules.auth.models import ActivationToken, Tenant, User
from app.modules.auth.router import router as auth_router
from app.modules.auth.schemas import ActivateRequest, AuthResponse, UserInfo
from app.modules.auth.service import AuthService, CurrentUser
from app.modules.members.exceptions import MemberAlreadyExistsError
from app.modules.tenants.exceptions import (
    PlatformTenantCannotDisableError,
    TenantAdminForbiddenError,
    TenantAlreadyExistsError,
    TenantNotFoundError,
)
from app.modules.tenants.repository import _resolve_admin_activation_status
from app.modules.tenants.router import router as tenants_router
from app.modules.tenants.schemas import (
    CreateTenantRequest,
    CreateTenantResponse,
    TenantInfo,
    TenantSummary,
    UpdateTenantRequest,
)
from app.modules.tenants.service import TenantService, _map_integrity_error

TEST_JWT_SECRET = "unit-test-jwt-secret-must-be-at-least-32-chars"
NEW_PASSWORD = "tenant-new-password-123"


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch: pytest.MonkeyPatch):
    """为激活测试注入 JWT 密钥并在结束后清理配置缓存。"""
    monkeypatch.setenv("AUTH__JWT_SECRET", TEST_JWT_SECRET)
    clear_settings_cache()
    yield
    clear_settings_cache()


def _platform_scope() -> AccessScope:
    """返回平台管理员权限范围。"""
    return AccessScope(
        tenant_id="platform",
        role="platform_admin",
        editions=("cloud", "self-host"),
    )


def _admin_scope() -> AccessScope:
    """返回普通租户管理员权限范围。"""
    return AccessScope(tenant_id="tenant-a", role="admin", editions=("cloud",))


def _make_tenant(
    tenant_id: str = "tenant-a",
    *,
    status: str = "active",
    display_name: str | None = None,
) -> Tenant:
    """构造带时间字段的测试租户。"""
    now = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    tenant = Tenant(
        tenant_id=tenant_id,
        display_name=display_name or f"{tenant_id} 展示名",
        editions=["cloud", "self-host"],
        status=status,
    )
    tenant.created_at = now
    tenant.updated_at = now
    return tenant


def _make_pending_user(user_id: int = 21) -> User:
    """构造待激活的租户管理员。"""
    return User(
        id=user_id,
        tenant_id="tenant-d",
        username="admin-tenant-d",
        email="admin-tenant-d@example.com",
        password_hash=hash_password("unused-random-password"),
        token_version=0,
        display_name="Tenant D Admin",
        role="admin",
        status="pending_activation",
    )


def _make_activation(user: User, *, ttl_minutes: int = 1440) -> ActivationToken:
    """构造未使用的激活令牌记录。"""
    return ActivationToken(
        token_hash=hash_activation_token("act_valid_token"),
        user_id=user.id,
        expires_at=datetime.now(UTC) + timedelta(minutes=ttl_minutes),
        used_at=None,
    )


class _FakeTransaction:
    """记录事务退出异常的异步事务替身。"""

    def __init__(self, session: _FakeSession) -> None:
        self._session = session

    async def __aenter__(self) -> _FakeTransaction:
        """进入事务。"""
        self._session.transaction_entered += 1
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """记录事务是否因异常回滚。"""
        if exc is not None:
            self._session.rollback_count += 1
        return False


class _FakeSession:
    """提供 begin、flush、refresh 的事务会话替身。"""

    def __init__(self, repository: Any = None, flush_error: Exception | None = None) -> None:
        self.repository = repository
        self.flush_error = flush_error
        self.transaction_entered = 0
        self.rollback_count = 0
        self.flush_count = 0
        self.refreshed: list[Any] = []
        self.on_flush: Any = None
        self.added_objects: list[Any] = []

    def add(self, obj: Any) -> None:
        """记录加入会话的审计等对象。"""
        self.added_objects.append(obj)

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。"""
        return _FakeTransaction(self)

    async def flush(self) -> None:
        """记录 flush，并把自增主键和默认时间补到测试对象上。"""
        self.flush_count += 1
        if self.flush_error is not None:
            raise self.flush_error
        if self.on_flush is not None:
            self.on_flush()

    async def refresh(self, obj: Any) -> None:
        """记录刷新对象并模拟触发器更新时间。"""
        self.refreshed.append(obj)
        if isinstance(obj, Tenant):
            obj.updated_at = datetime(2026, 12, 29, 10, 0, tzinfo=UTC)


class _FakeTenantRepository:
    """租户服务单元测试使用的内存仓储替身。"""

    def __init__(self) -> None:
        self.tenant_exists_result = False
        self.member_exists_result = False
        self.rows: list[tuple[Tenant, int, str]] = []
        self.total = 0
        self.list_calls: list[dict[str, Any]] = []
        self.tenants: dict[str, Tenant] = {}
        self.get_calls: list[tuple[str, bool]] = []
        self.member_counts: dict[str, int] = {}
        self.admin_statuses: dict[str, str] = {}
        self.added_tenants: list[Tenant] = []
        self.added_users: list[User] = []
        self.added_tokens: list[ActivationToken] = []

    async def list_tenants(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
        q: str | None = None,
    ) -> tuple[list[tuple[Tenant, int, str]], int]:
        """记录列表参数并返回预设分页数据。"""
        self.list_calls.append({"page": page, "page_size": page_size, "status": status, "q": q})
        return self.rows, self.total

    async def get_tenant(self, tenant_id: str, *, for_update: bool = False) -> Tenant | None:
        """记录是否加锁并返回预设租户。"""
        self.get_calls.append((tenant_id, for_update))
        return self.tenants.get(tenant_id)

    async def tenant_exists(self, tenant_id: str) -> bool:
        """返回预设租户冲突结果。"""
        return self.tenant_exists_result

    async def member_exists(self, username: str, email: str) -> bool:
        """返回预设成员冲突结果。"""
        return self.member_exists_result

    async def count_members(self, tenant_id: str) -> int:
        """返回预设成员数量。"""
        return self.member_counts.get(tenant_id, 0)

    async def get_admin_activation_status(self, tenant_id: str) -> str:
        """返回预设租户管理员激活状态。"""
        return self.admin_statuses.get(tenant_id, "active")

    def add_tenant(self, tenant: Tenant) -> None:
        """记录新增租户。"""
        self.added_tenants.append(tenant)

    def add_user(self, user: User) -> None:
        """记录新增用户并模拟自增主键。"""
        if user.id is None:
            user.id = 21
        self.added_users.append(user)

    def add_activation_token(self, activation_token: ActivationToken) -> None:
        """记录新增激活令牌。"""
        self.added_tokens.append(activation_token)


class _FakeAuthRepository:
    """激活服务测试使用的认证仓储替身。"""

    def __init__(
        self,
        activation: ActivationToken | None,
        user: User | None,
        tenant: Tenant | None,
    ) -> None:
        self.activation = activation
        self.user = user
        self.tenant = tenant
        self.activation_calls: list[tuple[str, bool]] = []

    async def get_activation_token(
        self,
        token_hash: str,
        *,
        for_update: bool = False,
    ) -> ActivationToken | None:
        """记录令牌查询并返回匹配的激活记录。"""
        self.activation_calls.append((token_hash, for_update))
        if self.activation is not None and self.activation.token_hash == token_hash:
            return self.activation
        return None

    async def get_user_with_tenant(self, user_id: int) -> tuple[User, Tenant] | None:
        """返回令牌对应的待激活用户与租户。"""
        if self.user is None or self.tenant is None or self.user.id != user_id:
            return None
        return self.user, self.tenant


def _sample_create_request(**overrides: Any) -> CreateTenantRequest:
    """构造合法的开通租户请求，可按需覆盖字段。"""
    payload: dict[str, Any] = {
        "tenant_id": "tenant-d",
        "display_name": "Tenant D",
        "editions": ["cloud"],
        "admin": {
            "username": "admin-tenant-d",
            "email": "admin-tenant-d@example.com",
            "display_name": "Tenant D Admin",
        },
    }
    payload.update(overrides)
    return CreateTenantRequest.model_validate(payload)


def test_create_tenant_request_validation_and_normalization() -> None:
    """验证开通租户请求的规范化、版本去重和字段约束。"""
    request = CreateTenantRequest.model_validate(
        {
            "tenant_id": "  Tenant-D  ",
            "display_name": "  Tenant D  ",
            "editions": ["cloud", "self-host", "cloud"],
            "admin": {
                "username": " Admin-Tenant-D ",
                "email": " ADMIN@Example.COM ",
                "display_name": "   ",
            },
            "activation_ttl_minutes": 30,
        }
    )
    assert request.tenant_id == "tenant-d"
    assert request.display_name == "Tenant D"
    assert request.editions == ["cloud", "self-host"]
    assert request.admin.username == "admin-tenant-d"
    assert str(request.admin.email) == "admin@example.com"
    assert request.admin.display_name is None
    assert request.activation_ttl_minutes == 30

    invalid_payloads = [
        {"tenant_id": "A_B", "display_name": "x", "editions": ["cloud"], "admin": {}},
        {"tenant_id": "tenant-d", "display_name": " ", "editions": ["cloud"], "admin": {}},
        {
            "tenant_id": "tenant-d",
            "display_name": "x",
            "editions": [],
            "admin": {
                "username": "admin-d",
                "email": "admin-d@example.com",
            },
        },
        {
            "tenant_id": "tenant-d",
            "display_name": "x",
            "editions": ["invalid"],
            "admin": {"username": "admin-d", "email": "admin-d@example.com"},
        },
        {
            "tenant_id": "tenant-d",
            "display_name": "x",
            "editions": ["cloud"],
            "admin": {"username": "admin-d", "email": "admin-d@example.com", "role": "admin"},
        },
        {
            "tenant_id": "tenant-d",
            "display_name": "x",
            "editions": ["cloud"],
            "admin": {"username": "admin-d", "email": "admin-d@example.com"},
            "activation_ttl_minutes": 10,
        },
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            CreateTenantRequest.model_validate(payload)

    with pytest.raises(ValidationError):
        UpdateTenantRequest.model_validate({"status": "active", "display_name": "x"})
    with pytest.raises(ValidationError):
        ActivateRequest.model_validate({"activation_token": "  ", "new_password": NEW_PASSWORD})
    with pytest.raises(ValidationError):
        ActivateRequest.model_validate({"activation_token": "act_x", "new_password": "short"})


@pytest.mark.asyncio
async def test_list_tenants_requires_platform_admin_and_returns_summary() -> None:
    """验证租户列表角色限制、查询参数透传和成员数摘要。"""
    repository = _FakeTenantRepository()
    tenant = _make_tenant("tenant-a")
    repository.rows = [(tenant, 5, "active")]
    repository.total = 1
    service = TenantService(_FakeSession(repository), repository)

    with pytest.raises(TenantAdminForbiddenError):
        await service.list_tenants(_admin_scope())

    result = await service.list_tenants(
        _platform_scope(),
        page=1,
        page_size=10,
        status="active",
        q="tenant",
    )
    assert repository.list_calls == [
        {"page": 1, "page_size": 10, "status": "active", "q": "tenant"}
    ]
    assert result.total == 1
    assert result.page == 1
    assert result.page_size == 10
    assert result.items[0].tenant_id == "tenant-a"
    assert result.items[0].member_count == 5
    assert result.items[0].admin_activation_status == "active"
    assert result.items[0].editions == ["cloud", "self-host"]


def test_resolve_admin_activation_status_priority() -> None:
    """验证管理员激活状态按有效、待激活、已停用、无管理员的优先级汇总。"""
    assert _resolve_admin_activation_status(1, 1, 1) == "active"
    assert _resolve_admin_activation_status(0, 1, 1) == "pending_activation"
    assert _resolve_admin_activation_status(0, 0, 1) == "disabled"
    assert _resolve_admin_activation_status(0, 0, 0) == "none"


@pytest.mark.asyncio
async def test_create_tenant_atomic_and_returns_one_time_activation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证开通租户在同一事务内创建租户、待激活管理员和令牌哈希。"""
    repository = _FakeTenantRepository()
    session = _FakeSession(repository)
    service = TenantService(session, repository)
    request = _sample_create_request(
        admin={
            "username": "admin-tenant-d",
            "email": "admin-tenant-d@example.com",
        },
        activation_ttl_minutes=60,
    )

    with caplog.at_level(logging.INFO):
        result = await service.create_tenant(
            _platform_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-platform",
        )

    assert session.transaction_entered == 1
    assert session.rollback_count == 0
    assert len(repository.added_tenants) == 1
    assert repository.added_tenants[0].tenant_id == "tenant-d"
    assert repository.added_tenants[0].status == "active"
    assert len(repository.added_users) == 1
    user = repository.added_users[0]
    assert user.tenant_id == "tenant-d"
    assert user.role == "admin"
    assert user.status == "pending_activation"
    assert user.display_name == "admin-tenant-d"
    assert not verify_password("", user.password_hash)
    assert len(repository.added_tokens) == 1
    activation = repository.added_tokens[0]
    assert activation.token_hash == hash_activation_token(result.activation.activation_token)
    assert activation.token_hash != result.activation.activation_token
    assert activation.user_id == user.id
    assert activation.used_at is None
    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "tenant.created"
    assert audit_logs[0].tenant_id == "tenant-d"
    assert audit_logs[0].actor_username == "admin-platform"
    assert audit_logs[0].details == {
        "display_name": "Tenant D",
        "editions": ["cloud"],
        "admin_user_id": user.id,
        "admin_username": "admin-tenant-d",
    }
    assert result.tenant.tenant_id == "tenant-d"
    assert result.admin.id == user.id
    assert result.admin.status == "pending_activation"
    assert result.admin.role == "admin"
    assert result.activation.activation_token.startswith("act_")
    delta = result.activation.expires_at - datetime.now(UTC)
    assert timedelta(minutes=59) < delta <= timedelta(minutes=60)
    assert result.activation.activation_token not in caplog.text


@pytest.mark.asyncio
async def test_create_tenant_rejects_non_platform_and_conflicts() -> None:
    """验证非平台管理员、租户/成员冲突和并发唯一约束错误。"""
    repository = _FakeTenantRepository()
    session = _FakeSession(repository)
    service = TenantService(session, repository)
    request = _sample_create_request()

    with pytest.raises(TenantAdminForbiddenError):
        await service.create_tenant(
            _admin_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )
    assert session.transaction_entered == 0

    repository.tenant_exists_result = True
    with pytest.raises(TenantAlreadyExistsError):
        await service.create_tenant(
            _platform_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-platform",
        )
    assert session.rollback_count == 1

    repository.tenant_exists_result = False
    repository.member_exists_result = True
    with pytest.raises(MemberAlreadyExistsError):
        await service.create_tenant(
            _platform_scope(),
            request,
            operator_user_id=1,
            operator_username="admin-platform",
        )
    assert session.rollback_count == 2
    assert [obj for obj in session.added_objects if isinstance(obj, AuditLog)] == []

    username_error = IntegrityError(
        "INSERT INTO users",
        {},
        Exception('duplicate key value violates unique constraint "users_username_key"'),
    )
    assert isinstance(_map_integrity_error(username_error), MemberAlreadyExistsError)
    tenant_error = IntegrityError(
        "INSERT INTO tenants",
        {},
        Exception('duplicate key value violates unique constraint "tenants_pkey"'),
    )
    assert isinstance(_map_integrity_error(tenant_error), TenantAlreadyExistsError)


@pytest.mark.asyncio
async def test_update_tenant_status_rules_and_idempotency() -> None:
    """验证租户启停的权限、404、平台租户保护和幂等行为。"""
    repository = _FakeTenantRepository()
    session = _FakeSession(repository)
    service = TenantService(session, repository)
    tenant = _make_tenant("tenant-a", status="active")
    repository.tenants["tenant-a"] = tenant
    repository.member_counts["tenant-a"] = 3
    repository.admin_statuses["tenant-a"] = "pending_activation"

    with pytest.raises(TenantAdminForbiddenError):
        await service.update_tenant_status(
            _admin_scope(),
            "tenant-a",
            UpdateTenantRequest(status="disabled"),
            operator_user_id=1,
            operator_username="admin-tenant-a",
        )

    with pytest.raises(TenantNotFoundError):
        await service.update_tenant_status(
            _platform_scope(),
            "missing",
            UpdateTenantRequest(status="disabled"),
            operator_user_id=1,
            operator_username="admin-platform",
        )

    result = await service.update_tenant_status(
        _platform_scope(),
        "tenant-a",
        UpdateTenantRequest(status="disabled"),
        operator_user_id=1,
        operator_username="admin-platform",
    )
    assert repository.get_calls[-1] == ("tenant-a", True)
    assert tenant.status == "disabled"
    assert session.flush_count == 1
    assert session.refreshed == [tenant]
    assert result.status == "disabled"
    assert result.member_count == 3
    assert result.admin_activation_status == "pending_activation"
    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "tenant.status_updated"
    assert audit_logs[0].details == {"from_status": "active", "to_status": "disabled"}

    idempotent = await service.update_tenant_status(
        _platform_scope(),
        "tenant-a",
        UpdateTenantRequest(status="disabled"),
        operator_user_id=1,
        operator_username="admin-platform",
    )
    assert session.flush_count == 1
    assert idempotent.status == "disabled"
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 1

    enabled = await service.update_tenant_status(
        _platform_scope(),
        "tenant-a",
        UpdateTenantRequest(status="active"),
        operator_user_id=1,
        operator_username="admin-platform",
    )
    assert enabled.status == "active"
    assert session.flush_count == 2
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 2


@pytest.mark.asyncio
async def test_update_platform_tenant_cannot_be_disabled() -> None:
    """验证 platform 运营租户即使处于停用请求也返回 400。"""
    repository = _FakeTenantRepository()
    tenant = _make_tenant("platform", status="active")
    repository.tenants["platform"] = tenant
    repository.member_counts["platform"] = 1
    session = _FakeSession(repository)
    service = TenantService(session, repository)

    with pytest.raises(PlatformTenantCannotDisableError):
        await service.update_tenant_status(
            _platform_scope(),
            "platform",
            UpdateTenantRequest(status="disabled"),
            operator_user_id=1,
            operator_username="admin-platform",
        )
    assert tenant.status == "active"
    assert [obj for obj in session.added_objects if isinstance(obj, AuditLog)] == []


@pytest.mark.asyncio
async def test_activate_account_sets_password_and_consumes_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证激活成功后设置密码、启用账号、标记令牌已使用并签发 JWT。"""
    user = _make_pending_user()
    tenant = _make_tenant("tenant-d")
    tenant.editions = ["cloud"]
    activation = _make_activation(user)
    repository = _FakeAuthRepository(activation, user, tenant)
    session = _FakeSession()
    service = AuthService(session, repository)

    with caplog.at_level(logging.INFO):
        response = await service.activate(
            ActivateRequest(activation_token="act_valid_token", new_password=NEW_PASSWORD)
        )

    assert repository.activation_calls == [(hash_activation_token("act_valid_token"), True)]
    assert user.status == "active"
    assert verify_password(NEW_PASSWORD, user.password_hash)
    assert activation.used_at is not None
    audit_logs = [obj for obj in session.added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    assert audit_logs[0].action == "member.activated"
    assert audit_logs[0].tenant_id == "tenant-d"
    assert audit_logs[0].actor_user_id == user.id
    assert audit_logs[0].details == {
        "role": "admin",
        "from_status": "pending_activation",
        "to_status": "active",
    }
    assert response.user.id == user.id
    assert response.user.role == "admin"
    assert response.token_type == "Bearer"
    claims = decode_access_token_claims(response.access_token)
    assert claims.user_id == user.id
    assert "act_valid_token" not in caplog.text
    assert NEW_PASSWORD not in caplog.text

    # 已使用的令牌再次激活返回 401，且不会追加审计记录。
    with pytest.raises(InvalidActivationTokenError):
        await service.activate(
            ActivateRequest(activation_token="act_valid_token", new_password=NEW_PASSWORD)
        )
    assert len([obj for obj in session.added_objects if isinstance(obj, AuditLog)]) == 1


@pytest.mark.asyncio
async def test_activate_rejects_invalid_expired_and_disabled_cases() -> None:
    """验证激活令牌无效、过期、用户非待激活或租户停用时的错误码。"""
    user = _make_pending_user()
    tenant = _make_tenant("tenant-d")
    activation = _make_activation(user)
    repository = _FakeAuthRepository(activation, user, tenant)
    service = AuthService(_FakeSession(), repository)
    request = ActivateRequest(activation_token="act_valid_token", new_password=NEW_PASSWORD)

    with pytest.raises(InvalidActivationTokenError):
        await service.activate(
            ActivateRequest(activation_token="act_unknown", new_password=NEW_PASSWORD)
        )

    activation.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    with pytest.raises(InvalidActivationTokenError):
        await service.activate(request)

    activation.expires_at = datetime.now(UTC) + timedelta(minutes=5)
    activation.used_at = datetime.now(UTC)
    with pytest.raises(InvalidActivationTokenError):
        await service.activate(request)

    activation.used_at = None
    user.status = "active"
    with pytest.raises(InvalidActivationTokenError):
        await service.activate(request)

    user.status = "pending_activation"
    tenant.status = "disabled"
    with pytest.raises(ActivationForbiddenError):
        await service.activate(request)
    assert activation.used_at is None
    assert user.status == "pending_activation"


def _make_current_user(role: str = "platform_admin") -> CurrentUser:
    """构造路由测试使用的当前用户。"""
    return CurrentUser(
        user_id=1,
        username="admin-platform" if role == "platform_admin" else "admin-tenant-a",
        email="user@example.com",
        display_name="测试用户",
        avatar_key=None,
        tenant_id="platform" if role == "platform_admin" else "tenant-a",
        role=role,
        editions=("cloud", "self-host") if role == "platform_admin" else ("cloud",),
    )


class _FakeTenantRouteService:
    """记录租户路由调用并返回预设结果的替身。"""

    list_result: Any = None
    create_result: Any = None
    update_result: Any = None
    calls: list[dict[str, Any]] = []

    def __init__(self, session: Any) -> None:
        self.session = session

    async def list_tenants(self, scope: AccessScope, **kwargs: Any) -> Any:
        """记录列表调用并返回预设结果。"""
        self.__class__.calls.append({"method": "list", "scope": scope, **kwargs})
        return self.__class__.list_result

    async def create_tenant(self, scope: AccessScope, request: Any, **kwargs: Any) -> Any:
        """记录开通调用并返回预设结果。"""
        self.__class__.calls.append(
            {"method": "create", "scope": scope, "request": request, **kwargs}
        )
        return self.__class__.create_result

    async def update_tenant_status(
        self,
        scope: AccessScope,
        tenant_id: str,
        request: Any,
        **kwargs: Any,
    ) -> Any:
        """记录启停调用并返回预设结果。"""
        self.__class__.calls.append(
            {
                "method": "update",
                "scope": scope,
                "tenant_id": tenant_id,
                "request": request,
                **kwargs,
            }
        )
        return self.__class__.update_result


class _FakeAuthRouteService:
    """激活路由测试使用的认证服务替身。"""

    result: Any = None
    error: Exception | None = None
    calls: list[ActivateRequest] = []

    def __init__(self, session: Any) -> None:
        self.session = session

    async def activate(self, request: ActivateRequest) -> Any:
        """记录激活请求，按需抛出异常或返回预设认证信息。"""
        self.__class__.calls.append(request)
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.result


def _build_route_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    role: str = "platform_admin",
) -> TestClient:
    """挂载租户与认证路由并注入替身依赖。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(tenants_router)
    test_app.include_router(auth_router)

    async def fake_user() -> CurrentUser:
        """返回预设当前用户。"""
        return _make_current_user(role)

    async def fake_session() -> AsyncIterator[Any]:
        """返回空会话替身。"""
        yield SimpleNamespace()

    test_app.dependency_overrides[get_current_user] = fake_user
    test_app.dependency_overrides[get_session] = fake_session
    monkeypatch.setattr(tenants_router_module, "TenantService", _FakeTenantRouteService)
    monkeypatch.setattr(auth_router_module, "AuthService", _FakeAuthRouteService)
    return TestClient(test_app)


@pytest.fixture(autouse=True)
def _reset_route_fakes() -> None:
    """重置路由测试替身记录和默认返回。"""
    _FakeTenantRouteService.calls = []
    _FakeAuthRouteService.calls = []
    _FakeAuthRouteService.error = None


def test_tenant_routes_list_create_and_update(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证租户路由的查询参数、201 状态码和统一响应结构。"""
    tenant = TenantSummary(
        tenant_id="tenant-a",
        display_name="Tenant A",
        editions=["cloud"],
        status="active",
        member_count=3,
        admin_activation_status="active",
        created_at=datetime(2026, 12, 20, 8, 0, tzinfo=UTC),
        updated_at=datetime(2026, 12, 21, 8, 0, tzinfo=UTC),
    )
    _FakeTenantRouteService.list_result = PageResult[TenantSummary](
        items=[tenant],
        page=1,
        page_size=10,
        total=1,
    )
    _FakeTenantRouteService.create_result = CreateTenantResponse(
        tenant=TenantInfo(
            tenant_id="tenant-d",
            display_name="Tenant D",
            editions=["cloud"],
            status="active",
        ),
        admin={
            "id": 21,
            "username": "admin-tenant-d",
            "email": "admin-tenant-d@example.com",
        },
        activation={
            "activation_token": "act_once",
            "expires_at": datetime(2026, 12, 30, 8, 0, tzinfo=UTC),
        },
    )
    _FakeTenantRouteService.update_result = tenant.model_copy(update={"status": "disabled"})
    client = _build_route_client(monkeypatch)

    listed = client.get("/api/v1/admin/tenants?page=1&page_size=10&status=active&q=tenant")
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["code"] == "OK"
    assert payload["data"]["items"][0]["member_count"] == 3
    assert payload["data"]["items"][0]["admin_activation_status"] == "active"
    assert payload["data"]["items"][0]["created_at"].startswith("2026-12-20T08:00:00")
    assert _FakeTenantRouteService.calls[0]["status"] == "active"
    assert _FakeTenantRouteService.calls[0]["q"] == "tenant"

    created = client.post(
        "/api/v1/admin/tenants",
        json={
            "tenant_id": "tenant-d",
            "display_name": "Tenant D",
            "editions": ["cloud"],
            "admin": {
                "username": "admin-tenant-d",
                "email": "admin-tenant-d@example.com",
            },
        },
    )
    assert created.status_code == 201
    assert created.json()["data"]["activation"]["activation_token"] == "act_once"
    assert created.json()["data"]["admin"]["status"] == "pending_activation"
    assert _FakeTenantRouteService.calls[1]["request"].tenant_id == "tenant-d"
    assert _FakeTenantRouteService.calls[1]["operator_user_id"] == 1
    assert _FakeTenantRouteService.calls[1]["operator_username"] == "admin-platform"

    updated = client.patch(
        "/api/v1/admin/tenants/tenant-a",
        json={"status": "disabled"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["status"] == "disabled"
    assert _FakeTenantRouteService.calls[2]["tenant_id"] == "tenant-a"
    assert _FakeTenantRouteService.calls[2]["operator_username"] == "admin-platform"

    invalid = client.patch(
        "/api/v1/admin/tenants/tenant-a",
        json={"status": "disabled", "extra": True},
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"

    invalid_query = client.get("/api/v1/admin/tenants?status=unknown")
    assert invalid_query.status_code == 422
    assert invalid_query.json()["code"] == "VALIDATION_ERROR"

    invalid_filter = client.get("/api/v1/admin/tenants?q=" + "x" * 101)
    assert invalid_filter.status_code == 422


def test_activate_route_returns_auth_and_maps_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证激活路由成功返回认证信息、业务异常映射和请求校验。"""
    _FakeAuthRouteService.result = AuthResponse(
        access_token="jwt-token",
        expires_in=3600,
        user=UserInfo(
            id=21,
            username="admin-tenant-d",
            email="admin-tenant-d@example.com",
            display_name="Tenant D Admin",
            tenant_id="tenant-d",
            role="admin",
            editions=["cloud"],
        ),
    )
    client = _build_route_client(monkeypatch)

    response = client.post(
        "/api/v1/auth/activate",
        json={"activation_token": " act_valid_token ", "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 200
    assert response.json()["data"]["access_token"] == "jwt-token"
    assert _FakeAuthRouteService.calls[0].activation_token == "act_valid_token"

    _FakeAuthRouteService.error = InvalidActivationTokenError()
    invalid = client.post(
        "/api/v1/auth/activate",
        json={"activation_token": "act_expired", "new_password": NEW_PASSWORD},
    )
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "INVALID_ACTIVATION_TOKEN"

    _FakeAuthRouteService.error = ActivationForbiddenError()
    forbidden = client.post(
        "/api/v1/auth/activate",
        json={"activation_token": "act_disabled", "new_password": NEW_PASSWORD},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    _FakeAuthRouteService.error = None
    validation = client.post(
        "/api/v1/auth/activate",
        json={"activation_token": "", "new_password": "short"},
    )
    assert validation.status_code == 422
    assert validation.json()["code"] == "VALIDATION_ERROR"
    fields = {item["field"] for item in validation.json()["data"]["errors"]}
    assert "activation_token" in fields
    assert "new_password" in fields
