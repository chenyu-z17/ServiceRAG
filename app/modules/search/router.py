"""检索相关 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

import app.rag as rag
from app.core.schemas import ApiResponse
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.search.exceptions import SearchUnavailableError
from app.modules.search.schemas import SearchRequest, SearchResponse
from app.modules.search.service import SearchService
from app.rag.retriever import ParentChunkRetriever

router = APIRouter(prefix="/api/v1", tags=["search"])


async def get_retriever() -> ParentChunkRetriever:
    """从 RAG 模块读取应用启动时初始化的检索器。

    参数:
        无。

    返回值:
        已初始化的父块检索器。

    异常:
        SearchUnavailableError: 检索器尚未初始化时抛出。
    """
    # 1. 检索器由 lifespan 初始化，未就绪时按依赖不可用返回 503。
    if rag.retriever is None:
        raise SearchUnavailableError()
    return rag.retriever


@router.post("/search", response_model=ApiResponse[SearchResponse], summary="ACL 过滤的混合检索")
async def search(
    request: SearchRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    retriever: Annotated[ParentChunkRetriever, Depends(get_retriever)],
) -> ApiResponse[SearchResponse]:
    """按服务端 AccessScope 执行带 ACL 过滤的混合检索。

    参数:
        request: 检索请求，仅包含查询文本和可选返回数量。
        current_user: 认证依赖从数据库加载的当前用户上下文。
        session: 请求级 PostgreSQL 异步会话。
        retriever: 应用启动时初始化的父块检索器。

    返回值:
        统一响应包装的检索结果和图片引用。
    """
    # 1. 权限范围只来自服务端登录态，不接受客户端提交的 tenant_id 或 role。
    # 2. 调用搜索服务组装结果并包装为统一响应。
    result = await SearchService(session, retriever).search(request, current_user.scope)
    return ApiResponse[SearchResponse](data=result)
