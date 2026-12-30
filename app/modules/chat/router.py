"""问答相关 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.chat.exceptions import ChatGenerationError
from app.modules.chat.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionSummary,
)
from app.modules.chat.service import ChatService, ChatSessionService

router = APIRouter(prefix="/api/v1", tags=["chat"])


def get_chat_agent(request: Request) -> CompiledStateGraph:
    """从 FastAPI 全局 state 读取 lifespan 初始化的唯一问答 Agent。

    参数:
        request: 当前 HTTP 请求，用于访问 app.state。

    返回值:
        编译后的问答 Agent。

    异常:
        ChatGenerationError: Agent 尚未初始化时抛出。
    """
    # 1. Agent 由 lifespan 初始化，未就绪时按服务内部错误返回统一 JSON。
    agent = getattr(request.app.state, "agent", None)
    if agent is None:
        raise ChatGenerationError()
    return agent


@router.get(
    "/chat/sessions",
    response_model=ApiResponse[PageResult[ChatSessionSummary]],
    summary="当前用户对话记录列表",
)
async def list_chat_sessions(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
) -> ApiResponse[PageResult[ChatSessionSummary]]:
    """分页返回当前登录用户的对话记录摘要。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。

    返回值:
        统一响应包装的会话摘要分页结果。
    """
    # 1. 只使用服务端认证上下文中的租户和用户主键查询，不接受客户端传入归属字段。
    result = await ChatSessionService(session).list_sessions(
        current_user.scope,
        current_user.user_id,
        page,
        page_size,
    )
    return ApiResponse[PageResult[ChatSessionSummary]](data=result)


@router.get(
    "/chat/sessions/{session_id}",
    response_model=ApiResponse[ChatSessionDetail],
    summary="对话详情与历史消息",
)
async def get_chat_session(
    session_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    agent: Annotated[CompiledStateGraph, Depends(get_chat_agent)],
) -> ApiResponse[ChatSessionDetail]:
    """返回当前登录用户的会话摘要和完整历史消息。

    参数:
        session_id: 路径中的会话 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        agent: FastAPI 全局 state 中保存的唯一问答 Agent。

    返回值:
        统一响应包装的会话详情；不存在或不属于当前用户时返回 404。
    """
    # 1. 只使用服务端认证上下文中的租户和用户主键查询会话详情。
    detail = await ChatSessionService(session).get_session_detail(
        agent,
        current_user.scope,
        current_user.user_id,
        session_id,
    )
    return ApiResponse[ChatSessionDetail](data=detail)


@router.delete(
    "/chat/sessions/{session_id}",
    response_model=ApiResponse[None],
    summary="删除当前用户对话记录",
)
async def delete_chat_session(
    session_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    agent: Annotated[CompiledStateGraph, Depends(get_chat_agent)],
) -> ApiResponse[None]:
    """删除当前登录用户自己的对话记录和会话快照。

    参数:
        session_id: 路径中的会话 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        agent: FastAPI 全局 state 中保存的唯一问答 Agent。

    返回值:
        统一响应包装的成功结果，data 固定为 null；会话不存在时同样返回成功。
    """
    # 1. 只按服务端认证上下文中的租户和用户主键执行幂等删除。
    await ChatSessionService(session).delete_session(
        agent,
        current_user.scope,
        current_user.user_id,
        session_id,
    )
    return ApiResponse[None](data=None)


@router.post("/chat", response_model=ApiResponse[ChatResponse], summary="带引用的知识库问答")
async def chat(
    request: ChatRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    agent: Annotated[CompiledStateGraph, Depends(get_chat_agent)],
) -> ApiResponse[ChatResponse] | StreamingResponse:
    """执行非流式或 SSE 流式的带引用知识库问答。

    参数:
        request: 问答请求，包含问题、可选会话 ID 和流式开关。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        agent: FastAPI 全局 state 中保存的唯一问答 Agent。

    返回值:
        非流式返回统一响应包装的 ChatResponse；流式返回 SSE 响应。
    """
    # 1. 权限范围只来自服务端登录态，不接受客户端提交的 tenant_id 或 role。
    scope = current_user.scope
    user_id = current_user.user_id
    service = ChatService(agent, session)

    # 2. 会话归属校验在流开始前完成，404 等错误按普通 JSON 返回。
    session_id = await service.prepare_session(request, scope, user_id)

    # 3. 流式请求返回 SSE，非流式请求返回统一响应包装的完整结果。
    if request.stream:
        return StreamingResponse(
            service.stream_answer(request, scope, user_id, session_id),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    result = await service.answer(request, scope, user_id, session_id)
    return ApiResponse[ChatResponse](data=result)
