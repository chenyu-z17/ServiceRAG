"""ServiceRAG 的 FastAPI 入口：应用生命周期、健康检查和认证路由。"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI

from app.agent import build_chat_agent, create_chat_model
from app.core.config import get_settings
from app.core.exception_handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.core.schemas import ApiResponse
from app.infra.checkpointer import open_checkpointer
from app.infra.database import close_database, get_session_factory, init_database
from app.infra.storage import create_object_storage
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.chat.router import router as chat_router
from app.modules.documents.router import router as documents_router
from app.modules.eval.router import router as eval_router
from app.modules.eval.service import EvalService
from app.modules.feedback.router import router as feedback_router
from app.modules.images.router import router as images_router
from app.modules.members.router import router as members_router
from app.modules.search.router import router as search_router
from app.modules.tenants.router import router as tenants_router
from app.observability.tracing import init_tracing, shutdown_tracing
from app.rag import close_rag, init_rag

settings = get_settings()  # 进程级配置
configure_logging(settings.log)
logger = logging.getLogger(__name__)  # 应用日志记录器


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """FastAPI 启动与关闭生命周期钩子。

    参数:
        app: FastAPI 应用实例，用于保存全局 Agent。

    返回值:
        FastAPI lifespan 异步上下文生成器。
    """
    # 1. 初始化 PostgreSQL 连接池，并恢复上次进程中断遗留的评测批次。
    init_database()
    init_tracing()
    app.state.eval_tasks = set()
    async with get_session_factory()() as session:
        await EvalService(session).recover_interrupted_runs()
    resources = AsyncExitStack()
    try:
        # 2. 初始化 RAG 组件：Embeddings、Milvus VectorStore 和入库 Pipeline。
        retriever = init_rag()
        app.state.retriever = retriever

        # 3. 初始化对象存储（本地目录或 OSS 私有 Bucket），供受保护图片接口读取。
        app.state.storage = create_object_storage()

        # 4. 打开 checkpointer 并自动建表，构建唯一问答 Agent 存入 FastAPI 全局 state。
        checkpointer = await resources.enter_async_context(open_checkpointer())
        app.state.agent = build_chat_agent(
            checkpointer=checkpointer,
            retriever=retriever,
            llm=create_chat_model(),
        )
        logger.info(
            "ServiceRAG 已启动：env=%s postgres=%s:%s/%s milvus=%s collection=%s storage=%s",
            settings.app.env,
            settings.postgres.host,
            settings.postgres.port,
            settings.postgres.database,
            settings.milvus.uri,
            settings.milvus.collection_name,
            settings.storage.backend,
        )
        yield
    finally:
        # 4. 应用关闭时依次释放 checkpointer 连接池、Milvus 客户端和 PostgreSQL 连接池。
        await resources.aclose()
        close_rag()
        shutdown_tracing()
        await close_database()


# FastAPI 应用实例。
app = FastAPI(
    title=settings.app.name,
    version="0.1.0",
    debug=settings.app.debug,
    lifespan=lifespan,
)

# 注册全局异常处理器，保证成功和失败响应都使用 ApiResponse 结构。
register_exception_handlers(app)

# 注册认证路由：注册、登录和当前登录用户。
app.include_router(auth_router)

# 注册检索路由：ACL 过滤的混合检索。
app.include_router(search_router)

# 注册问答路由：带引用的知识库问答，支持 SSE。
app.include_router(chat_router)

# 注册受保护图片路由：ACL 校验后代理读取对象存储中的图片。
app.include_router(images_router)

# 注册文档管理路由：按角色和 ACL 查询文档列表与详情，并管理归档状态。
app.include_router(documents_router)

# 注册回答反馈路由：登录用户对本人问答 trace 提交反馈。
app.include_router(feedback_router)

# 注册平台租户管理路由：租户列表、开通与启用/停用。
app.include_router(tenants_router)

# 注册租户成员管理路由：成员列表、创建、调整与重发激活令牌。
app.include_router(members_router)

# 注册离线评测路由：触发评测、评测记录列表与结果查询。
app.include_router(eval_router)

# 注册审计日志路由：按角色范围查询租户与成员变更记录。
app.include_router(audit_router)


@app.get("/health", tags=["system"])
async def health() -> ApiResponse[dict[str, str]]:
    """健康检查接口，同时返回不敏感的运行时上下文。

    参数:
        无。

    返回值:
        统一响应包装的健康检查结果。
    """
    # 1. 返回统一响应包装的健康检查结果和当前运行环境。
    return ApiResponse[dict[str, str]](
        data={
            "status": "ok",
            "app": settings.app.name,
            "env": settings.app.env,
        }
    )
