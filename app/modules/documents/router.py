"""文档管理相关 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from langchain_milvus import Milvus
from sqlalchemy.ext.asyncio import AsyncSession

import app.rag as rag
from app.core.config import get_settings
from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.infra.storage import ObjectStorage
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.documents.exceptions import DocumentServiceUnavailableError
from app.modules.documents.management import (
    MAX_MARKDOWN_BYTES,
    DocumentManagementService,
)
from app.modules.documents.schemas import (
    DocumentDetailResponse,
    DocumentSourceType,
    DocumentStatus,
    DocumentSummary,
    TriggerIngestRequest,
    TriggerIngestResponse,
    UpdateDocumentStatusRequest,
    UploadDocumentResponse,
)
from app.modules.documents.service import DocumentService

router = APIRouter(prefix="/api/v1", tags=["documents"])


async def get_vector_store() -> Milvus:
    """从 RAG 模块读取应用启动时初始化的 Milvus 向量库。

    参数:
        无。

    返回值:
        已初始化的 Milvus 向量库。

    异常:
        DocumentServiceUnavailableError: 向量库尚未初始化时抛出。
    """
    # 1. 向量库由 lifespan 初始化，未就绪时按依赖不可用返回 503。
    if rag.vector_store is None:
        raise DocumentServiceUnavailableError()
    return rag.vector_store


def get_document_storage(request: Request) -> ObjectStorage:
    """从 FastAPI 全局 state 读取 lifespan 初始化的对象存储。

    参数:
        request: 当前 HTTP 请求，用于访问 app.state。

    返回值:
        对象存储实例。

    异常:
        DocumentServiceUnavailableError: 对象存储尚未初始化时抛出。
    """
    # 1. 对象存储由 lifespan 初始化，未就绪时按依赖不可用返回 503。
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        raise DocumentServiceUnavailableError()
    return storage


@router.get(
    "/documents",
    response_model=ApiResponse[PageResult[DocumentSummary]],
    summary="文档列表与状态",
)
async def list_documents(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
    source_type: Annotated[DocumentSourceType | None, Query(description="来源类型")] = None,
    status: Annotated[DocumentStatus | None, Query(description="文档状态")] = None,
    q: Annotated[
        str | None,
        Query(max_length=100, description="标题或文档 ID 关键字，最长 100 字符"),
    ] = None,
) -> ApiResponse[PageResult[DocumentSummary]]:
    """按服务端权限范围分页返回可见文档列表。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。
        source_type: 可选的来源类型筛选。
        status: 可选的文档状态筛选。
        q: 可选的标题或文档 ID 关键字。

    返回值:
        统一响应包装的文档摘要分页结果。
    """
    # 1. 权限范围只来自服务端登录态，调用服务完成角色校验、ACL 过滤和分页。
    result = await DocumentService(session).list_documents(
        current_user.scope,
        page=page,
        page_size=page_size,
        source_type=source_type,
        status=status,
        q=q,
    )
    # 2. 包装分页结果为统一响应。
    return ApiResponse[PageResult[DocumentSummary]](data=result)


@router.get(
    "/documents/{doc_id}",
    response_model=ApiResponse[DocumentDetailResponse],
    summary="文档详情",
)
async def get_document_detail(
    doc_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    vector_store: Annotated[Milvus, Depends(get_vector_store)],
) -> ApiResponse[DocumentDetailResponse]:
    """按服务端权限范围返回文档详情及块、图片统计。

    参数:
        doc_id: 文档唯一 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        vector_store: 应用启动时初始化的 Milvus 向量库。

    返回值:
        统一响应包装的文档详情。
    """
    # 1. 权限范围只来自服务端登录态，调用服务完成角色校验、ACL 查询和统计组装。
    result = await DocumentService(session).get_document_detail(
        doc_id,
        current_user.scope,
        vector_store,
    )
    # 2. 包装详情为统一响应。
    return ApiResponse[DocumentDetailResponse](data=result)


@router.patch(
    "/documents/{doc_id}",
    response_model=ApiResponse[DocumentSummary],
    summary="归档或恢复文档",
)
async def update_document_status(
    doc_id: str,
    request: UpdateDocumentStatusRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[DocumentSummary]:
    """按服务端权限范围归档或恢复文档。

    参数:
        doc_id: 文档唯一 ID。
        request: 目标状态请求，仅允许 active 或 archived。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的更新后文档摘要。
    """
    # 1. 权限范围只来自服务端登录态，调用服务完成角色、ACL、归属和入库状态校验。
    result = await DocumentService(session).update_document_status(
        doc_id,
        current_user.scope,
        request,
    )
    # 2. 包装更新后的文档摘要为统一响应。
    return ApiResponse[DocumentSummary](data=result)


@router.post(
    "/documents/upload",
    response_model=ApiResponse[UploadDocumentResponse],
    summary="上传 Markdown 并入库",
)
async def upload_document(
    response: Response,
    file: Annotated[UploadFile, File(description="UTF-8 Markdown 文件，最大 5 MB")],
    source_type: Annotated[DocumentSourceType, Form(description="文档来源类型")],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_document_storage)],
    vector_store: Annotated[Milvus, Depends(get_vector_store)],
    force: Annotated[bool, Form(description="是否忽略内容哈希强制重建")] = False,
) -> ApiResponse[UploadDocumentResponse]:
    """上传 Markdown，按来源校验权限并同步入库。

    参数:
        response: FastAPI 响应对象，用于按 indexed / skipped 设置 201 或 200。
        file: 上传的 Markdown 文件。
        source_type: 文档来源类型。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。
        vector_store: 应用启动时初始化的 Milvus 向量库。
        force: 是否忽略内容哈希强制重建，默认 False。

    返回值:
        统一响应包装的文档入库结果与统计。
    """
    # 1. 读取上限加一字节的文件内容，由服务层完成角色、格式、frontmatter 和入库校验。
    content = await file.read(MAX_MARKDOWN_BYTES + 1)
    result = await DocumentManagementService(
        session,
        storage,
        vector_store,
        ingestion=get_settings().ingestion,
    ).upload_document(
        current_user.scope,
        source_type,
        file.filename,
        content,
        force=force,
    )
    # 2. 新建或重建返回 201，内容未变化幂等跳过返回 200。
    response.status_code = (
        status.HTTP_201_CREATED if result.status == "indexed" else status.HTTP_200_OK
    )
    return ApiResponse[UploadDocumentResponse](data=result)


@router.post(
    "/ingest",
    response_model=ApiResponse[TriggerIngestResponse],
    summary="触发已有文档重新入库",
)
async def trigger_ingest(
    request: TriggerIngestRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_document_storage)],
    vector_store: Annotated[Milvus, Depends(get_vector_store)],
) -> ApiResponse[TriggerIngestResponse]:
    """按服务端权限范围批量重新入库已有文档。

    参数:
        request: 文档 ID 列表和 force 参数。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。
        vector_store: 应用启动时初始化的 Milvus 向量库。

    返回值:
        统一响应包装的逐篇入库结果与汇总。
    """
    # 1. 由管理服务校验权限、存在性、归档状态并逐篇执行入库。
    result = await DocumentManagementService(
        session,
        storage,
        vector_store,
        ingestion=get_settings().ingestion,
    ).trigger_ingest(current_user.scope, request)
    # 2. 包装汇总为统一响应。
    return ApiResponse[TriggerIngestResponse](data=result)


@router.delete(
    "/documents/{doc_id}",
    response_model=ApiResponse[None],
    summary="删除文档及其索引",
)
async def delete_document(
    doc_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_document_storage)],
    vector_store: Annotated[Milvus, Depends(get_vector_store)],
) -> ApiResponse[None]:
    """删除当前账号有权管理的文档、父块、向量和上传原文。

    参数:
        doc_id: 文档唯一 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。
        vector_store: 应用启动时初始化的 Milvus 向量库。

    返回值:
        统一响应包装的 null。
    """
    # 1. 由管理服务完成目标权限、入库状态、Milvus 和 PostgreSQL 删除校验。
    await DocumentManagementService(
        session,
        storage,
        vector_store,
        ingestion=get_settings().ingestion,
    ).delete_document(doc_id, current_user.scope)
    # 2. 返回统一成功响应。
    return ApiResponse[None](data=None)
