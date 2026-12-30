"""认证业务：注册、登录、身份认证和修改密码。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.config import get_settings
from app.core.security import (
    AccessTokenClaims,
    create_access_token,
    hash_activation_token,
    hash_password,
    verify_password,
)
from app.modules.audit.service import record_audit_log
from app.modules.auth.exceptions import (
    ActivationForbiddenError,
    InvalidActivationTokenError,
    InvalidCredentialsError,
    RegistrationUnavailableError,
    UnauthorizedError,
    UserAlreadyExistsError,
)
from app.modules.auth.models import Tenant, User
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    ActivateRequest,
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserInfo,
)

logger = logging.getLogger(__name__)

# 用户和租户的启用状态。
ACTIVE_STATUS = "active"
# 待激活用户状态：可凭一次性激活令牌设置密码，但不能直接登录。
PENDING_ACTIVATION_STATUS = "pending_activation"
# 公开注册只能创建最低权限的 customer 角色。
PUBLIC_REGISTER_ROLE = "customer"


def _build_avatar_url(avatar_key: str | None) -> str | None:
    """根据头像存储 key 生成受保护的头像读取地址。

    参数:
        avatar_key: 用户头像存储 key；未设置头像时为 None。

    返回值:
        带版本查询参数的头像接口地址；未设置头像时返回 None。
    """
    # 1. 头像通过带 Authorization 的接口读取，地址中只携带版本 key，不拼接 JWT。
    if not avatar_key:
        return None
    return f"/api/v1/auth/me/avatar?v={avatar_key}"


@dataclass(frozen=True, slots=True)
class CurrentUser:
    """认证后的当前用户与服务端权限上下文。"""

    user_id: int  # 用户主键
    username: str  # 登录用户名
    email: str  # 登录邮箱
    display_name: str | None  # 展示名称
    avatar_key: str | None  # 自定义头像存储 key
    tenant_id: str  # 所属租户 ID
    role: str  # 租户内角色
    editions: tuple[str, ...]  # 租户允许访问的产品版本

    @property
    def scope(self) -> AccessScope:
        """构造供 RAG 检索使用的服务端权限范围。

        参数:
            无。

        返回值:
            当前登录用户的 AccessScope。
        """
        # 1. 租户、角色和版本全部来自数据库记录，不读取客户端提交的同名字段。
        return AccessScope(tenant_id=self.tenant_id, role=self.role, editions=self.editions)

    def to_user_info(self) -> UserInfo:
        """把当前用户上下文转换为接口响应结构。

        参数:
            无。

        返回值:
            用户、租户、角色和版本信息。
        """
        # 1. 组装不包含密码哈希的公开用户信息。
        return UserInfo(
            id=self.user_id,
            username=self.username,
            email=self.email,
            display_name=self.display_name,
            avatar_url=_build_avatar_url(self.avatar_key),
            tenant_id=self.tenant_id,
            role=self.role,
            editions=list(self.editions),
        )


class AuthService:
    """注册、登录和 JWT 身份认证业务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: AuthRepository | None = None,
    ) -> None:
        # 1. 保存事务会话并创建默认仓储。
        self._session = session
        self._repository = repository or AuthRepository(session)

    async def register(self, request: RegisterRequest) -> AuthResponse:
        """在配置的默认租户内注册固定 customer 角色用户。

        参数:
            request: 已校验的公开注册请求，不包含 role 和 tenant_id。

        返回值:
            新用户的访问令牌、有效期和用户信息。

        异常:
            RegistrationUnavailableError: 默认注册租户不存在或已停用。
            UserAlreadyExistsError: 用户名或邮箱已被占用。
        """
        # 1. 读取服务端配置的固定注册租户，公开请求不能指定其他租户。
        tenant_id = get_settings().auth.default_tenant_id
        try:
            # 2. 在同一事务内完成租户校验、重复检查和用户创建。
            async with self._session.begin():
                tenant = await self._repository.get_tenant(tenant_id)
                if tenant is None or tenant.status != ACTIVE_STATUS:
                    raise RegistrationUnavailableError("默认租户尚未就绪，暂不可注册")

                exists = await self._repository.exists_by_username_or_email(
                    request.username,
                    str(request.email),
                )
                if exists:
                    raise UserAlreadyExistsError("用户名或邮箱已被注册")

                user = User(
                    tenant_id=tenant.tenant_id,
                    username=request.username,
                    email=str(request.email),
                    password_hash=hash_password(request.password),
                    token_version=0,
                    display_name=request.username,
                    role=PUBLIC_REGISTER_ROLE,
                    status=ACTIVE_STATUS,
                )
                self._repository.add_user(user)
                await self._session.flush()
                response = self._issue_response(user, tenant)
        except IntegrityError:
            # 3. 并发注册可能绕过存在性检查，由数据库唯一约束兜底。
            raise UserAlreadyExistsError("用户名或邮箱已被注册") from None

        # 4. 事务提交成功后记录注册事件，不记录明文密码和令牌。
        logger.info(
            "用户注册成功 user_id=%s username=%s tenant_id=%s role=%s",
            user.id,
            user.username,
            user.tenant_id,
            user.role,
        )
        return response

    async def login(self, request: LoginRequest) -> AuthResponse:
        """校验用户名或邮箱与密码并签发访问令牌。

        参数:
            request: 登录请求，username 字段可填用户名或邮箱。

        返回值:
            登录用户的访问令牌、有效期和用户信息。

        异常:
            InvalidCredentialsError: 账号不存在、密码错误或用户/租户已停用。
        """
        # 1. 按用户名或邮箱查找用户，不存在时与密码错误返回同一提示。
        user = await self._repository.find_user_by_account(request.username)
        if user is None:
            raise InvalidCredentialsError("用户名或密码错误")

        # 2. 校验 Argon2 密码哈希，明文密码不会写入数据库或日志。
        if not verify_password(request.password, user.password_hash):
            raise InvalidCredentialsError("用户名或密码错误")

        # 3. 用户和所属租户都必须处于 active 状态。
        tenant = await self._repository.get_tenant(user.tenant_id)
        if user.status != ACTIVE_STATUS or tenant is None or tenant.status != ACTIVE_STATUS:
            raise InvalidCredentialsError("用户名或密码错误")

        # 4. 签发只含用户主键的 JWT，并返回用户和租户信息。
        response = self._issue_response(user, tenant)
        logger.info(
            "用户登录成功 user_id=%s username=%s tenant_id=%s",
            user.id,
            user.username,
            user.tenant_id,
        )
        return response

    async def activate(self, request: ActivateRequest) -> AuthResponse:
        """使用一次性激活令牌设置密码、启用账号并签发访问令牌。

        参数:
            request: 包含激活令牌明文和新密码的激活请求。

        返回值:
            激活成功后的认证响应，与登录响应结构一致。

        异常:
            InvalidActivationTokenError: 令牌不存在、已使用、已过期或用户不是待激活状态。
            ActivationForbiddenError: 账号所属租户已停用。
        """
        # 1. 只保存令牌哈希，使用数据库当前时间附近的时间判断是否过期。
        token_hash = hash_activation_token(request.activation_token)
        now = datetime.now(UTC)
        async with self._session.begin():
            # 2. 加行锁读取激活令牌，保证同一令牌只能成功使用一次。
            activation = await self._repository.get_activation_token(token_hash, for_update=True)
            if activation is None or activation.used_at is not None or activation.expires_at <= now:
                raise InvalidActivationTokenError()

            # 3. 读取令牌对应用户和租户；用户必须仍为待激活状态。
            record = await self._repository.get_user_with_tenant(activation.user_id)
            if record is None:
                raise InvalidActivationTokenError()
            user, tenant = record
            if user.status != PENDING_ACTIVATION_STATUS:
                raise InvalidActivationTokenError()

            # 4. 租户停用时不允许激活，令牌保持未使用等待后续重新启用。
            if tenant.status != ACTIVE_STATUS:
                raise ActivationForbiddenError()

            # 5. 记录新密码哈希、启用用户并标记令牌已使用。
            user.password_hash = hash_password(request.new_password)
            user.status = ACTIVE_STATUS
            activation.used_at = now
            await self._session.flush()

            # 6. 在同一事务内记录激活审计，操作人为被激活用户本人。
            record_audit_log(
                self._session,
                tenant_id=user.tenant_id,
                actor_user_id=user.id,
                actor_username=user.username,
                actor_role=user.role,
                action="member.activated",
                target_type="member",
                target_id=str(user.id),
                details={
                    "role": user.role,
                    "from_status": PENDING_ACTIVATION_STATUS,
                    "to_status": ACTIVE_STATUS,
                },
            )
            response = self._issue_response(user, tenant)

        # 7. 事务提交成功后记录激活事件，不记录令牌、密码或哈希。
        logger.info(
            "用户激活成功 user_id=%s tenant_id=%s role=%s",
            user.id,
            user.tenant_id,
            user.role,
        )
        return response

    async def authenticate(self, user_id: int, token_version: int) -> CurrentUser:
        """根据 JWT 中的用户 ID 和令牌版本回查数据库并构造当前权限上下文。

        参数:
            user_id: 已通过签名校验的 JWT sub 用户 ID。
            token_version: JWT 中携带的令牌版本，需要与用户当前版本一致。

        返回值:
            包含租户、角色和可用版本的 CurrentUser。

        异常:
            InvalidCredentialsError: 用户或租户不存在、被停用、未配置版本或令牌版本失效。
        """
        # 1. 根据用户 ID 联表读取用户和所属租户，不复用 JWT 中的权限信息。
        record = await self._repository.get_user_with_tenant(user_id)
        if record is None:
            raise InvalidCredentialsError("登录状态无效")
        user, tenant = record

        # 2. 每次请求校验用户和租户状态，确认令牌版本有效并规范化产品版本。
        editions = tuple(
            dict.fromkeys(str(item).strip() for item in tenant.editions if str(item).strip())
        )
        if (
            user.status != ACTIVE_STATUS
            or tenant.status != ACTIVE_STATUS
            or not editions
            or user.token_version != token_version
        ):
            raise InvalidCredentialsError("登录状态无效")

        # 3. 返回服务端构造的权限上下文，供接口和 RAG 检索使用。
        return CurrentUser(
            user_id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            avatar_key=user.avatar_key,
            tenant_id=tenant.tenant_id,
            role=user.role,
            editions=editions,
        )

    async def is_token_revoked(self, jti: str) -> bool:
        """判断访问令牌是否已被退出登录撤销。

        参数:
            jti: JWT 中的令牌唯一标识。

        返回值:
            已撤销返回 True，否则返回 False。
        """
        # 1. 委托仓储按 jti 查询黑名单。
        return await self._repository.is_token_revoked(jti)

    async def logout(self, claims: AccessTokenClaims) -> None:
        """注销当前访问令牌并在同一事务内清理过期撤销记录。

        参数:
            claims: 已通过签名、有效期和未撤销校验的访问令牌声明。

        返回值:
            无返回值。

        异常:
            UnauthorizedError: 并发重复注销导致 jti 已存在时抛出。
        """
        try:
            # 1. 在同一事务内清理过期记录并写入当前令牌 jti，保留至令牌 exp。
            async with self._session.begin():
                await self._repository.purge_expired_revoked_tokens()
                self._repository.add_revoked_token(
                    jti=claims.jti,
                    user_id=claims.user_id,
                    expires_at=claims.expires_at,
                )
                await self._session.flush()
        except IntegrityError:
            # 2. 并发重复注销时主键冲突，按令牌已撤销返回 401。
            raise UnauthorizedError("访问令牌已注销，请重新登录") from None

        # 3. 事务提交成功后只记录用户主键，不记录 JWT 或 jti。
        logger.info("用户退出登录成功 user_id=%s", claims.user_id)

    async def change_password(
        self,
        user_id: int,
        request: ChangePasswordRequest,
    ) -> None:
        """校验当前密码并修改密码，同时递增令牌版本使全部旧令牌失效。

        参数:
            user_id: 当前登录用户主键，只来自服务端认证上下文。
            request: 已校验的修改密码请求。

        返回值:
            无返回值。

        异常:
            UnauthorizedError: 用户或租户记录不存在或已停用。
            InvalidCredentialsError: 当前密码错误。
        """
        # 1. 在同一事务内回查当前用户和租户，只允许启用状态账号修改密码。
        async with self._session.begin():
            record = await self._repository.get_user_with_tenant(user_id)
            if record is None:
                raise UnauthorizedError("登录状态已失效，请重新登录")
            user, tenant = record
            if user.status != ACTIVE_STATUS or tenant.status != ACTIVE_STATUS:
                raise UnauthorizedError("登录状态已失效，请重新登录")

            # 2. 校验当前密码，失败时返回 401 且不修改哈希或令牌版本。
            if not verify_password(request.old_password, user.password_hash):
                raise InvalidCredentialsError("当前密码错误")

            # 3. 写入新密码哈希并递增令牌版本，使该用户此前签发的所有 JWT 失效。
            user.password_hash = hash_password(request.new_password)
            user.token_version += 1
            await self._session.flush()

        # 4. 事务提交成功后只记录用户和租户主键，不记录密码、哈希或令牌。
        logger.info(
            "用户修改密码成功 user_id=%s tenant_id=%s",
            user.id,
            tenant.tenant_id,
        )

    async def update_profile(self, user_id: int, request: UpdateProfileRequest) -> UserInfo:
        """修改当前用户的展示名称或邮箱并返回更新后的用户信息。

        参数:
            user_id: 当前登录用户主键，只来自服务端认证上下文。
            request: 已校验的个人资料修改请求。

        返回值:
            更新后的用户、租户、角色、版本和头像信息。

        异常:
            UnauthorizedError: 用户或租户记录不存在或已停用。
            UserAlreadyExistsError: 目标邮箱已被其他账号占用。
        """
        try:
            # 1. 在同一事务内回查用户和租户，只修改当前登录用户自己的资料。
            async with self._session.begin():
                record = await self._repository.get_user_with_tenant(user_id)
                if record is None:
                    raise UnauthorizedError("登录状态已失效，请重新登录")
                user, tenant = record
                if user.status != ACTIVE_STATUS or tenant.status != ACTIVE_STATUS:
                    raise UnauthorizedError("登录状态已失效，请重新登录")

                # 2. 按请求中显式提交的字段更新展示名称和邮箱。
                fields = request.model_fields_set
                if "display_name" in fields:
                    user.display_name = request.display_name
                if "email" in fields:
                    email = str(request.email)
                    if email != user.email:
                        if await self._repository.email_exists_for_other_user(email, user.id):
                            raise UserAlreadyExistsError("邮箱已被其他账号使用")
                        user.email = email
                await self._session.flush()
                # 3. 复用 CurrentUser 的 UserInfo 转换，返回更新后的公开资料。
                user_info = CurrentUser(
                    user_id=user.id,
                    username=user.username,
                    email=user.email,
                    display_name=user.display_name,
                    avatar_key=user.avatar_key,
                    tenant_id=tenant.tenant_id,
                    role=user.role,
                    editions=tuple(tenant.editions),
                ).to_user_info()
        except IntegrityError:
            # 3. 并发修改可能绕过存在性检查，由数据库唯一约束兜底。
            raise UserAlreadyExistsError("邮箱已被其他账号使用") from None

        # 4. 事务提交成功后记录更新事件，不记录其他敏感信息。
        logger.info("用户资料已更新 user_id=%s tenant_id=%s", user.id, tenant.tenant_id)
        return user_info

    @staticmethod
    def _issue_response(user: User, tenant: Tenant) -> AuthResponse:
        """为已认证用户签发访问令牌并组装响应。

        参数:
            user: 已校验的 User ORM 对象。
            tenant: 用户所属的 Tenant ORM 对象。

        返回值:
            包含 JWT 和用户信息的认证响应。
        """
        # 1. 令牌绑定用户主键和当前令牌版本，租户和角色在每次请求时从数据库获取。
        settings = get_settings().auth
        access_token = create_access_token(user.id, user.token_version)

        # 2. 复用 CurrentUser.to_user_info 组装不包含密码哈希的用户信息。
        user_info = CurrentUser(
            user_id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            avatar_key=user.avatar_key,
            tenant_id=tenant.tenant_id,
            role=user.role,
            editions=tuple(tenant.editions),
        ).to_user_info()

        # 3. 返回令牌、类型、有效秒数和用户信息。
        return AuthResponse(
            access_token=access_token,
            token_type="Bearer",
            expires_in=settings.access_token_expire_minutes * 60,
            user=user_info,
        )
