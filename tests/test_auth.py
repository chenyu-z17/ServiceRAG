from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.access import AccessScope
from app.core.config import clear_settings_cache, get_settings
from app.core.exception_handlers import register_exception_handlers
from app.core.exceptions import InvalidTokenError
from app.core.security import (
    create_access_token,
    decode_access_token,
    decode_access_token_claims,
    hash_password,
    verify_password,
)
from app.infra.database import get_session
from app.modules.auth import dependencies as auth_dependencies
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.exceptions import (
    InvalidCredentialsError,
    RegistrationUnavailableError,
    UnauthorizedError,
    UserAlreadyExistsError,
)
from app.modules.auth.models import RevokedToken, Tenant, User
from app.modules.auth.router import router as auth_router
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
)
from app.modules.auth.service import AuthService, CurrentUser
from app.rag.retriever import ParentChunkRetriever

# 测试用 JWT 密钥，长度满足配置校验要求。
TEST_JWT_SECRET = "unit-test-jwt-secret-must-be-at-least-32-chars"
# 演示密码测试数据。
TEST_PASSWORD = "correct-password-123"
# 修改密码测试使用的新密码。
TEST_NEW_PASSWORD = "new-hvqk-zxcv-482"
# 测试用户的固定主键。
TEST_USER_ID = 7


@pytest.fixture
def auth_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """为当前测试注入独立 JWT 密钥并清理配置缓存。

    参数:
        monkeypatch: pytest 环境变量修改工具。

    返回值:
        无（yield 后清理配置缓存）。
    """
    # 1. 覆盖 JWT 密钥并让 get_settings 使用测试配置。
    monkeypatch.setenv("AUTH__JWT_SECRET", TEST_JWT_SECRET)
    clear_settings_cache()
    # 2. 测试结束后清理缓存，避免影响其他测试。
    yield
    clear_settings_cache()


class _FakeTransaction:
    """认证服务单元测试使用的最小异步事务上下文。"""

    async def __aenter__(self) -> _FakeTransaction:
        """进入假事务。

        参数:
            无。

        返回值:
            当前假事务对象。
        """
        # 1. 假事务不操作数据库，直接返回自身。
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> bool:
        """退出假事务。

        参数:
            exc_type: 异常类型。
            exc: 异常实例。
            traceback: 异常堆栈。

        返回值:
            固定返回 False，表示不吞掉异常。
        """
        # 1. 让业务异常原样向上抛出。
        return False


