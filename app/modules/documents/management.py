"""知识库文档管理：在线上传、删除与重新入库。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal
from uuid import uuid4

from langchain_milvus import Milvus
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.config import PROJECT_ROOT, IngestionSettings
from app.infra.storage import ObjectStorage, StorageError
from app.modules.documents.exceptions import (
    DocumentConflictError,
    DocumentFileTooLargeError,
    DocumentManageForbiddenError,
    DocumentNotFoundError,
    DocumentServiceUnavailableError,
    IngestionDataInvalidError,
    IngestionFailedError,
    UnsupportedDocumentFileError,
)
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import (
    DocumentSourceType,
    IngestResultItem,
    IngestStats,
    TriggerIngestRequest,
    TriggerIngestResponse,
    UploadDocumentResponse,
)
from app.modules.documents.service import DOCUMENT_MANAGE_ROLES
from app.modules.documents.upload_content import (
    UploadedImageRegistry,
    extract_image_keys,
    parse_uploaded_document,
)
from app.rag.models import Document
from app.rag.vector_store import count_child_chunks, delete_child_chunks
from scripts.chunker import ChunkerConfig, DocumentChunker
from scripts.exceptions import ImageValidationError
from scripts.image_registry import ImageRegistry
from scripts.loader import load_document
from scripts.pipeline import IngestPipeline
from scripts.schemas import ImageAsset as ScriptImageAsset
from scripts.schemas import LoadedDocument

logger = logging.getLogger(__name__)

# 在线上传 Markdown 的最大字节数。
MAX_MARKDOWN_BYTES = 5 * 1024 * 1024
# 产品文档为全局文档，其他来源为租户私有文档。
PRIVATE_SOURCE_TYPES = frozenset({"sop", "ticket"})
ARCHIVED_SKIP_MESSAGE = "文档已归档，请先恢复后再重新入库"
FAILED_INGEST_MESSAGE = "入库失败，请稍后重试"


class DocumentManagementService:
    """处理文档上传、删除和重新入库，并执行知识库管理权限规则。"""

    def __init__(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
        vector_store: Milvus,
        *,
        repository: DocumentRepository | None = None,
        pipeline: IngestPipeline | None = None,
        ingestion: IngestionSettings | None = None,
    ) -> None:
        self._session = session
        self._storage = storage
        self._vector_store = vector_store
        self._repository = repository or DocumentRepository(session)
        self._ingestion = ingestion or IngestionSettings()
        self._pipeline = pipeline or IngestPipeline(vector_store, storage=storage)

    async def upload_document(
        self,
        scope: AccessScope,
        source_type: DocumentSourceType,
        file_name: str | None,
        content: bytes,
        *,
        force: bool = False,
    ) -> UploadDocumentResponse:
        """校验 Markdown、写入对象存储并同步执行入库流水线。

        参数:
            scope: 服务端构造的当前请求访问范围。
            source_type: 文档来源类型。
            file_name: 客户端上传文件名。
            content: Markdown 文件原始字节。
            force: 是否忽略内容哈希强制重建。

        返回值:
            上传入库结果与统计。

        异常:
            DocumentManageForbiddenError: 当前角色不能上传该来源类型。
            UnsupportedDocumentFileError: 非 .md 或非 UTF-8 文件。
            DocumentFileTooLargeError: 文件超过 5 MB。
            IngestionDataInvalidError: frontmatter、ACL、版本或图片引用不合法。
            DocumentConflictError: doc_id 归属其他租户、类型冲突或正在入库。
            IngestionFailedError: 入库流水线失败。
            DocumentServiceUnavailableError: 对象存储或向量库不可用。
        """
        # 1. 校验角色与来源类型权限、文件扩展名、大小和 UTF-8 编码。
        self._check_upload_permission(scope, source_type)
        safe_name = self._safe_markdown_file_name(file_name)
        if len(content) > MAX_MARKDOWN_BYTES:
            raise DocumentFileTooLargeError()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedDocumentFileError() from exc

        # 2. 解析 frontmatter 并校验 ACL、版本和图片引用，生成独立版本存储 key。
        temporary_key = f"uploaded-documents/{uuid4().hex}.md"
        document = parse_uploaded_document(
            text,
            source_type,
            scope,
            source_path=temporary_key,
            original_file_name=safe_name,
        )
        registry = await self._build_image_registry(document.body, document.tenant_scope)

        # 3. 检查 doc_id 冲突与归属；未变化时幂等返回 skipped。
        existing = await self._repository.get_document_by_id(document.doc_id)
        if existing is not None:
            if not self._same_upload_owner(existing, source_type, scope):
                raise DocumentConflictError("文档 ID 已存在或归属其他租户")
            if existing.status == "indexing":
                raise DocumentConflictError()
            if existing.status == "archived":
                raise DocumentConflictError("文档已归档，请先恢复后再上传")
            if (
                not force
                and existing.status == "active"
                and existing.content_hash == document.content_hash
            ):
                stats = await self._collect_counts(document.doc_id)
                return self._upload_response(document, "skipped", stats)

        # 4. 先保存 Markdown 原文，再调用现有同步入库流水线。
        try:
            await self._storage.upload_bytes(temporary_key, content, "text/markdown")
        except StorageError as exc:
            logger.error(
                "文档原文存储失败 doc_id=%s tenant_id=%s error_type=%s",
                document.doc_id,
                scope.tenant_id,
                type(exc).__name__,
            )
            raise DocumentServiceUnavailableError() from exc

        chunker = DocumentChunker(registry, self._chunker_config())
        try:
            result = await self._pipeline.ingest(
                document,
                chunker,
                force=force,
                upload_images=False,
            )
        except ImageValidationError as exc:
            await self._delete_storage_safely(temporary_key)
            raise IngestionDataInvalidError(str(exc)) from exc
        except Exception as exc:
            await self._delete_storage_safely(temporary_key)
            logger.error(
                "文档上传入库失败 doc_id=%s tenant_id=%s error_type=%s",
                document.doc_id,
                scope.tenant_id,
                type(exc).__name__,
            )
            raise IngestionFailedError() from exc

        # 5. 流水线跳过时清理暂存原文；成功时清理旧版本原文并返回结果。
        if result.status == "skipped":
            await self._delete_storage_safely(temporary_key)
            stats = await self._collect_counts(document.doc_id)
            return self._upload_response(document, "skipped", stats)

        if (
            existing is not None
            and existing.doc_metadata.get("uploaded_via_api")
            and existing.source_path
            and existing.source_path != temporary_key
        ):
            await self._delete_storage_safely(existing.source_path)
        logger.info(
            "文档上传入库完成 doc_id=%s tenant_id=%s source_type=%s",
            document.doc_id,
            scope.tenant_id,
            source_type,
        )
        stats = IngestStats(
            parent_count=result.parent_count,
            child_count=result.child_count,
            image_count=result.image_count,
        )
        return self._upload_response(document, "indexed", stats)

    async def delete_document(self, doc_id: str, scope: AccessScope) -> None:
        """删除当前账号有权管理的文档及其向量、原文。

        参数:
            doc_id: 文档唯一 ID。
            scope: 服务端构造的当前请求访问范围。

        返回值:
            无返回值。

        异常:
            DocumentManageForbiddenError: 无管理权限或无权管理该文档。
            DocumentNotFoundError: 文档不存在或不在当前可见范围内。
            DocumentConflictError: 文档正在入库。
            DocumentServiceUnavailableError: Milvus 删除失败。
        """
        # 1. 校验角色、ACL 可见性、目标管理权限和入库状态。
        if scope.role not in DOCUMENT_MANAGE_ROLES:
            raise DocumentManageForbiddenError()
        document = await self._repository.get_document(doc_id, scope)
        if document is None:
            raise DocumentNotFoundError()
        if not self._can_manage_target(scope, document):
            raise DocumentManageForbiddenError()
        if document.status == "indexing":
            raise DocumentConflictError()

        # 2. 先在当前事务内删除并 flush PostgreSQL 文档行，再删除 Milvus 子块；
        #    向量删除失败时回滚数据库删除，避免文档行已删而向量残留或反之。
        uploaded = bool(document.doc_metadata.get("uploaded_via_api"))
        source_path = document.source_path
        await self._repository.delete_document(document)
        try:
            await delete_child_chunks(self._vector_store, doc_id)
        except Exception as exc:
            await self._session.rollback()
            logger.error(
                "文档向量删除失败 doc_id=%s tenant_id=%s error_type=%s",
                doc_id,
                scope.tenant_id,
                type(exc).__name__,
            )
            raise DocumentServiceUnavailableError() from exc

        # 3. 数据库删除与向量删除均成功后提交事务，再清理上传原文对象。
        await self._session.commit()

        # 4. 在线文档提交成功后尽力删除原文对象，图片资产按引用策略保留。
        if uploaded and source_path:
            await self._delete_storage_safely(source_path)
        logger.info("文档已删除 doc_id=%s tenant_id=%s", doc_id, scope.tenant_id)

    async def trigger_ingest(
        self,
        scope: AccessScope,
        request: TriggerIngestRequest,
    ) -> TriggerIngestResponse:
        """按服务端权限范围批量重新入库已有文档。

        参数:
            scope: 服务端构造的当前请求访问范围。
            request: 已校验的文档 ID 列表和 force 参数。

        返回值:
            逐篇结果与汇总计数。

        异常:
            DocumentManageForbiddenError: 无管理权限或包含无权管理的目标文档。
            DocumentNotFoundError: 任一文档不存在或不可见。
        """
        # 1. 校验角色并先检查全部目标文档，权限或存在性问题整批拒绝。
        if scope.role not in DOCUMENT_MANAGE_ROLES:
            raise DocumentManageForbiddenError()
        targets: list[Document] = []
        for doc_id in request.doc_ids:
            document = await self._repository.get_document(doc_id, scope)
            if document is None:
                raise DocumentNotFoundError()
            if not self._can_manage_target(scope, document):
                raise DocumentManageForbiddenError()
            targets.append(document)

        # 2. 逐篇判断归档/入库状态并执行重新入库，单篇失败不影响其他文档。
        results: list[IngestResultItem] = []
        for document in targets:
            if document.status == "archived":
                stats = await self._collect_counts(document.doc_id)
                results.append(
                    self._trigger_item(
                        document.doc_id,
                        "skipped",
                        stats,
                        error_message=ARCHIVED_SKIP_MESSAGE,
                    )
                )
                continue
            if document.status == "indexing":
                stats = await self._collect_counts(document.doc_id)
                results.append(
                    self._trigger_item(
                        document.doc_id,
                        "failed",
                        stats,
                        error_message="文档正在入库，请稍后重试",
                    )
                )
                continue

            try:
                loaded, chunker, upload_images = await self._load_for_reingest(document, scope)
                ingest_result = await self._pipeline.ingest(
                    loaded,
                    chunker,
                    force=request.force,
                    upload_images=upload_images,
                )
            except Exception as exc:
                logger.error(
                    "文档重新入库失败 doc_id=%s tenant_id=%s error_type=%s",
                    document.doc_id,
                    scope.tenant_id,
                    type(exc).__name__,
                )
                stats = await self._collect_counts_safely(document.doc_id)
                results.append(
                    self._trigger_item(
                        document.doc_id,
                        "failed",
                        stats,
                        error_message=FAILED_INGEST_MESSAGE,
                    )
                )
                continue

            if ingest_result.status == "skipped":
                stats = await self._collect_counts(document.doc_id)
            else:
                stats = IngestStats(
                    parent_count=ingest_result.parent_count,
                    child_count=ingest_result.child_count,
                    image_count=ingest_result.image_count,
                )
            results.append(
                self._trigger_item(
                    document.doc_id,
                    ingest_result.status,
                    stats,
                    error_message=None,
                )
            )

        # 3. 汇总逐篇结果。
        return TriggerIngestResponse(
            total=len(results),
            indexed=sum(1 for item in results if item.status == "indexed"),
            skipped=sum(1 for item in results if item.status == "skipped"),
            failed=sum(1 for item in results if item.status == "failed"),
            results=results,
        )

    @staticmethod
    def _check_upload_permission(scope: AccessScope, source_type: DocumentSourceType) -> None:
        """校验上传来源类型与角色匹配。"""
        # 1. 只有管理员和平台管理员可上传；product_doc 仅平台管理员，SOP/工单仅租户管理员。
        if scope.role not in DOCUMENT_MANAGE_ROLES:
            raise DocumentManageForbiddenError("当前账号无权上传文档")
        if source_type == "product_doc" and scope.role != "platform_admin":
            raise DocumentManageForbiddenError("只有平台管理员可以上传 product_doc")
        if source_type in PRIVATE_SOURCE_TYPES and scope.role != "admin":
            raise DocumentManageForbiddenError("只有当前租户管理员可以上传 SOP 或历史工单")

    @staticmethod
    def _safe_markdown_file_name(raw_name: str | None) -> str:
        """校验上传文件名为 basename 且扩展名为 .md。"""
        # 1. 去掉客户端目录部分，拒绝空名和非法标记，并检查扩展名。
        if not raw_name:
            raise UnsupportedDocumentFileError()
        base_name = raw_name.replace("\\", "/").split("/")[-1].strip()
        if not base_name or base_name in {".", ".."} or "\x00" in base_name:
            raise UnsupportedDocumentFileError()
        if not base_name.lower().endswith(".md"):
            raise UnsupportedDocumentFileError()
        return base_name

    @staticmethod
    def _same_upload_owner(
        existing: Document,
        source_type: DocumentSourceType,
        scope: AccessScope,
    ) -> bool:
        """判断已有 doc_id 是否属于当前上传来源与租户。"""
        # 1. product_doc 必须是全局产品文档；租户文档必须同类型且同租户。
        if source_type == "product_doc":
            return existing.source_type == "product_doc" and existing.tenant_scope == "*"
        return existing.source_type == source_type and existing.tenant_scope == scope.tenant_id

    @staticmethod
    def _can_manage_target(scope: AccessScope, document: Document) -> bool:
        """判断管理员能否删除或重新入库目标文档。"""
        # 1. 平台管理员只管理 product_doc；租户管理员只管理本租户私有文档。
        if scope.role == "platform_admin":
            return document.source_type == "product_doc" and document.tenant_scope == "*"
        return (
            scope.role == "admin"
            and document.source_type in PRIVATE_SOURCE_TYPES
            and document.tenant_scope == scope.tenant_id
        )

    async def _build_image_registry(
        self,
        body: str,
        tenant_scope: str,
    ) -> UploadedImageRegistry:
        """从数据库加载正文引用的已上传图片，构造分块器图片解析器。"""
        # 1. 提取规范化图片 key，并按文档归属范围查询 active 图片资产。
        keys = extract_image_keys(body)
        if not keys:
            return UploadedImageRegistry({})
        assets = await self._repository.get_active_images_by_keys(keys, tenant_scope)

        # 2. 转换为流水线数据模型，并同时兼容历史 storage_key 与新上传的原始文件名。
        by_key: dict[str, ScriptImageAsset] = {}
        for asset in assets:
            if asset.status != "active":
                continue
            metadata = dict(asset.asset_metadata or {})
            script_asset = ScriptImageAsset(
                image_id=asset.image_id,
                storage_key=asset.storage_key,
                source_url=asset.source_url,
                mime_type=asset.mime_type,
                file_size=asset.file_size,
                sha256=asset.sha256,
                width=asset.width,
                height=asset.height,
                status=asset.status,
                tenant_scope=asset.tenant_scope,
                metadata=metadata,
            )
            by_key[asset.storage_key] = script_asset
            file_name = metadata.get("file_name")
            if isinstance(file_name, str) and file_name:
                by_key[file_name] = script_asset

        # 3. 任一图片引用缺失都按入库数据不合法返回 422。
        missing = [key for key in keys if key not in by_key]
        if missing:
            raise IngestionDataInvalidError(f"图片引用不存在或未通过校验：{missing[0]}")
        return UploadedImageRegistry(by_key)

    async def _load_for_reingest(
        self,
        document: Document,
        scope: AccessScope,
    ) -> tuple[LoadedDocument, DocumentChunker, bool]:
        """按文档来源加载原文和图片解析器，返回入库输入与是否上传图片。"""
        # 1. 在线接口上传的文档从对象存储读取原文，图片已存在对象存储。
        if document.doc_metadata.get("uploaded_via_api"):
            if not document.source_path:
                raise IngestionDataInvalidError("文档缺少原文存储路径")
            content = await self._storage.download_bytes(document.source_path)
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise UnsupportedDocumentFileError() from exc
            original_name = str(document.doc_metadata.get("original_file_name") or "upload.md")
            loaded = parse_uploaded_document(
                text,
                document.source_type,  # type: ignore[arg-type]
                scope,
                source_path=document.source_path,
                original_file_name=original_name,
            )
            registry = await self._build_image_registry(loaded.body, document.tenant_scope)
            return loaded, DocumentChunker(registry, self._chunker_config()), False

        # 2. 种子数据集文档从本地数据目录读取，并沿用离线图片上传逻辑。
        data_dir = self._data_dir()
        if not document.source_path:
            raise IngestionDataInvalidError("文档缺少源文件路径")
        path = (data_dir / document.source_path).resolve()
        try:
            path.relative_to(data_dir.resolve())
        except ValueError as exc:
            raise IngestionDataInvalidError("文档源文件路径不合法") from exc
        loaded = load_document(path, document.source_type, data_dir)  # type: ignore[arg-type]
        registry = ImageRegistry(data_dir / "images")
        return loaded, DocumentChunker(registry, self._chunker_config()), True

    async def _collect_counts(self, doc_id: str) -> IngestStats:
        """查询文档当前父块、Milvus 子块和去重图片数量。"""
        # 1. PostgreSQL 提供父块和图片数量，Milvus 实时统计子块数量。
        parent_count, image_count = await self._repository.get_document_counts(doc_id)
        try:
            child_count = await count_child_chunks(self._vector_store, doc_id)
        except Exception as exc:
            logger.error(
                "文档子块数量查询失败 doc_id=%s error_type=%s",
                doc_id,
                type(exc).__name__,
            )
            raise DocumentServiceUnavailableError() from exc
        return IngestStats(
            parent_count=parent_count,
            child_count=child_count,
            image_count=image_count,
        )

    async def _collect_counts_safely(self, doc_id: str) -> IngestStats:
        """失败场景尽力统计数量，向量库异常时回退为 0。"""
        try:
            return await self._collect_counts(doc_id)
        except DocumentServiceUnavailableError:
            return IngestStats(parent_count=0, child_count=0, image_count=0)

    def _chunker_config(self) -> ChunkerConfig:
        """按当前入库配置构建分块参数。"""
        return ChunkerConfig(
            parent_max_chars=self._ingestion.parent_max_chars,
            child_chunk_size=self._ingestion.child_chunk_size,
            child_chunk_overlap=self._ingestion.child_chunk_overlap,
            min_child_chars=self._ingestion.min_child_chars,
        )

    def _data_dir(self) -> Path:
        """解析离线种子数据目录，相对路径以项目根为基准。"""
        data_dir = Path(self._ingestion.data_dir)
        if not data_dir.is_absolute():
            data_dir = PROJECT_ROOT / data_dir
        return data_dir

    async def _delete_storage_safely(self, key: str) -> None:
        """尽力清理对象存储文件，失败只记录异常类型。"""
        try:
            await self._storage.delete(key)
        except StorageError as exc:
            logger.warning("对象存储文件清理失败 error_type=%s", type(exc).__name__)

    @staticmethod
    def _upload_response(
        document: LoadedDocument,
        status: Literal["indexed", "skipped"],
        stats: IngestStats,
    ) -> UploadDocumentResponse:
        """把 LoadedDocument 和入库状态组装为上传响应。"""
        return UploadDocumentResponse(
            doc_id=document.doc_id,
            source_type=document.source_type,
            tenant_scope=document.tenant_scope,
            status=status,
            stats=stats,
        )

    @staticmethod
    def _trigger_item(
        doc_id: str,
        status: Literal["indexed", "skipped", "failed"],
        stats: IngestStats,
        *,
        error_message: str | None,
    ) -> IngestResultItem:
        """构造单篇重新入库结果。"""
        return IngestResultItem(
            doc_id=doc_id,
            status=status,
            parent_count=stats.parent_count,
            child_count=stats.child_count,
            image_count=stats.image_count,
            error_message=error_message,
        )
