"""回答反馈相关 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.feedback.schemas import FeedbackRequest, FeedbackResponse
from app.modules.feedback.service import FeedbackService

router = APIRouter(prefix="/api/v1", tags=["feedback"])


@router.post(
    "/feedback",
    response_model=ApiResponse[FeedbackResponse],
    status_code=status.HTTP_201_CREATED,
    summary="提交回答反馈",
)
async def submit_feedback(
    request: FeedbackRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[FeedbackResponse]:
    """校验 trace 归属并保存当前登录用户的回答反馈。

    参数:
        request: 已校验的反馈请求体。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的反馈提交结果，HTTP 状态码为 201。
    """
    # 1. 租户和用户归属只来自服务端登录态，不接受客户端提交归属字段。
    result = await FeedbackService(session).submit(
        current_user.scope,
        current_user.user_id,
        request,
    )
    return ApiResponse[FeedbackResponse](data=result)