class _FakeSession:
    """提供 AuthService 所需最小方法的会话替身。"""

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。

        参数:
            无。

        返回值:
            假事务对象。
        """
        # 1. 返回无数据库操作的事务替身。
        return _FakeTransaction()

    async def flush(self) -> None:
        """模拟数据库 flush。

        参数:
            无。

        返回值:
            无返回值。
        """
        # 1. 不连接数据库，无需执行实际刷新。
        return None


class _FakeRepository:
    """内存版认证仓储，供认证服务单元测试使用。"""

    def __init__(
        self,
        tenant: Tenant | None = None,
        user: User | None = None,
        *,
        exists: bool = False,
        email_taken: bool = False,
    ) -> None:
        """保存测试用户、租户和重复标记。

        参数:
            tenant: 可选的租户对象。
            user: 可选的用户对象。
            exists: 是否模拟用户名或邮箱已存在。
            email_taken: 是否模拟目标邮箱已被其他账号占用。

        返回值:
            无返回值。
        """
        # 1. 保存测试数据，并记录注册时新增的用户对象。
        self.tenant = tenant
        self.user = user
        self.exists = exists
        self.email_taken = email_taken
        self.added: list[User] = []
        self.email_checks: list[tuple[str, int]] = []
        self.revoked: set[str] = set()
        self.revoked_records: list[tuple[str, int, Any]] = []
        self.purge_count = 0

    async def get_tenant(self, tenant_id: str) -> Tenant | None:
        """按租户 ID 返回测试租户。

        参数:
            tenant_id: 查询的租户 ID。

        返回值:
            匹配的租户对象；不匹配或未设置时返回 None。
        """
        # 1. 仅当租户 ID 一致时返回测试租户。
        if self.tenant is not None and self.tenant.tenant_id == tenant_id:
            return self.tenant
        return None

    async def find_user_by_account(self, account: str) -> User | None:
        """按用户名或邮箱返回测试用户。

        参数:
            account: 已规范化的登录账号。

        返回值:
            匹配的用户对象；不匹配或未设置时返回 None。
        """
        # 1. 模拟仓储的用户名或邮箱匹配逻辑。
        if self.user is None:
            return None
        normalized = account.strip().lower()
        if normalized in (self.user.username, self.user.email):
            return self.user
        return None

    async def exists_by_username_or_email(self, username: str, email: str) -> bool:
        """返回是否模拟重复用户。

        参数:
            username: 待检查用户名。
            email: 待检查邮箱。

        返回值:
            模拟的重复检查结果。
        """
        # 1. 通过构造参数控制重复结果。
        return self.exists

    async def get_user_with_tenant(self, user_id: int) -> tuple[User, Tenant] | None:
        """按用户 ID 返回测试用户和租户。

        参数:
            user_id: 待查询的用户 ID。

        返回值:
            (User, Tenant) 元组；不匹配或未设置时返回 None。
        """
        # 1. 仅当用户和租户都存在且 ID 匹配时返回。
        if self.user is None or self.tenant is None or self.user.id != user_id:
            return None
        return self.user, self.tenant

    async def email_exists_for_other_user(self, email: str, exclude_user_id: int) -> bool:
        """模拟检查邮箱是否被其他账号占用。

        参数:
            email: 目标邮箱。
            exclude_user_id: 当前用户主键。

        返回值:
            按测试开关返回是否冲突。
        """
        # 1. 记录检查参数，便于断言只对变更邮箱执行冲突检查。
        self.email_checks.append((email, exclude_user_id))
        return self.email_taken

    async def is_token_revoked(self, jti: str) -> bool:
        """模拟查询令牌是否已撤销。

        参数:
            jti: 令牌唯一标识。

        返回值:
            是否存在于内存撤销集合。
        """
        # 1. 直接按内存集合判断。
        return jti in self.revoked

    async def purge_expired_revoked_tokens(self) -> None:
        """模拟清理已过期的撤销记录。

        参数:
            无。

        返回值:
            无返回值。
        """
        # 1. 只记录清理次数。
        self.purge_count += 1

    def add_revoked_token(self, *, jti: str, user_id: int, expires_at: Any) -> None:
        """模拟把令牌加入撤销黑名单。

        参数:
            jti: 令牌唯一标识。
            user_id: 用户主键。
            expires_at: 令牌过期时间。

        返回值:
            无返回值。
        """
        # 1. 记录 jti 和完整写入参数。
        self.revoked.add(jti)
        self.revoked_records.append((jti, user_id, expires_at))

    def add_user(self, user: User) -> None:
        """记录新用户并模拟数据库自增主键。

        参数:
            user: 待创建的用户对象。

        返回值:
            无返回值。
        """
        # 1. 模拟数据库分配自增主键并保存用户。
        if user.id is None:
            user.id = TEST_USER_ID
        self.added.append(user)


def _make_tenant(
    tenant_id: str = "tenant-a",
    editions: list[str] | None = None,
    status: str = "active",
) -> Tenant:
    """构造不依赖数据库的租户测试对象。

    参数:
        tenant_id: 租户 ID。
        editions: 租户可用版本；None 时使用 cloud。
        status: 租户状态。

    返回值:
        未持久化的 Tenant ORM 对象。
    """
    # 1. 显式填充 ORM 属性，避免依赖数据库默认值。
    return Tenant(
        tenant_id=tenant_id,
        display_name=tenant_id,
        editions=list(editions or ["cloud"]),
        status=status,
    )


def _make_user(
    tenant_id: str = "tenant-a",
    role: str = "agent",
    status: str = "active",
    password_hash: str | None = None,
    token_version: int = 0,
) -> User:
    """构造不依赖数据库的用户测试对象。

    参数:
        tenant_id: 所属租户 ID。
        role: 用户角色。
        status: 用户状态。
        password_hash: 密码哈希；None 时对测试密码做哈希。
        token_version: 用户当前令牌版本。

    返回值:
        未持久化的 User ORM 对象。
    """
    # 1. 显式填充 ORM 属性并返回测试用户。
    return User(
        id=TEST_USER_ID,
        tenant_id=tenant_id,
        username="agent-test",
        email="agent-test@example.com",
        password_hash=password_hash or hash_password(TEST_PASSWORD),
        token_version=token_version,
        display_name="Agent Test",
        role=role,
        status=status,
    )


def _build_auth_client() -> TestClient:
    """构造仅挂载认证路由的轻量 FastAPI 测试客户端。

    参数:
        无。

    返回值:
        用于认证接口测试的 TestClient。
    """
    # 1. 只挂载认证路由和统一异常处理器，不触发完整应用的 lifespan。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(auth_router)
    return TestClient(test_app)


class _FakeExecuteResult:
    """模拟个人资料服务查询使用的 SQLAlchemy Result。"""

    def __init__(self, row: Any = None) -> None:
        self._row = row

    def first(self) -> Any:
        """返回查询到的首行。

        参数:
            无。

        返回值:
            预设的结果行。
        """
        # 1. 直接返回测试注入的查询结果。
        return self._row

    def scalar_one_or_none(self) -> Any:
        """返回单个标量值或 None。

        参数:
            无。

        返回值:
            预设行首列或 None。
        """
        # 1. 元组行返回首列，其余原样返回。
        if self._row is None:
            return None
        if isinstance(self._row, tuple):
            return self._row[0]
        return self._row


class _ProfileSession(_FakeSession):
    """提供 AuthRepository 查询结果的个人资料接口会话替身。"""

    def __init__(self, user: User, tenant: Tenant, *, email_taken: bool = False) -> None:
        self.user = user
        self.tenant = tenant
        self.email_taken = email_taken
        self.statements: list[Any] = []

    async def execute(self, statement: Any) -> _FakeExecuteResult:
        """按查询类型返回用户租户联查结果或邮箱冲突结果。

        参数:
            statement: 待执行的 SQLAlchemy 查询语句。

        返回值:
            包装预设结果的假 Result 对象。
        """
        # 1. 记录语句，联查用户和租户时返回用户租户元组。
        self.statements.append(statement)
        if "JOIN tenants" in str(statement):
            return _FakeExecuteResult((self.user, self.tenant))
        # 2. 邮箱冲突检查按测试开关返回占位用户主键或空结果。
        return _FakeExecuteResult((999,) if self.email_taken else None)


def _make_current_user() -> CurrentUser:
    """构造与测试用户一致的当前登录上下文。

    参数:
        无。

    返回值:
        CurrentUser 实例。
    """
    # 1. 用户与租户身份来自服务端认证上下文。
    return CurrentUser(
        user_id=TEST_USER_ID,
        username="agent-test",
        email="agent-test@example.com",
        display_name="Agent Test",
        avatar_key=None,
        tenant_id="tenant-a",
        role="agent",
        editions=("cloud",),
    )


def _build_profile_client(
    *,
    current_user: CurrentUser | None = None,
    session: Any = None,
) -> TestClient:
    """构造可覆盖认证与数据库会话的个人资料测试客户端。

    参数:
        current_user: 预设当前登录用户；None 时使用真实认证依赖。
        session: 路由使用的数据库会话替身。

    返回值:
        用于个人资料接口测试的 TestClient。
    """
    # 1. 创建独立应用并覆盖请求级数据库会话，避免连接真实数据库。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(auth_router)

    async def fake_session() -> AsyncIterator[Any]:
        """产出预设的数据库会话替身。"""
        # 1. 401/422 场景不会进入业务逻辑，产出 None 即可。
        yield session

    test_app.dependency_overrides[get_session] = fake_session
    # 2. 需要时覆盖当前用户依赖，直接返回预设的认证上下文。
    if current_user is not None:

        async def fake_current_user() -> CurrentUser:
            """返回预设的当前登录用户。"""
            return current_user

        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


class _FakeSessionContext:
    """模拟 get_session_factory()() 返回的异步会话上下文。"""

    def __init__(self, session: Any) -> None:
        self._session = session

    async def __aenter__(self) -> Any:
        """进入假会话上下文。

        参数:
            无。

        返回值:
            测试注入的会话替身。
        """
        # 1. 返回共享会话，让依赖与路由观察到同一份撤销状态。
        return self._session

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> bool:
        """退出假会话上下文。

        参数:
            exc_type: 异常类型。
            exc: 异常实例。
            traceback: 异常堆栈。

        返回值:
            固定返回 False，不吞掉异常。
        """
        # 1. 让业务异常原样向上抛出。
        return False


class _FakeSessionFactory:
    """模拟 Session 工厂，供认证依赖使用同一会话替身。"""

    def __init__(self, session: Any) -> None:
        self._session = session

    def __call__(self) -> _FakeSessionContext:
        """创建会话上下文。

        参数:
            无。

        返回值:
            包装同一会话替身的上下文。
        """
        # 1. 每次调用都返回指向同一会话的异步上下文。
        return _FakeSessionContext(self._session)


class _LogoutSession(_FakeSession):
    """同时支持认证依赖查询与退出登录写入的会话替身。"""

    def __init__(self, user: User, tenant: Tenant) -> None:
        self.user = user
        self.tenant = tenant
        self.revoked: set[str] = set()
        self.added_tokens: list[RevokedToken] = []
        self.purge_count = 0
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> _FakeExecuteResult:
        """按查询类型返回撤销状态、清理结果或用户租户联查结果。

        参数:
            statement: 待执行的 SQLAlchemy 语句。

        返回值:
            包装预设结果的假 Result 对象。
        """
        # 1. 记录语句并按类型返回结果，避免测试连接真实数据库。
        sql = str(statement)
        self.statements.append(sql)
        if sql.lstrip().upper().startswith("DELETE"):
            self.purge_count += 1
            return _FakeExecuteResult()
        if "FROM revoked_tokens" in sql:
            params = statement.compile().params
            jti = next((value for value in params.values() if isinstance(value, str)), None)
            return _FakeExecuteResult(jti if jti in self.revoked else None)
        if "JOIN tenants" in sql:
            return _FakeExecuteResult((self.user, self.tenant))
        raise AssertionError(f"未预期的查询语句：{sql}")

    def add(self, obj: Any) -> None:
        """记录加入到会话的撤销令牌对象。

        参数:
            obj: 待写入会话的对象。

        返回值:
            无返回值。
        """
        # 1. 只处理撤销令牌并同步到内存集合。
        if isinstance(obj, RevokedToken):
            self.revoked.add(obj.jti)
            self.added_tokens.append(obj)


def _build_logout_client(
    session: _LogoutSession,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    """构造使用真实认证依赖和假数据库会话的退出登录测试客户端。

    参数:
        session: 共享给认证依赖与路由的会话替身。
        monkeypatch: pytest 属性替换工具。

    返回值:
        用于退出登录接口测试的 TestClient。
    """
    # 1. 替换认证依赖使用的 Session 工厂，让令牌撤销检查读写内存集合。
    monkeypatch.setattr(
        auth_dependencies,
        "get_session_factory",
        lambda: _FakeSessionFactory(session),
    )

    # 2. 创建应用并覆盖路由请求级会话依赖。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(auth_router)

    async def fake_session() -> AsyncIterator[Any]:
        """产出共享的会话替身。"""
        # 1. 退出登录业务与认证依赖共享同一份撤销状态。
        yield session

    test_app.dependency_overrides[get_session] = fake_session
    return TestClient(test_app)


def test_password_hash_roundtrip_and_invalid_hash() -> None:
    """验证密码哈希可校验、带随机盐且损坏哈希安全失败。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 相同密码两次哈希应不同，验证时均通过。
    first_hash = hash_password(TEST_PASSWORD)
    second_hash = hash_password(TEST_PASSWORD)
    assert first_hash != TEST_PASSWORD
    assert first_hash != second_hash
    assert verify_password(TEST_PASSWORD, first_hash)
    assert verify_password(TEST_PASSWORD, second_hash)

    # 2. 错误密码和损坏哈希均返回 False，不抛出异常。
    assert not verify_password("wrong-password", first_hash)
    assert not verify_password(TEST_PASSWORD, "not-a-valid-password-hash")


