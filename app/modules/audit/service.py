"""审计日志业务：事件写入与按角色隔离的查询。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.schemas import PageResult
from app.modules.audit.exceptions import AuditForbiddenError
from app.modules.audit.models import AuditLog
from app.modules.audit.repository import AuditRepository
from app.modules.audit.schemas import AuditAction, AuditLogItem

# 平台管理员可查看全部租户审计日志。
PLATFORM_ADMIN_ROLE = "platform_admin"
# 租户管理员只能查看当前租户审计日志。
TENANT_ADMIN_ROLE = "admin"


def record_audit_log(
    session: AsyncSession,
    *,
    tenant_id: str,
    actor_user_id: int | None,
    actor_username: str,
    actor_role: str,
    action: AuditAction,
    target_type: str,
    target_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    """在调用方现有事务内追加一条审计记录。

    参数:
        session: 当前业务事务的数据库会话。
        tenant_id: 被操作的目标租户 ID。
        actor_user_id: 操作人用户主键。
        actor_username: 操作人用户名快照。
        actor_role: 操作人角色快照。
        action: 审计事件名。
        target_type: 操作对象类型。
        target_id: 操作对象 ID。
        details: 非敏感变更明细。

    返回值:
        无返回值。
    """
    # 1. 只加入当前会话，不单独提交事务，保证与业务变更一起成功或回滚。
    AuditRepository(session).add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            actor_username=actor_username,
            actor_role=actor_role,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
        )
    )


class AuditService:
    """审计日志查询业务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: AuditRepository | None = None,
    ) -> None:
        self._session = session
        self._repository = repository or AuditRepository(session)

    async def list_logs(
        self,
        scope: AccessScope,
        *,
        action: AuditAction | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[AuditLogItem]:
        """按服务端角色范围分页查询审计日志。

        参数:
            scope: 服务端构造的当前请求权限范围。
            action: 可选的事件名筛选。
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            统一分页结构的审计日志列表。

        异常:
            AuditForbiddenError: 当前角色无权查看审计日志。
        """
        # 1. 平台管理员查看全部租户，租户管理员只查看当前租户，其余角色拒绝。
        if scope.role == PLATFORM_ADMIN_ROLE:
            tenant_id = None
        elif scope.role == TENANT_ADMIN_ROLE:
            tenant_id = scope.tenant_id
        else:
            raise AuditForbiddenError()

        # 2. 按服务端确定的租户范围和事件筛选分页查询。
        logs, total = await self._repository.list_logs(
            tenant_id=tenant_id,
            action=action,
            page=page,
            page_size=page_size,
        )
        items = [AuditLogItem.model_validate(log) for log in logs]
        return PageResult[AuditLogItem](
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )
