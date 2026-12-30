"""文档管理业务：角色校验、ACL 过滤、列表详情与状态管理。"""

from __future__ import annotations

import logging

from langchain_milvus import Milvus
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.schemas import PageResult
from app.modules.documents.exceptions import (
    DocumentConflictError,
    DocumentManageForbiddenError,
    DocumentNotFoundError,
    DocumentServiceUnavailableError,
    DocumentViewForbiddenError,
)
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import (
    DocumentDetailDocument,
    DocumentDetailResponse,
    DocumentSourceType,
    DocumentStatus,
    DocumentSummary,
    UpdateDocumentStatusRequest,
)
from app.rag.vector_store import count_child_chunks

logger = logging.getLogger(__name__)

# 允许查看文档列表和详情的角色；customer 不能访问文档管理接口。
DOCUMENT_VIEWER_ROLES = frozenset({"agent", "admin", "platform_admin"})
# 允许管理文档的角色；租户 admin 与平台 platform_admin 可切换归档状态。
DOCUMENT_MANAGE_ROLES = frozenset({"admin", "platform_admin"})


class DocumentService:
    """文档管理业务服务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: DocumentRepository | None = None,
    ) -> None:
        self._session = session
        self._repository = repository or DocumentRepository(session)

    async def list_documents(
        self,
        scope: AccessScope,
        *,
        page: int = 1,
        page_size: int = 20,
        source_type: DocumentSourceType | None = None,
        status: DocumentStatus | None = None,
        q: str | None = None,
    ) -> PageResult[DocumentSummary]:
        """按角色和 ACL 返回分页文档列表。

        参数:
            scope: 服务端构造的当前请求访问范围。
            page: 页码，从 1 开始。
            page_size: 每页条数。
            source_type: 可选的文档来源类型筛选。
            status: 可选的文档状态筛选。
            q: 可选的标题或文档 ID 关键字。

        返回值:
            统一分页结构，列表项只包含 DocumentSummary 字段。

        异常:
            DocumentViewForbiddenError: 当前角色不是 agent 或 admin。
        """
        # 1. 文档列表仅面向 agent / admin，customer 无权访问。
        if scope.role not in DOCUMENT_VIEWER_ROLES:
            raise DocumentViewForbiddenError()

        # 2. 通过仓储按 ACL 过滤并分页查询，列表项复用 ORM 属性校验。
        documents, total = await self._repository.list_documents(
            scope,
            page=page,
            page_size=page_size,
            source_type=source_type,
            status=status,
            q=q,
        )
        items = [DocumentSummary.model_validate(document) for document in documents]

        # 3. 返回统一分页结构，total 为 ACL 和筛选后的总数。
        return PageResult[DocumentSummary](
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )

    async def get_document_detail(
        self,
        doc_id: str,
        scope: AccessScope,
        vector_store: Milvus,
    ) -> DocumentDetailResponse:
        """返回单个可访问文档的元数据和块、图片统计。

        参数:
            doc_id: 文档唯一 ID。
            scope: 服务端构造的当前请求访问范围。
            vector_store: 应用启动时初始化的 Milvus 向量库。

        返回值:
            文档元数据、父块数量、子块数量和去重图片数量。

        异常:
            DocumentViewForbiddenError: 当前角色不是 agent 或 admin。
            DocumentNotFoundError: 文档不存在或不在当前权限范围内。
            DocumentServiceUnavailableError: Milvus 子块计数失败。
        """
        # 1. 文档详情仅面向 agent / admin，customer 无权访问。
        if scope.role not in DOCUMENT_VIEWER_ROLES:
            raise DocumentViewForbiddenError()

        # 2. 按文档 ID 和服务端 ACL 查询，不存在与无权访问统一返回 404。
        document = await self._repository.get_document(doc_id, scope)
        if document is None:
            raise DocumentNotFoundError()

        # 3. 父块和图片数量查询 PostgreSQL，子块数量实时查询 Milvus。
        parent_count, image_count = await self._repository.get_document_counts(doc_id)
        try:
            child_count = await count_child_chunks(vector_store, doc_id)
        except Exception as exc:
            # 只记录异常类型，避免 Milvus 地址、凭据或查询细节进入日志。
            logger.error(
                "文档子块数量查询失败 doc_id=%s tenant_id=%s error_type=%s",
                doc_id,
                scope.tenant_id,
                type(exc).__name__,
            )
            raise DocumentServiceUnavailableError() from exc

        # 4. 组装详情响应，只返回契约字段，不暴露路径、哈希和内部元数据。
        return DocumentDetailResponse(
            document=DocumentDetailDocument.model_validate(document),
            parent_count=parent_count,
            child_count=child_count,
            image_count=image_count,
        )

    async def update_document_status(
        self,
        doc_id: str,
        scope: AccessScope,
        request: UpdateDocumentStatusRequest,
    ) -> DocumentSummary:
        """归档或恢复文档，状态未变化时幂等返回当前文档。

        参数:
            doc_id: 文档唯一 ID。
            scope: 服务端构造的当前请求访问范围。
            request: 已校验的目标状态请求。

        返回值:
            更新后的文档摘要。

        异常:
            DocumentManageForbiddenError: 当前角色无权管理文档，或租户管理员管理全局文档。
            DocumentNotFoundError: 文档不存在或不在当前权限范围内。
            DocumentConflictError: 文档正在入库，暂不能修改归档状态。
        """
        # 1. 仅 admin 和 platform_admin 可以管理文档。
        if scope.role not in DOCUMENT_MANAGE_ROLES:
            raise DocumentManageForbiddenError()

        # 2. 复用统一 ACL 查询：platform_admin 返回全部文档，租户 admin 按 ACL 过滤。
        document = await self._repository.get_document(doc_id, scope)
        if document is None:
            raise DocumentNotFoundError()

        # 3. 租户管理员只能管理本租户文档，全局产品文档由平台管理员维护。
        if scope.role == "admin" and document.tenant_scope != scope.tenant_id:
            raise DocumentManageForbiddenError()

        # 4. 入库中的文档不允许切换归档状态。
        if document.status == "indexing":
            raise DocumentConflictError()

        # 5. 目标状态与当前状态一致时幂等返回，不触发更新时间变化。
        if document.status == request.status:
            return DocumentSummary.model_validate(document)

        # 6. 更新状态并提交事务，refresh 保证返回数据库触发器生成的最新 updated_at。
        document = await self._repository.update_status(document, request.status)
        await self._session.commit()
        logger.info(
            "文档状态已更新 doc_id=%s tenant_id=%s status=%s",
            doc_id,
            scope.tenant_id,
            request.status,
        )
        return DocumentSummary.model_validate(document)