def test_access_token_roundtrip_contains_only_user_id(auth_env: None) -> None:
    """验证 JWT 可解析用户主键且不携带租户和角色。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 签发并解析令牌。
    token = create_access_token(42, 0)
    assert decode_access_token(token) == 42

    # 2. 解码载荷确认包含身份和版本标识，不信任客户端携带权限声明。
    settings = get_settings().auth
    claims = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        issuer="servicerag",
        audience="servicerag",
    )
    assert claims["sub"] == "42"
    assert claims["token_version"] == 0
    assert "role" not in claims
    assert "tenant_id" not in claims


def test_access_token_rejects_expired_invalid_and_bad_subject(auth_env: None) -> None:
    """验证过期、篡改、错误签名和非法 sub 的令牌都会被拒绝。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 构造过期令牌、错误密钥签名令牌和非法 sub 令牌。
    now = datetime.now(UTC)
    expired_token = jwt.encode(
        {
            "sub": "1",
            "jti": "expired-jti",
            "token_version": 0,
            "iat": now - timedelta(minutes=10),
            "exp": now - timedelta(seconds=1),
            "iss": "servicerag",
            "aud": "servicerag",
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    wrong_secret_token = jwt.encode(
        {
            "sub": "1",
            "jti": "wrong-secret-jti",
            "token_version": 0,
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "iss": "servicerag",
            "aud": "servicerag",
        },
        "another-secret-that-is-long-enough-for-testing",
        algorithm="HS256",
    )
    bad_subject_token = jwt.encode(
        {
            "sub": "admin",
            "jti": "bad-subject-jti",
            "token_version": 0,
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "iss": "servicerag",
            "aud": "servicerag",
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )

    # 2. 所有非法令牌统一抛出 InvalidTokenError。
    for token in (expired_token, wrong_secret_token, bad_subject_token, "not-a-jwt"):
        with pytest.raises(InvalidTokenError):
            decode_access_token(token)


def test_register_schema_rejects_role_and_tenant_injection() -> None:
    """验证公开注册请求禁止客户端指定角色和租户。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. role、tenant_id 或 tenantId 字段都会触发额外字段校验失败。
    base_payload = {
        "username": "new-user",
        "email": "new-user@example.com",
        "password": TEST_PASSWORD,
    }
    for injected in ({"role": "admin"}, {"tenant_id": "tenant-b"}, {"tenantId": "tenant-b"}):
        with pytest.raises(ValidationError):
            RegisterRequest(**base_payload, **injected)

    # 2. 用户名和邮箱会被规范化为小写，短密码会被拒绝。
    request = RegisterRequest(
        username="  New.User  ",
        email="  New.User@Example.COM  ",
        password=TEST_PASSWORD,
    )
    assert request.username == "new.user"
    assert request.email == "new.user@example.com"
    with pytest.raises(ValidationError):
        RegisterRequest(username="new-user", email="new-user@example.com", password="short")


def test_email_schemas_allow_254_chars_and_reject_longer() -> None:
    """验证注册、登录和资料修改的邮箱上限统一为 254 个字符。"""
    # 1. 构造 254 字符合法邮箱（64 位本地部分 + 63/63/61 位域名标签）。
    local = "a" * 64
    domain = ".".join(["b" * 63, "c" * 63, "d" * 61])
    email = f"{local}@{domain}"
    assert len(email) == 254

    register = RegisterRequest(username="max-email", email=email, password=TEST_PASSWORD)
    assert register.email == email
    assert LoginRequest(username=email, password=TEST_PASSWORD).username == email
    assert UpdateProfileRequest(email=email).email == email

    # 2. 超过 254 个字符的邮箱统一返回校验错误。
    too_long = f"{local}@{'.'.join(['b' * 63, 'c' * 63, 'd' * 62])}"
    assert len(too_long) == 255
    for build in (
        lambda: RegisterRequest(username="max-email", email=too_long, password=TEST_PASSWORD),
        lambda: LoginRequest(username=too_long, password=TEST_PASSWORD),
        lambda: UpdateProfileRequest(email=too_long),
    ):
        with pytest.raises(ValidationError):
            build()


async def test_register_forces_customer_role_in_default_tenant(auth_env: None) -> None:
    """验证公开注册固定创建默认租户的 customer 用户并签发令牌。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 使用内存仓储调用注册业务。
    tenant = _make_tenant()
    repository = _FakeRepository(tenant=tenant)
    service = AuthService(_FakeSession(), repository=repository)  # type: ignore[arg-type]
    request = RegisterRequest(
        username="New.User",
        email="New.User@Example.com",
        password=TEST_PASSWORD,
    )
    response = await service.register(request)

    # 2. 用户只能落在默认租户且角色固定为 customer，密码只存哈希。
    assert len(repository.added) == 1
    user = repository.added[0]
    assert user.tenant_id == "tenant-a"
    assert user.role == "customer"
    assert user.password_hash != request.password
    assert verify_password(request.password, user.password_hash)
    assert response.user.tenant_id == "tenant-a"
    assert response.user.role == "customer"
    assert response.user.editions == ["cloud"]
    assert user.token_version == 0
    assert decode_access_token(response.access_token) == user.id
    assert response.expires_in == get_settings().auth.access_token_expire_minutes * 60


async def test_register_rejects_duplicate_user_and_unavailable_tenant() -> None:
    """验证重复用户和不可用默认租户都会阻止注册。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 用户名或邮箱已存在时返回冲突异常。
    duplicate_service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=_make_tenant(), exists=True),  # type: ignore[arg-type]
    )
    request = RegisterRequest(
        username="new-user",
        email="new-user@example.com",
        password=TEST_PASSWORD,
    )
    with pytest.raises(UserAlreadyExistsError):
        await duplicate_service.register(request)

    # 2. 默认租户停用时返回注册不可用异常。
    disabled_service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=_make_tenant(status="disabled")),  # type: ignore[arg-type]
    )
    with pytest.raises(RegistrationUnavailableError):
        await disabled_service.register(request)


async def test_login_validates_password_and_returns_token(auth_env: None) -> None:
    """验证登录校验密码哈希、拒绝错误凭据并签发 JWT。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 正确凭据可登录，按邮箱查询并返回用户权限信息。
    repository = _FakeRepository(tenant=_make_tenant(), user=_make_user())
    service = AuthService(_FakeSession(), repository=repository)  # type: ignore[arg-type]
    response = await service.login(
        LoginRequest(username="AGENT-TEST@EXAMPLE.COM", password=TEST_PASSWORD)
    )
    assert response.user.role == "agent"
    assert response.user.tenant_id == "tenant-a"
    assert decode_access_token(response.access_token) == TEST_USER_ID
    assert decode_access_token_claims(response.access_token).token_version == 0

    # 2. 错误密码、未知账号、停用用户均返回统一认证失败。
    with pytest.raises(InvalidCredentialsError):
        await service.login(LoginRequest(username="agent-test", password="wrong-password"))

    unknown_service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=_make_tenant()),  # type: ignore[arg-type]
    )
    with pytest.raises(InvalidCredentialsError):
        await unknown_service.login(LoginRequest(username="nobody", password=TEST_PASSWORD))

    disabled_service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(  # type: ignore[arg-type]
            tenant=_make_tenant(),
            user=_make_user(status="disabled"),
        ),
    )
    with pytest.raises(InvalidCredentialsError):
        await disabled_service.login(LoginRequest(username="agent-test", password=TEST_PASSWORD))


