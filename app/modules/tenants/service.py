"""平台租户管理业务：租户列表、原子开通与启用停用。"""

from __future__ import annotations

import logging
import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.schemas import PageResult
from app.core.security import hash_password
from app.modules.audit.service import record_audit_log
from app.modules.auth.activation import build_activation_token
from app.modules.auth.models import Tenant, User
from app.modules.members.exceptions import MemberAlreadyExistsError
from app.modules.tenants.exceptions import (
    PlatformTenantCannotDisableError,
    TenantAdminForbiddenError,
    TenantAlreadyExistsError,
    TenantNotFoundError,
)
from app.modules.tenants.repository import TenantRepository
from app.modules.tenants.schemas import (
    CreatedTenantAdmin,
    CreateTenantRequest,
    CreateTenantResponse,
    TenantAdminActivationStatus,
    TenantInfo,
    TenantStatus,
    TenantSummary,
    UpdateTenantRequest,
)

logger = logging.getLogger(__name__)

# 仅平台管理员可以访问租户管理接口。
PLATFORM_ADMIN_ROLE = "platform_admin"
# 平台运营租户固定 ID，不允许停用。
PLATFORM_TENANT_ID = "platform"
# 新建租户初始为启用状态。
ACTIVE_STATUS = "active"
# 新建管理员初始为待激活状态。
PENDING_ACTIVATION_STATUS = "pending_activation"


def _build_tenant_summary(
    tenant: Tenant,
    member_count: int,
    admin_activation_status: TenantAdminActivationStatus,
) -> TenantSummary:
    """复用 TenantInfo 字段组装租户列表项。

    参数:
        tenant: 租户 ORM 对象。
        member_count: 租户成员总数。
        admin_activation_status: 租户管理员激活状态。

    返回值:
        包含基础信息、成员数、管理员激活状态和时间的 TenantSummary。
    """
    # 1. 复用 TenantInfo 校验和序列化基础字段，再补充成员数、管理员状态和时间。
    base = TenantInfo.model_validate(tenant)
    return TenantSummary(
        **base.model_dump(),
        member_count=member_count,
        admin_activation_status=admin_activation_status,
        created_at=tenant.created_at,
        updated_at=tenant.updated_at,
    )


def _map_integrity_error(
    exc: IntegrityError,
) -> TenantAlreadyExistsError | MemberAlreadyExistsError:
    """把数据库唯一约束冲突映射为对应业务异常。

    参数:
        exc: SQLAlchemy IntegrityError 异常。

    返回值:
        租户冲突或成员冲突异常，由调用方抛出。
    """
    # 1. 优先读取 asyncpg 约束名，再拼接异常文本兜底判断。
    orig = exc.orig
    cause = getattr(orig, "__cause__", None)
    constraint = getattr(cause, "constraint_name", None) or getattr(orig, "constraint_name", "")
    text = f"{constraint} {orig}".lower()
    # 2. 用户名或邮箱唯一约束映射为成员冲突，其余租户主键冲突映射为租户冲突。
    if "username" in text or "email" in text or "users" in text:
        return MemberAlreadyExistsError()
    return TenantAlreadyExistsError()


