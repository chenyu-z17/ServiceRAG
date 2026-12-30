"""租户成员管理 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import ActivationInfo
from app.modules.auth.service import CurrentUser
from app.modules.members.schemas import (
    CreateMemberRequest,
    CreateMemberResponse,
    MemberInfo,
    MemberRole,
    MemberStatusFilter,
    UpdateMemberRequest,
)
from app.modules.members.service import MemberService

router = APIRouter(prefix="/api/v1/tenant/members", tags=["members"])


@router.get(
    "",
    response_model=ApiResponse[PageResult[MemberInfo]],
    summary="当前租户成员列表",
)
async def list_members(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
    role: Annotated[MemberRole | None, Query(description="成员角色")] = None,
    status: Annotated[MemberStatusFilter | None, Query(description="成员状态")] = None,
) -> ApiResponse[PageResult[MemberInfo]]:
    """分页返回当前租户成员列表。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。
        role: 可选的成员角色筛选。
        status: 可选的成员状态筛选。

    返回值:
        统一响应包装的成员分页结果。
    """
    # 1. 租户 ID 只取服务端登录态，调用服务完成角色校验和分页查询。
    result = await MemberService(session).list_members(
        current_user.scope,
        page=page,
        page_size=page_size,
        role=role,
        status=status,
    )
    # 2. 包装分页结果为统一响应。
    return ApiResponse[PageResult[MemberInfo]](data=result)


@router.post(
    "",
    response_model=ApiResponse[CreateMemberResponse],
    status_code=status.HTTP_201_CREATED,
    summary="创建或邀请租户成员",
)
async def create_member(
    request: CreateMemberRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[CreateMemberResponse]:
    """在当前租户内创建待激活成员并返回一次性激活令牌。

    参数:
        request: 已校验的创建成员请求。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的成员信息和一次性激活令牌。
    """
    # 1. 调用服务在当前租户内创建待激活成员、激活令牌和审计记录。
    result = await MemberService(session).create_member(
        current_user.scope,
        request,
        operator_user_id=current_user.user_id,
        operator_username=current_user.username,
    )
    # 2. 返回 201 统一响应，激活令牌只在本次响应中出现。
    return ApiResponse[CreateMemberResponse](data=result)


@router.patch(
    "/{user_id}",
    response_model=ApiResponse[MemberInfo],
    summary="调整成员角色或状态",
)
async def update_member(
    user_id: int,
    request: UpdateMemberRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[MemberInfo]:
    """调整当前租户成员的角色或状态。

    参数:
        user_id: 目标成员主键。
        request: 目标角色或状态请求。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的更新后成员信息。
    """
    # 1. 调用服务校验租户归属、待激活限制、自停用和最后管理员保护。
    result = await MemberService(session).update_member(
        current_user.scope,
        user_id,
        request,
        operator_user_id=current_user.user_id,
        operator_username=current_user.username,
    )
    # 2. 包装更新后的成员信息为统一响应。
    return ApiResponse[MemberInfo](data=result)


@router.post(
    "/{user_id}/activation",
    response_model=ApiResponse[ActivationInfo],
    summary="重发成员激活令牌",
)
async def resend_member_activation(
    user_id: int,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[ActivationInfo]:
    """为当前租户待激活成员重新生成一次性激活令牌。

    参数:
        user_id: 目标成员主键。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的新一次性激活令牌信息。
    """
    # 1. 调用服务使旧未使用令牌失效并生成新令牌。
    result = await MemberService(session).resend_activation(
        current_user.scope,
        user_id,
        operator_user_id=current_user.user_id,
        operator_username=current_user.username,
    )
    # 2. 包装新激活令牌信息为统一响应。
    return ApiResponse[ActivationInfo](data=result)