def test_change_password_schema_validates_fields_and_rejects_extra_fields() -> None:
    """验证修改密码请求的长度规则、新旧密码相同校验和额外字段拒绝。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 合法请求保留原值，不做 trim 处理。
    request = ChangePasswordRequest(
        old_password=TEST_PASSWORD,
        new_password=TEST_NEW_PASSWORD,
    )
    assert request.old_password == TEST_PASSWORD
    assert request.new_password == TEST_NEW_PASSWORD

    # 2. 缺字段、空旧密码、长度越界、新旧相同和额外字段都触发校验失败。
    invalid_payloads: list[dict[str, Any]] = [
        {},
        {"old_password": TEST_PASSWORD},
        {"old_password": "", "new_password": TEST_NEW_PASSWORD},
        {"old_password": TEST_PASSWORD, "new_password": "short"},
        {"old_password": TEST_PASSWORD, "new_password": "x" * 129},
        {"old_password": TEST_PASSWORD, "new_password": TEST_PASSWORD},
        {
            "old_password": TEST_PASSWORD,
            "new_password": TEST_NEW_PASSWORD,
            "role": "admin",
        },
        {
            "old_password": TEST_PASSWORD,
            "new_password": TEST_NEW_PASSWORD,
            "tenant_id": "tenant-b",
        },
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            ChangePasswordRequest(**payload)

    # 3. 新旧密码相同的错误定位到 new_password 字段，供前端回填。
    with pytest.raises(ValidationError) as exc_info:
        ChangePasswordRequest(
            old_password=TEST_PASSWORD,
            new_password=TEST_PASSWORD,
        )
    error = exc_info.value.errors()[0]
    assert error["loc"] == ("new_password",)
    assert error["msg"] == "新密码不能与当前密码相同"


async def test_change_password_service_updates_hash_and_token_version(auth_env: None) -> None:
    """验证修改密码更新哈希、递增令牌版本，并使旧密码和旧版本令牌失效。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 修改密码后哈希变化、令牌版本递增。
    user = _make_user()
    original_hash = user.password_hash
    service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=_make_tenant(), user=user),  # type: ignore[arg-type]
    )
    await service.change_password(
        TEST_USER_ID,
        ChangePasswordRequest(
            old_password=TEST_PASSWORD,
            new_password=TEST_NEW_PASSWORD,
        ),
    )
    assert user.password_hash != original_hash
    assert verify_password(TEST_NEW_PASSWORD, user.password_hash)
    assert not verify_password(TEST_PASSWORD, user.password_hash)
    assert user.token_version == 1

    # 2. 旧密码无法登录，新密码登录签发包含新版本的 JWT。
    with pytest.raises(InvalidCredentialsError):
        await service.login(LoginRequest(username="agent-test", password=TEST_PASSWORD))
    login_response = await service.login(
        LoginRequest(username="agent-test", password=TEST_NEW_PASSWORD)
    )
    assert decode_access_token_claims(login_response.access_token).token_version == 1

    # 3. 旧版本令牌失效，新版本令牌可构建当前用户上下文。
    with pytest.raises(InvalidCredentialsError):
        await service.authenticate(TEST_USER_ID, 0)
    current_user = await service.authenticate(TEST_USER_ID, 1)
    assert current_user.user_id == TEST_USER_ID