class TenantService:
    """平台租户管理业务服务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: TenantRepository | None = None,
    ) -> None:
        self._session = session
        self._repository = repository or TenantRepository(session)

    def _require_platform_admin(self, scope: AccessScope) -> None:
        """校验当前服务端身份是平台管理员。

        参数:
            scope: 服务端构造的当前请求权限范围。

        返回值:
            无返回值。

        异常:
            TenantAdminForbiddenError: 当前角色不是 platform_admin。
        """
        # 1. 角色只取服务端 AccessScope，不接受客户端提交。
        if scope.role != PLATFORM_ADMIN_ROLE:
            raise TenantAdminForbiddenError()

    async def list_tenants(
        self,
        scope: AccessScope,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TenantStatus | None = None,
        q: str | None = None,
    ) -> PageResult[TenantSummary]:
        """分页返回全部租户及成员数。

        参数:
            scope: 服务端构造的当前请求权限范围。
            page: 页码，从 1 开始。
            page_size: 每页条数。
            status: 可选的租户状态筛选。
            q: 可选的租户 ID 或展示名称关键字。

        返回值:
            统一分页结构，列表项包含成员数与状态。

        异常:
            TenantAdminForbiddenError: 非平台管理员调用。
        """
        # 1. 仅平台管理员可查看租户列表。
        self._require_platform_admin(scope)

        # 2. 通过仓储分页查询，并复用 TenantInfo 组装每项摘要。
        rows, total = await self._repository.list_tenants(
            page=page,
            page_size=page_size,
            status=status,
            q=q,
        )
        items = [
            _build_tenant_summary(tenant, member_count, admin_activation_status)
            for tenant, member_count, admin_activation_status in rows
        ]

        # 3. 返回统一分页结构。
        return PageResult[TenantSummary](
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )

    async def create_tenant(
        self,
        scope: AccessScope,
        request: CreateTenantRequest,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> CreateTenantResponse:
        """在同一事务内开通租户、创建首个待激活管理员并生成一次性激活令牌。

        参数:
            scope: 服务端构造的当前请求权限范围。
            request: 已校验的开通租户请求。
            operator_user_id: 当前登录平台管理员主键。
            operator_username: 当前登录平台管理员用户名。

        返回值:
            租户信息、管理员摘要和一次性激活令牌。

        异常:
            TenantAdminForbiddenError: 非平台管理员调用。
            TenantAlreadyExistsError: 租户 ID 已存在。
            MemberAlreadyExistsError: 管理员用户名或邮箱已存在。
        """
        # 1. 仅平台管理员可开通租户。
        self._require_platform_admin(scope)

        # 2. 在同一事务内检查冲突并创建租户、管理员和激活令牌。
        try:
            async with self._session.begin():
                if await self._repository.tenant_exists(request.tenant_id):
                    raise TenantAlreadyExistsError()
                if await self._repository.member_exists(
                    request.admin.username,
                    str(request.admin.email),
                ):
                    raise MemberAlreadyExistsError()

                tenant = Tenant(
                    tenant_id=request.tenant_id,
                    display_name=request.display_name,
                    editions=list(request.editions),
                    status=ACTIVE_STATUS,
                )
                self._repository.add_tenant(tenant)
                await self._session.flush()

                # 3. 使用不可恢复的随机密码哈希占位，待激活用户只能通过激活令牌设置密码。
                user = User(
                    tenant_id=tenant.tenant_id,
                    username=request.admin.username,
                    email=str(request.admin.email),
                    password_hash=hash_password(secrets.token_urlsafe(32)),
                    token_version=0,
                    display_name=request.admin.display_name or request.admin.username,
                    role="admin",
                    status=PENDING_ACTIVATION_STATUS,
                )
                self._repository.add_user(user)
                await self._session.flush()

                activation_record, activation_info = build_activation_token(
                    user.id,
                    request.activation_ttl_minutes,
                )
                self._repository.add_activation_token(activation_record)
                await self._session.flush()

                # 4. 在同一事务内记录开通审计，只保存非敏感字段。
                record_audit_log(
                    self._session,
                    tenant_id=tenant.tenant_id,
                    actor_user_id=operator_user_id,
                    actor_username=operator_username,
                    actor_role=scope.role,
                    action="tenant.created",
                    target_type="tenant",
                    target_id=tenant.tenant_id,
                    details={
                        "display_name": tenant.display_name,
                        "editions": list(tenant.editions),
                        "admin_user_id": user.id,
                        "admin_username": user.username,
                    },
                )
        except IntegrityError as exc:
            # 4. 并发场景由数据库唯一约束兜底，按冲突类型返回对应 409。
            raise _map_integrity_error(exc) from None

        # 5. 事务提交成功后记录开通事件，不记录激活令牌、密码或哈希。
        logger.info(
            "租户开通成功 tenant_id=%s admin_user_id=%s",
            tenant.tenant_id,
            user.id,
        )
        return CreateTenantResponse(
            tenant=TenantInfo.model_validate(tenant),
            admin=CreatedTenantAdmin(
                id=user.id,
                username=user.username,
                email=user.email,
            ),
            activation=activation_info,
        )

    async def update_tenant_status(
        self,
        scope: AccessScope,
        tenant_id: str,
        request: UpdateTenantRequest,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> TenantSummary:
        """启用或停用指定租户，状态一致时幂等返回当前租户。

        参数:
            scope: 服务端构造的当前请求权限范围。
            tenant_id: 目标租户 ID。
            request: 目标状态请求。
            operator_user_id: 当前登录平台管理员主键。
            operator_username: 当前登录平台管理员用户名。

        返回值:
            更新后的租户摘要（含成员数）。

        异常:
            TenantAdminForbiddenError: 非平台管理员调用。
            TenantNotFoundError: 租户不存在。
            PlatformTenantCannotDisableError: 尝试停用 platform 运营租户。
        """
        # 1. 仅平台管理员可变更租户状态。
        self._require_platform_admin(scope)

        # 2. 在事务内锁定租户并校验平台运营租户保护规则。
        async with self._session.begin():
            tenant = await self._repository.get_tenant(tenant_id, for_update=True)
            if tenant is None:
                raise TenantNotFoundError()
            if tenant.tenant_id == PLATFORM_TENANT_ID and request.status == "disabled":
                raise PlatformTenantCannotDisableError()

            # 3. 仅状态变化时写入并刷新 updated_at，同时在同一事务内记录审计。
            previous_status = tenant.status
            if tenant.status != request.status:
                tenant.status = request.status
                await self._session.flush()
                await self._session.refresh(tenant)
                record_audit_log(
                    self._session,
                    tenant_id=tenant.tenant_id,
                    actor_user_id=operator_user_id,
                    actor_username=operator_username,
                    actor_role=scope.role,
                    action="tenant.status_updated",
                    target_type="tenant",
                    target_id=tenant.tenant_id,
                    details={
                        "from_status": previous_status,
                        "to_status": tenant.status,
                    },
                )
            member_count = await self._repository.count_members(tenant.tenant_id)
            admin_activation_status = await self._repository.get_admin_activation_status(
                tenant.tenant_id
            )

        # 4. 事务提交后记录状态变更事件。
        logger.info(
            "租户状态已更新 tenant_id=%s status=%s operator_tenant_id=%s",
            tenant.tenant_id,
            tenant.status,
            scope.tenant_id,
        )
        return _build_tenant_summary(tenant, member_count, admin_activation_status)
