"""平台租户管理 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.tenants.schemas import (
    CreateTenantRequest,
    CreateTenantResponse,
    TenantStatus,
    TenantSummary,
    UpdateTenantRequest,
)
from app.modules.tenants.service import TenantService

router = APIRouter(prefix="/api/v1/admin/tenants", tags=["tenants"])


@router.get(
    "",
    response_model=ApiResponse[PageResult[TenantSummary]],
    summary="租户列表",
)
async def list_tenants(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
    status: Annotated[TenantStatus | None, Query(description="租户状态")] = None,
    q: Annotated[
        str | None,
        Query(max_length=100, description="租户 ID 或展示名称关键字，最长 100 字符"),
    ] = None,
) -> ApiResponse[PageResult[TenantSummary]]:
    """分页返回全部租户及其成员数。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。
        status: 可选的租户状态筛选。
        q: 可选的租户 ID 或展示名称关键字。

    返回值:
        统一响应包装的租户摘要分页结果。
    """
    # 1. 权限范围只取服务端登录态，调用服务完成平台管理员校验和分页查询。
    result = await TenantService(session).list_tenants(
        current_user.scope,
        page=page,
        page_size=page_size,
        status=status,
        q=q,
    )
    # 2. 包装分页结果为统一响应。
    return ApiResponse[PageResult[TenantSummary]](data=result)


@router.post(
    "",
    response_model=ApiResponse[CreateTenantResponse],
    status_code=status.HTTP_201_CREATED,
    summary="开通租户并创建首个管理员",
)
async def create_tenant(
    request: CreateTenantRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[CreateTenantResponse]:
    """原子开通租户、创建首个待激活管理员并返回一次性激活令牌。

    参数:
        request: 已校验的开通租户请求。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的租户、管理员和一次性激活令牌信息。
    """
    # 1. 调用服务在单个事务内创建租户、管理员、激活令牌和审计记录。
    result = await TenantService(session).create_tenant(
        current_user.scope,
        request,
        operator_user_id=current_user.user_id,
        operator_username=current_user.username,
    )
    # 2. 返回 201 统一响应，激活令牌只在本次响应中出现。
    return ApiResponse[CreateTenantResponse](data=result)


@router.patch(
    "/{tenant_id}",
    response_model=ApiResponse[TenantSummary],
    summary="启用或停用租户",
)
async def update_tenant_status(
    tenant_id: str,
    request: UpdateTenantRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[TenantSummary]:
    """启用或停用指定租户。

    参数:
        tenant_id: 目标租户 ID。
        request: 目标状态请求，仅允许 active / disabled。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的更新后租户摘要。
    """
    # 1. 调用服务校验平台管理员身份、平台租户保护规则并更新状态。
    result = await TenantService(session).update_tenant_status(
        current_user.scope,
        tenant_id,
        request,
        operator_user_id=current_user.user_id,
        operator_username=current_user.username,
    )
    # 2. 包装更新后的租户摘要为统一响应。
    return ApiResponse[TenantSummary](data=result)