async def test_change_password_service_rejects_wrong_old_and_unavailable_user(
    auth_env: None,
) -> None:
    """验证旧密码错误返回 401 且不改密码，用户或租户停用时拒绝修改。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 旧密码错误时返回 INVALID_CREDENTIALS，哈希和令牌版本保持不变。
    tenant = _make_tenant()
    user = _make_user()
    original_hash = user.password_hash
    service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=tenant, user=user),  # type: ignore[arg-type]
    )
    with pytest.raises(InvalidCredentialsError) as exc_info:
        await service.change_password(
            TEST_USER_ID,
            ChangePasswordRequest(
                old_password="wrong-old-password",
                new_password=TEST_NEW_PASSWORD,
            ),
        )
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "INVALID_CREDENTIALS"
    assert exc_info.value.message == "当前密码错误"
    assert user.password_hash == original_hash
    assert user.token_version == 0

    # 2. 用户不存在、用户停用或租户停用时返回 401 UNAUTHORIZED。
    unavailable_repositories = [
        _FakeRepository(tenant=tenant, user=None),
        _FakeRepository(tenant=tenant, user=_make_user(status="disabled")),
        _FakeRepository(tenant=_make_tenant(status="disabled"), user=_make_user()),
    ]
    for unavailable_repository in unavailable_repositories:
        unavailable_service = AuthService(
            _FakeSession(),  # type: ignore[arg-type]
            repository=unavailable_repository,  # type: ignore[arg-type]
        )
        with pytest.raises(UnauthorizedError) as unauthorized:
            await unavailable_service.change_password(
                TEST_USER_ID,
                ChangePasswordRequest(
                    old_password=TEST_PASSWORD,
                    new_password=TEST_NEW_PASSWORD,
                ),
            )
        assert unauthorized.value.status_code == 401
        assert unauthorized.value.code == "UNAUTHORIZED"


async def test_authenticate_builds_scope_from_database_records() -> None:
    """验证认证依赖回查数据库构造权限范围并拒绝停用租户。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 根据数据库中的用户和租户构造权限范围，不读取客户端参数。
    tenant = _make_tenant(tenant_id="tenant-b", editions=["self-host"])
    user = _make_user(tenant_id="tenant-b", role="agent")
    service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(tenant=tenant, user=user),  # type: ignore[arg-type]
    )
    current_user = await service.authenticate(TEST_USER_ID, 0)
    assert current_user.scope == AccessScope(
        tenant_id="tenant-b",
        role="agent",
        editions=("self-host",),
    )
    assert current_user.to_user_info().editions == ["self-host"]

    # 2. 令牌版本与用户当前版本不一致时拒绝访问。
    with pytest.raises(InvalidCredentialsError):
        await service.authenticate(TEST_USER_ID, 1)

    # 3. 租户停用后即使令牌有效也必须拒绝。
    disabled_service = AuthService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=_FakeRepository(  # type: ignore[arg-type]
            tenant=_make_tenant(status="disabled"),
            user=_make_user(),
        ),
    )
    with pytest.raises(InvalidCredentialsError):
        await disabled_service.authenticate(TEST_USER_ID, 0)


def test_me_requires_valid_bearer_token(auth_env: None) -> None:
    """验证未登录、错误认证方案和无效 JWT 访问 /me 返回 401。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 构造仅包含认证路由的测试客户端。
    client = _build_auth_client()

    # 2. 缺失 Authorization 头时返回统一格式的 401 并声明 Bearer 认证。
    missing = client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.headers.get("www-authenticate") == "Bearer"
    assert missing.json() == {
        "code": "UNAUTHORIZED",
        "message": "未登录或访问令牌缺失",
        "data": None,
    }

    # 3. 非 Bearer 方案和非法 JWT 同样返回统一格式的 401。
    wrong_scheme = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Basic abc"},
    )
    assert wrong_scheme.status_code == 401
    assert wrong_scheme.json()["code"] == "UNAUTHORIZED"
    invalid_token = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer " + "not-a-valid-jwt"},
    )
    assert invalid_token.status_code == 401
    assert invalid_token.json()["code"] == "UNAUTHORIZED"
    assert invalid_token.json()["data"] is None


def test_retriever_requires_server_constructed_scope() -> None:
    """验证检索器只接受服务端构造的 scope，不再暴露 tenant_id 和 role 入参。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 检查 retrieve 签名，scope 必须为仅关键字参数。
    parameters = inspect.signature(ParentChunkRetriever.retrieve).parameters
    assert "scope" in parameters
    assert parameters["scope"].kind is inspect.Parameter.KEYWORD_ONLY
    assert "tenant_id" not in parameters
    assert "role" not in parameters


