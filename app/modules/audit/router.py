"""审计日志 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.modules.audit.schemas import AuditAction, AuditLogItem
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser

router = APIRouter(prefix="/api/v1", tags=["audit"])


@router.get(
    "/audit-logs",
    response_model=ApiResponse[PageResult[AuditLogItem]],
    summary="审计日志列表",
)
async def list_audit_logs(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
    action: Annotated[AuditAction | None, Query(description="审计事件名")] = None,
) -> ApiResponse[PageResult[AuditLogItem]]:
    """按当前登录角色返回可见范围内的审计日志。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。
        action: 可选的事件名筛选。

    返回值:
        统一响应包装的审计日志分页结果。
    """
    # 1. 租户范围只由服务端登录态决定，平台管理员看全部、租户管理员看本租户。
    result = await AuditService(session).list_logs(
        current_user.scope,
        action=action,
        page=page,
        page_size=page_size,
    )
    return ApiResponse[PageResult[AuditLogItem]](data=result)
