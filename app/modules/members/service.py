"""租户成员管理业务：成员列表、创建、调整与重发激活令牌。"""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.schemas import PageResult
from app.core.security import hash_password
from app.modules.audit.service import record_audit_log
from app.modules.auth.activation import ACTIVATION_TOKEN_TTL_MINUTES, build_activation_token
from app.modules.auth.models import User
from app.modules.auth.schemas import ActivationInfo
from app.modules.members.exceptions import (
    LastAdminProtectedError,
    MemberAdminForbiddenError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    MemberNotPendingActivationError,
    MemberOperationBadRequestError,
)
from app.modules.members.repository import MemberRepository
from app.modules.members.schemas import (
    CreateMemberRequest,
    CreateMemberResponse,
    MemberInfo,
    MemberRole,
    MemberStatusFilter,
    UpdateMemberRequest,
)

logger = logging.getLogger(__name__)

# 成员启用状态。
ACTIVE_STATUS = "active"
# 新建成员初始为待激活状态。
PENDING_ACTIVATION_STATUS = "pending_activation"
# 仅租户管理员可以访问成员管理接口。
TENANT_ADMIN_ROLE = "admin"


class MemberService:
    """租户管理员管理当前租户成员的业务服务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: MemberRepository | None = None,
    ) -> None:
        self._session = session
        self._repository = repository or MemberRepository(session)

    def _require_tenant_admin(self, scope: AccessScope) -> None:
        """校验当前服务端身份是租户管理员。

        参数:
            scope: 服务端构造的当前请求权限范围。

        返回值:
            无返回值。

        异常:
            MemberAdminForbiddenError: 当前角色不是租户 admin。
        """
        # 1. 成员管理只允许租户 admin，platform_admin 也不能调用。
        if scope.role != TENANT_ADMIN_ROLE:
            raise MemberAdminForbiddenError()

    async def list_members(
        self,
        scope: AccessScope,
        *,
        page: int = 1,
        page_size: int = 20,
        role: MemberRole | None = None,
        status: MemberStatusFilter | None = None,
    ) -> PageResult[MemberInfo]:
        """分页返回当前租户成员列表。

        参数:
            scope: 服务端构造的当前请求权限范围。
            page: 页码，从 1 开始。
            page_size: 每页条数。
            role: 可选的成员角色筛选。
            status: 可选的成员状态筛选。

        返回值:
            统一分页结构，列表项不包含密码哈希和激活令牌。

        异常:
            MemberAdminForbiddenError: 非租户管理员调用。
        """
        # 1. 仅租户管理员可查看当前租户成员。
        self._require_tenant_admin(scope)

        # 2. 租户 ID 只取服务端登录态，按角色和状态筛选分页查询。
        users, total = await self._repository.list_members(
            scope.tenant_id,
            page=page,
            page_size=page_size,
            role=role,
            status=status,
        )
        items = [MemberInfo.model_validate(user) for user in users]

        # 3. 返回统一分页结构。
        return PageResult[MemberInfo](
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )

    async def create_member(
        self,
        scope: AccessScope,
        request: CreateMemberRequest,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> CreateMemberResponse:
        """在当前租户内创建待激活成员并生成一次性激活令牌。

        参数:
            scope: 服务端构造的当前请求权限范围。
            request: 已校验的创建成员请求。
            operator_user_id: 当前登录租户管理员主键。
            operator_username: 当前登录租户管理员用户名。

        返回值:
            新成员公开信息和一次性激活令牌。

        异常:
            MemberAdminForbiddenError: 非租户管理员调用。
            MemberAlreadyExistsError: 用户名或邮箱已存在。
        """
        # 1. 仅租户管理员可创建成员，租户 ID 只取服务端登录态。
        self._require_tenant_admin(scope)

        # 2. 在同一事务内检查全局唯一冲突并创建待激活成员和激活令牌。
        try:
            async with self._session.begin():
                if await self._repository.member_exists(
                    request.username,
                    str(request.email),
                ):
                    raise MemberAlreadyExistsError("用户名或邮箱已存在")

                member = User(
                    tenant_id=scope.tenant_id,
                    username=request.username,
                    email=str(request.email),
                    password_hash=hash_password(secrets.token_urlsafe(32)),
                    token_version=0,
                    display_name=request.display_name or request.username,
                    role=request.role,
                    status=PENDING_ACTIVATION_STATUS,
                )
                self._repository.add_user(member)
                await self._session.flush()

                activation_record, activation_info = build_activation_token(
                    member.id,
                    ACTIVATION_TOKEN_TTL_MINUTES,
                )
                self._repository.add_activation_token(activation_record)
                await self._session.flush()

                # 4. 在同一事务内记录创建成员审计，不保存激活令牌或密码。
                record_audit_log(
                    self._session,
                    tenant_id=scope.tenant_id,
                    actor_user_id=operator_user_id,
                    actor_username=operator_username,
                    actor_role=scope.role,
                    action="member.created",
                    target_type="member",
                    target_id=str(member.id),
                    details={
                        "username": member.username,
                        "role": member.role,
                    },
                )
        except IntegrityError as exc:
            # 3. 并发创建由用户名/邮箱唯一约束兜底，统一返回成员冲突。
            raise MemberAlreadyExistsError("用户名或邮箱已存在") from exc

        # 4. 事务提交成功后记录创建事件，不记录激活令牌、密码或哈希。
        logger.info(
            "租户成员创建成功 tenant_id=%s user_id=%s role=%s",
            scope.tenant_id,
            member.id,
            member.role,
        )
        return CreateMemberResponse(
            member=MemberInfo.model_validate(member),
            activation=activation_info,
        )

    async def update_member(
        self,
        scope: AccessScope,
        user_id: int,
        request: UpdateMemberRequest,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> MemberInfo:
        """调整当前租户成员的角色或状态。

        参数:
            scope: 服务端构造的当前请求权限范围。
            user_id: 目标成员主键。
            request: 目标角色或状态请求。
            operator_user_id: 当前登录管理员主键，用于禁止停用自己。
            operator_username: 当前登录管理员用户名。

        返回值:
            更新后的成员公开信息。

        异常:
            MemberAdminForbiddenError: 非租户管理员调用。
            MemberNotFoundError: 成员不存在或不属于当前租户。
            MemberOperationBadRequestError: 待激活成员改状态或停用自己。
            LastAdminProtectedError: 停用或降级最后一个有效管理员。
        """
        # 1. 仅租户管理员可调整成员，目标成员必须属于当前租户。
        self._require_tenant_admin(scope)
        async with self._session.begin():
            target = await self._repository.get_member(
                scope.tenant_id,
                user_id,
                for_update=True,
            )
            if target is None:
                raise MemberNotFoundError()

            # 2. 待激活成员只能调整角色，不能直接改为 active/disabled。
            if request.status is not None and target.status == PENDING_ACTIVATION_STATUS:
                raise MemberOperationBadRequestError("待激活成员不能直接调整状态，请重发激活令牌")

            # 3. 禁止管理员停用自己，避免当前会话立即失效。
            if request.status == "disabled" and target.id == operator_user_id:
                raise MemberOperationBadRequestError("不能停用当前登录账号")

            # 4. 停用或降级最后一个有效管理员时返回 409 保护。
            removing_active_admin = (
                target.role == "admin"
                and target.status == ACTIVE_STATUS
                and (
                    (request.role is not None and request.role != "admin")
                    or request.status == "disabled"
                )
            )
            if removing_active_admin:
                active_admins = await self._repository.count_active_admins(scope.tenant_id)
                if active_admins <= 1:
                    raise LastAdminProtectedError()

            # 5. 应用角色和状态变更，仅在字段实际变化时记录审计。
            previous_role = target.role
            previous_status = target.status
            if request.role is not None:
                target.role = request.role
            if request.status is not None:
                target.status = request.status
            await self._session.flush()
            if target.role != previous_role or target.status != previous_status:
                record_audit_log(
                    self._session,
                    tenant_id=scope.tenant_id,
                    actor_user_id=operator_user_id,
                    actor_username=operator_username,
                    actor_role=scope.role,
                    action="member.updated",
                    target_type="member",
                    target_id=str(target.id),
                    details={
                        "role_from": previous_role,
                        "role_to": target.role,
                        "status_from": previous_status,
                        "status_to": target.status,
                    },
                )

        # 6. 事务提交成功后记录变更事件，不记录敏感字段。
        logger.info(
            "租户成员已更新 tenant_id=%s user_id=%s role=%s status=%s operator_user_id=%s",
            scope.tenant_id,
            target.id,
            target.role,
            target.status,
            operator_user_id,
        )
        return MemberInfo.model_validate(target)

    async def resend_activation(
        self,
        scope: AccessScope,
        user_id: int,
        *,
        operator_user_id: int,
        operator_username: str,
    ) -> ActivationInfo:
        """为当前租户待激活成员重新生成一次性激活令牌。

        参数:
            scope: 服务端构造的当前请求权限范围。
            user_id: 目标成员主键。
            operator_user_id: 当前登录租户管理员主键。
            operator_username: 当前登录租户管理员用户名。

        返回值:
            新的一次性激活令牌信息。

        异常:
            MemberAdminForbiddenError: 非租户管理员调用。
            MemberNotFoundError: 成员不存在或不属于当前租户。
            MemberNotPendingActivationError: 成员不是待激活状态。
        """
        # 1. 仅租户管理员可重发激活令牌。
        self._require_tenant_admin(scope)

        # 2. 在事务内锁定待激活成员，使旧未使用令牌失效并写入新令牌。
        async with self._session.begin():
            target = await self._repository.get_member(
                scope.tenant_id,
                user_id,
                for_update=True,
            )
            if target is None:
                raise MemberNotFoundError()
            if target.status != PENDING_ACTIVATION_STATUS:
                raise MemberNotPendingActivationError()

            now = datetime.now(UTC)
            await self._repository.invalidate_unused_activation_tokens(target.id, now)
            activation_record, activation_info = build_activation_token(
                target.id,
                ACTIVATION_TOKEN_TTL_MINUTES,
            )
            self._repository.add_activation_token(activation_record)
            await self._session.flush()

            # 3. 在同一事务内记录重发事件，只保存过期时间，不记录令牌明文或哈希。
            record_audit_log(
                self._session,
                tenant_id=scope.tenant_id,
                actor_user_id=operator_user_id,
                actor_username=operator_username,
                actor_role=scope.role,
                action="member.activation_resent",
                target_type="member",
                target_id=str(target.id),
                details={"expires_at": activation_info.expires_at.isoformat()},
            )

        # 4. 事务提交成功后记录重发事件，不记录激活令牌明文或哈希。
        logger.info(
            "成员激活令牌已重发 tenant_id=%s user_id=%s",
            scope.tenant_id,
            target.id,
        )
        return activation_info