def test_update_profile_schema_validates_fields_and_rejects_extra_fields() -> None:
    """验证个人资料修改请求的规范化、至少一项约束和权限字段拒绝。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 展示名称去除首尾空白，空字符串按清除处理，邮箱自动小写。
    request = UpdateProfileRequest(
        display_name="  林澈  ",
        email="  Agent@Test.Example.COM ",
    )
    assert request.display_name == "林澈"
    assert str(request.email) == "agent@test.example.com"
    cleared = UpdateProfileRequest(display_name="   ")
    assert cleared.display_name is None
    assert "display_name" in cleared.model_fields_set
    assert UpdateProfileRequest(display_name=None).display_name is None

    # 2. 空请求、非法字段类型、超长字段和权限字段注入都会触发校验失败。
    invalid_payloads: list[dict[str, Any]] = [
        {},
        {"email": None},
        {"display_name": 123},
        {"display_name": "x" * 101},
        {"email": "not-an-email"},
        {"username": "hacker"},
        {"role": "admin"},
        {"tenant_id": "tenant-b"},
        {"editions": ["cloud"]},
        {"avatar_url": "/api/v1/auth/me/avatar?v=x"},
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            UpdateProfileRequest(**payload)


async def test_update_profile_updates_display_name_and_email() -> None:
    """验证个人资料服务可更新展示名称、邮箱并支持清除展示名称。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 同时更新展示名称和邮箱，用户名和密码哈希保持不变。
    tenant = _make_tenant()
    user = _make_user()
    original_hash = user.password_hash
    repository = _FakeRepository(tenant=tenant, user=user)
    service = AuthService(_FakeSession(), repository=repository)  # type: ignore[arg-type]
    response = await service.update_profile(
        TEST_USER_ID,
        UpdateProfileRequest(display_name=" 林澈 ", email=" New.Agent@Example.COM "),
    )
    assert user.display_name == "林澈"
    assert user.email == "new.agent@example.com"
    assert user.username == "agent-test"
    assert user.password_hash == original_hash
    assert response.model_dump() == {
        "id": TEST_USER_ID,
        "username": "agent-test",
        "email": "new.agent@example.com",
        "display_name": "林澈",
        "avatar_url": None,
        "tenant_id": "tenant-a",
        "role": "agent",
        "editions": ["cloud"],
    }
    assert repository.email_checks == [("new.agent@example.com", TEST_USER_ID)]

    # 2. 仅清除展示名称时邮箱保持不变。
    cleared = await service.update_profile(
        TEST_USER_ID,
        UpdateProfileRequest(display_name=""),
    )
    assert user.display_name is None
    assert user.email == "new.agent@example.com"
    assert cleared.display_name is None
    assert cleared.email == "new.agent@example.com"

    # 3. 提交与当前相同的邮箱不触发冲突检查且更新成功。
    same_email = await service.update_profile(
        TEST_USER_ID,
        UpdateProfileRequest(email="new.agent@example.com"),
    )
    assert same_email.email == "new.agent@example.com"
    assert repository.email_checks == [("new.agent@example.com", TEST_USER_ID)]


async def test_update_profile_rejects_duplicate_email_and_unavailable_user() -> None:
    """验证邮箱冲突返回 409，用户或租户不可用时返回 401。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 邮箱被其他账号占用时拒绝修改且不泄漏其他账号信息。
    tenant = _make_tenant()
    user = _make_user()
    repository = _FakeRepository(tenant=tenant, user=user, email_taken=True)
    service = AuthService(_FakeSession(), repository=repository)  # type: ignore[arg-type]
    with pytest.raises(UserAlreadyExistsError) as exc_info:
        await service.update_profile(TEST_USER_ID, UpdateProfileRequest(email="taken@example.com"))
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "USER_ALREADY_EXISTS"
    assert "taken@example.com" not in exc_info.value.message
    assert user.email == "agent-test@example.com"

    # 2. 用户不存在、用户停用或租户停用时返回 401。
    unavailable_repositories = [
        _FakeRepository(tenant=tenant, user=None),
        _FakeRepository(tenant=tenant, user=_make_user(status="disabled")),
        _FakeRepository(tenant=_make_tenant(status="disabled"), user=_make_user()),
    ]
    for unavailable_repository in unavailable_repositories:
        unavailable_service = AuthService(
            _FakeSession(),  # type: ignore[arg-type]
            repository=unavailable_repository,  # type: ignore[arg-type]
        )
        with pytest.raises(UnauthorizedError) as unauthorized:
            await unavailable_service.update_profile(
                TEST_USER_ID,
                UpdateProfileRequest(display_name="新名字"),
            )
        assert unauthorized.value.status_code == 401
        assert unauthorized.value.code == "UNAUTHORIZED"


def test_patch_me_requires_bearer_token(auth_env: None) -> None:
    """验证未登录和无效令牌访问 PATCH /api/v1/auth/me 返回 401。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 使用真实认证依赖，缺失 Authorization 头返回统一 401。
    client = _build_profile_client()
    missing = client.patch("/api/v1/auth/me", json={"display_name": "新名字"})
    assert missing.status_code == 401
    assert missing.headers.get("www-authenticate") == "Bearer"
    assert missing.json() == {
        "code": "UNAUTHORIZED",
        "message": "未登录或访问令牌缺失",
        "data": None,
    }

    # 2. 非法 JWT 同样返回 401 且不进入业务逻辑。
    invalid_token = client.patch(
        "/api/v1/auth/me",
        json={"display_name": "新名字"},
        headers={"Authorization": "Bearer " + "not-a-valid-jwt"},
    )
    assert invalid_token.status_code == 401
    assert invalid_token.json()["code"] == "UNAUTHORIZED"


def test_patch_me_rejects_invalid_payload() -> None:
    """验证 PATCH /api/v1/auth/me 对非法字段和权限字段注入返回 422。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造测试客户端并提交空请求、非法字段和权限字段。
    session = _ProfileSession(_make_user(), _make_tenant())
    client = _build_profile_client(current_user=_make_current_user(), session=session)
    invalid_cases: list[tuple[dict[str, Any], str]] = [
        ({}, "request"),
        ({"role": "admin"}, "role"),
        ({"tenant_id": "tenant-b"}, "tenant_id"),
        ({"email": None}, "email"),
        ({"display_name": "x" * 101}, "display_name"),
        ({"email": "not-an-email"}, "email"),
    ]
    for payload, expected_field in invalid_cases:
        response = client.patch("/api/v1/auth/me", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert body["message"] == "请求参数校验失败"
        fields = [item["field"] for item in body["data"]["errors"]]
        assert expected_field in fields

    # 2. 参数校验失败时不会查询或修改数据库。
    assert session.statements == []


def test_patch_me_updates_current_user_profile() -> None:
    """验证 PATCH /api/v1/auth/me 返回更新后的统一 UserInfo 响应。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 通过路由更新展示名称和邮箱。
    user = _make_user()
    tenant = _make_tenant()
    session = _ProfileSession(user, tenant)
    client = _build_profile_client(current_user=_make_current_user(), session=session)
    response = client.patch(
        "/api/v1/auth/me",
        json={"display_name": " 林澈（售后一组） ", "email": " Agent.New@Example.COM "},
    )

    # 2. 响应字段与 UserInfo 契约一致，数据库中用户对象已更新。
    assert response.status_code == 200
    assert response.json() == {
        "code": "OK",
        "message": "success",
        "data": {
            "id": TEST_USER_ID,
            "username": "agent-test",
            "email": "agent.new@example.com",
            "display_name": "林澈（售后一组）",
            "avatar_url": None,
            "tenant_id": "tenant-a",
            "role": "agent",
            "editions": ["cloud"],
        },
    }
    assert user.display_name == "林澈（售后一组）"
    assert user.email == "agent.new@example.com"


def test_patch_me_returns_409_when_email_conflict() -> None:
    """验证修改为已被占用的邮箱返回 409 USER_ALREADY_EXISTS。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 模拟目标邮箱被其他账号占用并提交修改。
    user = _make_user()
    session = _ProfileSession(user, _make_tenant(), email_taken=True)
    client = _build_profile_client(current_user=_make_current_user(), session=session)
    response = client.patch("/api/v1/auth/me", json={"email": "taken@example.com"})

    # 2. 返回统一冲突响应且原邮箱保持不变。
    assert response.status_code == 409
    assert response.json() == {
        "code": "USER_ALREADY_EXISTS",
        "message": "邮箱已被其他账号使用",
        "data": None,
    }
    assert user.email == "agent-test@example.com"
    assert "taken@example.com" not in response.text


def test_change_password_requires_bearer_token(auth_env: None) -> None:
    """验证缺失 Authorization 头调用修改密码返回 401。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 携带格式正确的请求体但不携带令牌，应在认证依赖处被拒绝。
    client = _build_profile_client()
    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "old_password": TEST_PASSWORD,
            "new_password": TEST_NEW_PASSWORD,
        },
    )
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "未登录或访问令牌缺失",
        "data": None,
    }


def test_change_password_rejects_invalid_payload() -> None:
    """验证修改密码接口对非法字段和权限字段注入返回 422 且不访问数据库。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造测试客户端并提交缺少字段、长度非法、新旧相同与额外字段。
    session = _ProfileSession(_make_user(), _make_tenant())
    client = _build_profile_client(current_user=_make_current_user(), session=session)
    invalid_cases: list[tuple[dict[str, Any], str]] = [
        ({"new_password": TEST_NEW_PASSWORD}, "old_password"),
        (
            {"old_password": TEST_PASSWORD, "new_password": "short"},
            "new_password",
        ),
        (
            {
                "old_password": TEST_PASSWORD,
                "new_password": "x" * 129,
            },
            "new_password",
        ),
        (
            {
                "old_password": TEST_PASSWORD,
                "new_password": TEST_PASSWORD,
            },
            "new_password",
        ),
        (
            {
                "old_password": TEST_PASSWORD,
                "new_password": TEST_NEW_PASSWORD,
                "role": "admin",
            },
            "role",
        ),
    ]
    for payload, expected_field in invalid_cases:
        response = client.post("/api/v1/auth/change-password", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert body["message"] == "请求参数校验失败"
        fields = [item["field"] for item in body["data"]["errors"]]
        assert expected_field in fields

    # 2. 参数校验失败时不会查询或修改数据库。
    assert session.statements == []


def test_change_password_rejects_wrong_old_password(
    auth_env: None,
) -> None:
    """验证当前密码错误返回 401 INVALID_CREDENTIALS 且不修改密码。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 使用已认证上下文直接调用路由，旧密码错误时返回专用业务码。
    user = _make_user()
    original_hash = user.password_hash
    session = _ProfileSession(user, _make_tenant())
    client = _build_profile_client(current_user=_make_current_user(), session=session)
    response = client.post(
        "/api/v1/auth/change-password",
        json={
            "old_password": "wrong-old-password",
            "new_password": TEST_NEW_PASSWORD,
        },
    )
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json() == {
        "code": "INVALID_CREDENTIALS",
        "message": "当前密码错误",
        "data": None,
    }
    assert user.password_hash == original_hash
    assert user.token_version == 0
    assert TEST_PASSWORD not in response.text
    assert TEST_NEW_PASSWORD not in response.text


def test_change_password_endpoint_invalidates_existing_tokens(
    auth_env: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证修改密码成功返回 data:null，并使当前用户旧版本令牌全部失效。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。
        monkeypatch: pytest 属性替换工具。

    返回值:
        无返回值。
    """
    # 1. 使用真实认证依赖和内存会话，旧令牌修改前可访问受保护接口。
    user = _make_user()
    original_hash = user.password_hash
    session = _LogoutSession(user, _make_tenant())
    client = _build_logout_client(session, monkeypatch)
    old_token = create_access_token(TEST_USER_ID, 0)
    headers = {"Authorization": "Bearer " + old_token}
    before = client.get("/api/v1/auth/me", headers=headers)
    assert before.status_code == 200

    # 2. 修改密码成功返回统一空数据响应，并只记录脱敏字段。
    response = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "old_password": TEST_PASSWORD,
            "new_password": TEST_NEW_PASSWORD,
        },
    )
    assert response.status_code == 200
    assert response.json() == {"code": "OK", "message": "success", "data": None}
    assert user.password_hash != original_hash
    assert verify_password(TEST_NEW_PASSWORD, user.password_hash)
    assert not verify_password(TEST_PASSWORD, user.password_hash)
    assert user.token_version == 1
    assert TEST_PASSWORD not in response.text
    assert TEST_NEW_PASSWORD not in response.text

    # 3. 旧版本令牌访问受保护接口返回 401，新版本令牌可以继续访问。
    rejected = client.get("/api/v1/auth/me", headers=headers)
    assert rejected.status_code == 401
    assert rejected.headers.get("www-authenticate") == "Bearer"
    assert rejected.json()["code"] == "UNAUTHORIZED"
    new_token = create_access_token(TEST_USER_ID, user.token_version)
    accepted = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer " + new_token},
    )
    assert accepted.status_code == 200
    assert accepted.json()["data"]["username"] == "agent-test"


def test_access_token_claims_include_unique_jti(auth_env: None) -> None:
    """验证新签发令牌携带唯一 jti，缺少 jti 的手工令牌会被拒绝。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 同一用户的两次签发拥有不同 jti，并解析出用户主键、版本和过期时间。
    first = decode_access_token_claims(create_access_token(42, 0))
    second = decode_access_token_claims(create_access_token(42, 0))
    assert first.user_id == 42
    assert first.token_version == 0
    assert first.jti
    assert len(first.jti) <= 64
    assert first.jti != second.jti
    assert first.expires_at > datetime.now(UTC)

    # 2. 缺少 jti 或 token_version 的令牌视为无效令牌。
    now = datetime.now(UTC)
    base_payload = {
        "sub": "42",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": "servicerag",
        "aud": "servicerag",
    }
    invalid_payloads = [
        {**base_payload, "token_version": 0},
        {**base_payload, "jti": "no-version-jti"},
        {**base_payload, "jti": "negative-version-jti", "token_version": -1},
        {**base_payload, "jti": "boolean-version-jti", "token_version": True},
    ]
    for payload in invalid_payloads:
        token = jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")
        with pytest.raises(InvalidTokenError):
            decode_access_token_claims(token)


async def test_logout_service_revokes_token_and_purges_expired(auth_env: None) -> None:
    """验证退出登录服务写入当前 jti 并清理过期撤销记录。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 解析令牌声明并调用退出登录服务。
    claims = decode_access_token_claims(create_access_token(TEST_USER_ID, 0))
    repository = _FakeRepository(tenant=_make_tenant(), user=_make_user())
    service = AuthService(_FakeSession(), repository=repository)  # type: ignore[arg-type]
    await service.logout(claims)

    # 2. 当前令牌已被撤销，写入记录保留到令牌 exp，并执行过期记录清理。
    assert await service.is_token_revoked(claims.jti)
    assert repository.revoked_records == [(claims.jti, TEST_USER_ID, claims.expires_at)]
    assert repository.purge_count == 1


async def test_logout_service_maps_duplicate_insert_to_unauthorized(auth_env: None) -> None:
    """验证并发重复注销触发唯一约束冲突时返回 401 业务异常。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """

    class _ConflictSession(_FakeSession):
        """在 flush 时模拟 jti 主键冲突的会话替身。"""

        async def flush(self) -> None:
            """抛出数据库唯一约束冲突。"""
            # 1. 模拟并发注销写入同一 jti 时的数据库异常。
            raise IntegrityError("INSERT INTO revoked_tokens", {}, Exception("duplicate"))

    # 1. 正常通过依赖校验后的并发写入映射为 UnauthorizedError。
    claims = decode_access_token_claims(create_access_token(TEST_USER_ID, 0))
    repository = _FakeRepository(tenant=_make_tenant(), user=_make_user())
    service = AuthService(_ConflictSession(), repository=repository)  # type: ignore[arg-type]
    with pytest.raises(UnauthorizedError) as exc_info:
        await service.logout(claims)
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"


def test_logout_requires_valid_bearer_token(auth_env: None) -> None:
    """验证缺失、无效或过期令牌调用退出登录返回 401。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。

    返回值:
        无返回值。
    """
    # 1. 缺失 Authorization 头返回统一 401。
    client = _build_profile_client()
    missing = client.post("/api/v1/auth/logout")
    assert missing.status_code == 401
    assert missing.headers.get("www-authenticate") == "Bearer"
    assert missing.json() == {
        "code": "UNAUTHORIZED",
        "message": "未登录或访问令牌缺失",
        "data": None,
    }

    # 2. 非法 JWT 与过期 JWT 同样返回 401。
    invalid = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": "Bearer " + "not-a-valid-jwt"},
    )
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "UNAUTHORIZED"

    now = datetime.now(UTC)
    expired_token = jwt.encode(
        {
            "sub": str(TEST_USER_ID),
            "jti": "expired-token-jti",
            "token_version": 0,
            "iat": now - timedelta(minutes=10),
            "exp": now - timedelta(seconds=1),
            "iss": "servicerag",
            "aud": "servicerag",
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    expired = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": "Bearer " + expired_token},
    )
    assert expired.status_code == 401
    assert expired.json()["code"] == "UNAUTHORIZED"


def test_logout_endpoint_revokes_token_and_rejects_reuse(
    auth_env: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证退出登录后旧令牌在受保护接口返回 401，新登录令牌仍可用。

    参数:
        auth_env: 注入测试 JWT 密钥的夹具。
        monkeypatch: pytest 属性替换工具。

    返回值:
        无返回值。
    """
    # 1. 构造共享内存撤销状态的会话和测试客户端。
    session = _LogoutSession(_make_user(), _make_tenant())
    client = _build_logout_client(session, monkeypatch)
    token = create_access_token(TEST_USER_ID, 0)
    claims = decode_access_token_claims(token)
    headers = {"Authorization": "Bearer " + token}

    # 2. 首次退出登录返回统一成功响应，并写入当前令牌撤销记录。
    response = client.post("/api/v1/auth/logout", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"code": "OK", "message": "success", "data": None}
    assert claims.jti in session.revoked
    assert len(session.added_tokens) == 1
    assert session.added_tokens[0].user_id == TEST_USER_ID
    assert session.added_tokens[0].expires_at == claims.expires_at
    assert session.purge_count == 1
    assert token not in response.text
    assert claims.jti not in response.text

    # 3. 重复调用返回 401，且不会重复写入或清理。
    repeated = client.post("/api/v1/auth/logout", headers=headers)
    assert repeated.status_code == 401
    assert repeated.json()["code"] == "UNAUTHORIZED"
    assert len(session.added_tokens) == 1
    assert session.purge_count == 1

    # 4. 已撤销令牌访问其他受保护接口统一返回 401。
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 401
    assert me.headers.get("www-authenticate") == "Bearer"
    assert me.json()["code"] == "UNAUTHORIZED"

    # 5. 重新签发的新令牌可以正常访问受保护接口。
    new_token = create_access_token(TEST_USER_ID, 0)
    assert new_token != token
    new_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer " + new_token},
    )
    assert new_me.status_code == 200
    assert new_me.json()["code"] == "OK"
    assert new_me.json()["data"]["username"] == "agent-test"
