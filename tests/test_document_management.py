from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.access import AccessScope
from app.core.config import IngestionSettings
from app.infra.storage import StorageError, StorageNotFoundError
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
from app.modules.documents.management import (
    ARCHIVED_SKIP_MESSAGE,
    FAILED_INGEST_MESSAGE,
    MAX_MARKDOWN_BYTES,
    DocumentManagementService,
)
from app.modules.documents.schemas import (
    TriggerIngestRequest,
    UploadDocumentResponse,
)
from app.modules.documents.upload_content import parse_uploaded_document
from app.rag.models import Document, ImageAsset
from scripts.pipeline import IngestResult
from scripts.utils import sha256_text

PRODUCT_MD = """---
doc_id: prod-new
title: 新功能说明
edition: cloud
topic: workflow
---

## 配置

这是产品文档正文。
"""

SOP_MD = """---
sop_id: sop-new
title: 新排障 SOP
tenant_id: tenant-a
acl_groups: [agent, admin]
edition: cloud
topic: 排障
---

## 处理步骤

1. 检查配置。
"""

TENANT_B_SOP_MD = SOP_MD.replace("tenant_id: tenant-a", "tenant_id: tenant-b")


class _FakePipeline:
    """记录入库调用的流水线替身。"""

    def __init__(
        self,
        result: IngestResult | None = None,
        *,
        error: Exception | None = None,
        run_chunker: bool = False,
    ) -> None:
        self.result = result
        self.error = error
        self.run_chunker = run_chunker
        self.calls: list[dict[str, Any]] = []
        self.chunked = None

    async def ingest(
        self,
        document,
        chunker,
        *,
        force: bool = False,
        upload_images: bool = True,
    ) -> IngestResult:
        """记录参数并返回预设结果或抛出异常。"""
        self.calls.append(
            {
                "doc_id": document.doc_id,
                "source_path": document.source_path,
                "force": force,
                "upload_images": upload_images,
            }
        )
        if self.run_chunker:
            self.chunked = chunker.chunk(document)
        if self.error is not None:
            raise self.error
        return self.result or IngestResult(
            doc_id=document.doc_id,
            status="indexed",
            parent_count=2,
            child_count=5,
            image_count=1,
        )


class _FakeRepository:
    """文档管理测试使用的内存仓储替身。"""

    def __init__(
        self,
        documents: list[Document] | None = None,
        *,
        visible: dict[str, Document] | None = None,
        images: list[ImageAsset] | None = None,
        parent_count: int = 2,
        image_count: int = 1,
    ) -> None:
        self.documents_by_id = {doc.doc_id: doc for doc in documents or []}
        self.visible = self.documents_by_id if visible is None else visible
        self.images = list(images or [])
        self.parent_count = parent_count
        self.image_count = image_count
        self.get_calls: list[tuple[str, AccessScope]] = []
        self.deleted: list[Document] = []
        self.image_calls: list[list[str]] = []

    async def get_document_by_id(self, doc_id: str) -> Document | None:
        """按主键返回文档。"""
        return self.documents_by_id.get(doc_id)

    async def get_document(self, doc_id: str, scope: AccessScope) -> Document | None:
        """记录 ACL 查询并返回可见文档。"""
        self.get_calls.append((doc_id, scope))
        return self.visible.get(doc_id)

    async def get_active_images_by_keys(
        self,
        storage_keys: list[str],
        tenant_scope: str,
    ) -> list[ImageAsset]:
        """返回同归属范围且匹配 key 或原始文件名的 active 图片资产。"""
        self.image_calls.append(list(storage_keys))
        key_set = set(storage_keys)
        return [
            asset
            for asset in self.images
            if asset.tenant_scope == tenant_scope
            and asset.status == "active"
            and (
                asset.storage_key in key_set
                or (asset.asset_metadata or {}).get("file_name") in key_set
            )
        ]

    async def get_document_counts(self, doc_id: str) -> tuple[int, int]:
        """返回预设父块和图片数量。"""
        return self.parent_count, self.image_count

    async def delete_document(self, document: Document) -> None:
        """记录删除文档操作。"""
        self.deleted.append(document)


class _FakeSession:
    """只记录 commit/rollback 的会话替身。"""

    def __init__(self) -> None:
        self.commit_calls = 0
        self.rollback_calls = 0

    async def commit(self) -> None:
        """记录一次事务提交。"""
        self.commit_calls += 1

    async def rollback(self) -> None:
        """记录一次事务回滚。"""
        self.rollback_calls += 1


class _FakeAsyncMilvusClient:
    """提供计数和集合检查的异步 Milvus 客户端替身。"""

    def __init__(self, child_count: int = 3) -> None:
        self.child_count = child_count
        self.queries: list[str | None] = []

    async def has_collection(self, collection_name: str) -> bool:
        """集合始终存在。"""
        return True

    async def query(self, *, collection_name: str, filter: str, output_fields: list[str]):
        """返回预设子块计数。"""
        self.queries.append(filter)
        return [{"count(*)": self.child_count}]


class _FakeVectorStore:
    """记录向量删除表达式的 Milvus 替身。"""

    def __init__(self, child_count: int = 3) -> None:
        self.collection_name = "test_chunks"
        self.aclient = _FakeAsyncMilvusClient(child_count)
        self.delete_exprs: list[str] = []

    async def adelete(self, *, expr: str) -> None:
        """记录按表达式删除向量。"""
        self.delete_exprs.append(expr)


class _FakeStorage:
    """内存版对象存储替身。"""

    def __init__(self, *, upload_error: StorageError | None = None) -> None:
        self.objects: dict[str, bytes] = {}
        self.uploads: list[tuple[str, bytes, str]] = []
        self.deleted: list[str] = []
        self.upload_error = upload_error

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """保存对象或抛出预设异常。"""
        if self.upload_error is not None:
            raise self.upload_error
        self.objects[key] = content
        self.uploads.append((key, content, content_type))

    async def download_bytes(self, key: str) -> bytes:
        """读取对象，缺失时抛出 StorageNotFoundError。"""
        if key not in self.objects:
            raise StorageNotFoundError("对象不存在")
        return self.objects[key]

    async def exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        return key in self.objects

    async def delete(self, key: str) -> None:
        """记录并删除对象。"""
        self.deleted.append(key)
        self.objects.pop(key, None)


def _scope(
    role: str = "admin",
    tenant_id: str = "tenant-a",
    editions: tuple[str, ...] = ("cloud",),
) -> AccessScope:
    """构造测试访问范围。"""
    return AccessScope(tenant_id=tenant_id, role=role, editions=editions)


def _make_document(
    doc_id: str = "sop-new",
    *,
    source_type: str = "sop",
    tenant_scope: str = "tenant-a",
    status: str = "active",
    content_hash: str = "old-hash",
    source_path: str | None = "uploaded-documents/old.md",
    metadata: dict[str, Any] | None = None,
) -> Document:
    """构造文档 ORM 测试对象。"""
    return Document(
        doc_id=doc_id,
        source_type=source_type,
        source_id=doc_id,
        title="测试文档",
        edition="cloud",
        topic="排障",
        tenant_scope=tenant_scope,
        acl_groups=["agent", "admin"],
        source_path=source_path,
        source_url=None,
        source_commit=None,
        content_hash=content_hash,
        status=status,
        doc_metadata=dict(metadata or {}),
        created_at=datetime(2026, 12, 27, 10, 0, 0, tzinfo=UTC),
        updated_at=datetime(2026, 12, 27, 10, 0, 0, tzinfo=UTC),
    )


def _service(
    *,
    repository: _FakeRepository | None = None,
    storage: _FakeStorage | None = None,
    vector_store: _FakeVectorStore | None = None,
    pipeline: _FakePipeline | None = None,
    data_dir: str = "data",
) -> tuple[
    DocumentManagementService,
    _FakeRepository,
    _FakeStorage,
    _FakeVectorStore,
    _FakePipeline,
    _FakeSession,
]:
    """组装带替身的知识库管理服务。"""
    repo = repository or _FakeRepository()
    store = storage or _FakeStorage()
    vector = vector_store or _FakeVectorStore()
    fake_pipeline = pipeline or _FakePipeline()
    session = _FakeSession()
    service = DocumentManagementService(
        session,  # type: ignore[arg-type]
        store,  # type: ignore[arg-type]
        vector,  # type: ignore[arg-type]
        repository=repo,  # type: ignore[arg-type]
        pipeline=fake_pipeline,  # type: ignore[arg-type]
        ingestion=IngestionSettings(data_dir=data_dir),
    )
    return service, repo, store, vector, fake_pipeline, session


def test_parse_uploaded_document_applies_source_rules() -> None:
    """验证 product_doc 强制全局，SOP 强制当前租户与 ACL 校验。"""
    product = parse_uploaded_document(
        PRODUCT_MD,
        "product_doc",
        _scope("platform_admin", "platform", ("cloud", "self-host")),
        source_path="uploaded-documents/p.md",
        original_file_name="p.md",
    )
    assert product.tenant_scope == "*"
    assert product.acl_groups == ["customer", "agent", "admin"]
    assert product.metadata["uploaded_via_api"] is True

    sop = parse_uploaded_document(
        SOP_MD,
        "sop",
        _scope("admin"),
        source_path="uploaded-documents/s.md",
        original_file_name="s.md",
    )
    assert sop.tenant_scope == "tenant-a"
    assert sop.acl_groups == ["agent", "admin"]

    with pytest.raises(DocumentManageForbiddenError):
        parse_uploaded_document(
            TENANT_B_SOP_MD,
            "sop",
            _scope("admin"),
            source_path="uploaded-documents/s.md",
            original_file_name="s.md",
        )
    with pytest.raises(IngestionDataInvalidError):
        parse_uploaded_document(
            SOP_MD.replace("edition: cloud", "edition: self-host"),
            "sop",
            _scope("admin"),
            source_path="uploaded-documents/s.md",
            original_file_name="s.md",
        )


async def test_upload_product_document_by_platform_admin() -> None:
    """验证平台管理员上传 product_doc 并写入临时原文后调用入库流水线。"""
    pipeline = _FakePipeline()
    service, _repo, storage, _vector, _pipeline, _session = _service(pipeline=pipeline)
    scope = _scope("platform_admin", "platform", ("cloud", "self-host"))

    result = await service.upload_document(
        scope,
        "product_doc",
        "new.md",
        PRODUCT_MD.encode("utf-8"),
    )

    assert isinstance(result, UploadDocumentResponse)
    assert result.doc_id == "prod-new"
    assert result.tenant_scope == "*"
    assert result.status == "indexed"
    assert result.stats.model_dump() == {
        "parent_count": 2,
        "child_count": 5,
        "image_count": 1,
    }
    assert len(storage.uploads) == 1
    uploaded_key, _content, _content_type = storage.uploads[0]
    assert uploaded_key.startswith("uploaded-documents/")
    assert uploaded_key.endswith(".md")
    assert pipeline.calls == [
        {
            "doc_id": "prod-new",
            "source_path": uploaded_key,
            "force": False,
            "upload_images": False,
        }
    ]


async def test_upload_document_resolves_uploaded_image_asset() -> None:
    """验证正文图片能解析为已上传图片资产并传入分块器。"""
    markdown = PRODUCT_MD.replace(
        "这是产品文档正文。",
        "这是产品文档正文。\n\n![示意图](../images/demo.png)",
    )
    asset = ImageAsset(
        image_id="img_demo",
        storage_key="uploads/global/img_demo.png",
        tenant_scope="*",
        mime_type="image/png",
        file_size=3,
        sha256="a" * 64,
        status="active",
        asset_metadata={"file_name": "demo.png"},
    )
    pipeline = _FakePipeline(run_chunker=True)
    repo = _FakeRepository(images=[asset])
    service, _repo, _storage, _vector, _pipeline, _session = _service(
        repository=repo,
        pipeline=pipeline,
    )

    await service.upload_document(
        _scope("platform_admin", "platform", ("cloud", "self-host")),
        "product_doc",
        "new.md",
        markdown.encode("utf-8"),
    )

    assert repo.image_calls == [["demo.png"]]
    assert pipeline.chunked is not None
    assert list(pipeline.chunked.image_assets) == ["img_demo"]
    uploaded_asset = pipeline.chunked.image_assets["img_demo"]
    assert uploaded_asset.metadata == {"file_name": "demo.png"}
    assert uploaded_asset.tenant_scope == "*"


async def test_upload_tenant_document_rejects_other_tenant_image() -> None:
    """验证租户文档不能引用其他租户的图片资产。"""
    markdown = SOP_MD.replace(
        "1. 检查配置。",
        "1. 检查配置。\n\n![示意图](../images/demo.png)",
    )
    asset = ImageAsset(
        image_id="img_other",
        storage_key="uploads/tenants/tenant-b/img_other.png",
        tenant_scope="tenant-b",
        mime_type="image/png",
        file_size=3,
        sha256="b" * 64,
        status="active",
        asset_metadata={"file_name": "demo.png"},
    )
    repo = _FakeRepository(images=[asset])
    service, *_ = _service(repository=repo)

    with pytest.raises(IngestionDataInvalidError) as exc_info:
        await service.upload_document(
            _scope("admin", "tenant-a"),
            "sop",
            "sop.md",
            markdown.encode("utf-8"),
        )

    assert "demo.png" in exc_info.value.message


@pytest.mark.parametrize(
    ("role", "tenant_id", "source_type", "message"),
    [
        ("agent", "tenant-a", "sop", "当前账号无权上传文档"),
        ("admin", "tenant-a", "product_doc", "只有平台管理员可以上传 product_doc"),
        ("platform_admin", "platform", "sop", "只有当前租户管理员可以上传 SOP 或历史工单"),
    ],
)
async def test_upload_document_enforces_role_and_source_type(
    role: str,
    tenant_id: str,
    source_type: str,
    message: str,
) -> None:
    """验证普通角色、租户管理员和平台管理员的上传边界。"""
    service, *_ = _service()
    with pytest.raises(DocumentManageForbiddenError) as exc_info:
        await service.upload_document(
            _scope(role, tenant_id),
            source_type,  # type: ignore[arg-type]
            "demo.md",
            SOP_MD.encode("utf-8"),
        )
    assert exc_info.value.message == message


async def test_upload_document_validates_file_format_and_size() -> None:
    """验证扩展名、UTF-8、大小和 frontmatter 错误映射。"""
    service, *_ = _service()
    with pytest.raises(UnsupportedDocumentFileError):
        await service.upload_document(_scope(), "sop", "demo.txt", SOP_MD.encode())
    with pytest.raises(UnsupportedDocumentFileError):
        await service.upload_document(_scope(), "sop", "demo.md", b"\xff\xfe")
    with pytest.raises(DocumentFileTooLargeError):
        await service.upload_document(
            _scope(),
            "sop",
            "demo.md",
            b"x" * (MAX_MARKDOWN_BYTES + 1),
        )
    with pytest.raises(IngestionDataInvalidError):
        await service.upload_document(
            _scope(),
            "sop",
            "demo.md",
            "没有 frontmatter".encode(),
        )


async def test_upload_document_rejects_missing_image_reference() -> None:
    """验证引用未上传图片返回 422 INGESTION_DATA_INVALID。"""
    markdown = PRODUCT_MD.replace(
        "这是产品文档正文。",
        "![示意图](../images/missing.png)",
    )
    service, *_ = _service()
    with pytest.raises(IngestionDataInvalidError) as exc_info:
        await service.upload_document(
            _scope("platform_admin", "platform", ("cloud", "self-host")),
            "product_doc",
            "new.md",
            markdown.encode("utf-8"),
        )
    assert exc_info.value.code == "INGESTION_DATA_INVALID"


async def test_upload_document_skips_unchanged_content() -> None:
    """验证同租户同类型同内容上传返回 skipped 且不写原文、不调用流水线。"""
    content = SOP_MD.encode("utf-8")
    existing = _make_document(content_hash=sha256_text(SOP_MD))
    repo = _FakeRepository([existing], parent_count=4, image_count=2)
    pipeline = _FakePipeline()
    service, _repo, storage, _vector, _pipeline, _session = _service(
        repository=repo,
        pipeline=pipeline,
    )

    result = await service.upload_document(_scope(), "sop", "sop.md", content)

    assert result.status == "skipped"
    assert result.stats.model_dump() == {
        "parent_count": 4,
        "child_count": 3,
        "image_count": 2,
    }
    assert storage.uploads == []
    assert pipeline.calls == []


async def test_upload_document_rejects_archived_document() -> None:
    """验证已归档文档上传返回 409，不会静默解除归档。"""
    existing = _make_document(status="archived")
    repo = _FakeRepository([existing])
    pipeline = _FakePipeline()
    service, _repo, storage, _vector, _pipeline, _session = _service(
        repository=repo,
        pipeline=pipeline,
    )

    with pytest.raises(DocumentConflictError) as exc_info:
        await service.upload_document(
            _scope(),
            "sop",
            "sop.md",
            SOP_MD.encode("utf-8"),
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "DOCUMENT_CONFLICT"
    assert exc_info.value.message == "文档已归档，请先恢复后再上传"
    assert pipeline.calls == []
    assert storage.uploads == []


async def test_upload_document_rejects_doc_id_owned_by_other_tenant() -> None:
    """验证 doc_id 已属于其他租户返回 409 DOCUMENT_CONFLICT。"""
    existing = _make_document(tenant_scope="tenant-b")
    repo = _FakeRepository([existing])
    service, *_ = _service(repository=repo)

    with pytest.raises(DocumentConflictError) as exc_info:
        await service.upload_document(
            _scope(),
            "sop",
            "sop.md",
            SOP_MD.encode("utf-8"),
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "DOCUMENT_CONFLICT"


async def test_upload_document_cleans_temp_file_when_pipeline_fails() -> None:
    """验证流水线失败返回 502，清理临时原文且不泄漏内部错误。"""
    pipeline = _FakePipeline(error=RuntimeError("secret local path C:\\data"))
    service, _repo, storage, _vector, _pipeline, _session = _service(pipeline=pipeline)

    with pytest.raises(IngestionFailedError) as exc_info:
        await service.upload_document(
            _scope("platform_admin", "platform", ("cloud", "self-host")),
            "product_doc",
            "new.md",
            PRODUCT_MD.encode("utf-8"),
        )

    assert exc_info.value.status_code == 502
    assert "secret" not in exc_info.value.message
    assert len(storage.uploads) == 1
    assert storage.deleted == [storage.uploads[0][0]]


async def test_upload_document_cleans_new_file_when_storage_fails() -> None:
    """验证对象存储写入失败返回 503 且不调用流水线。"""
    storage = _FakeStorage(upload_error=StorageError("secret endpoint"))
    pipeline = _FakePipeline()
    service, _repo, _storage, _vector, _pipeline, _session = _service(
        storage=storage,
        pipeline=pipeline,
    )

    with pytest.raises(DocumentServiceUnavailableError) as exc_info:
        await service.upload_document(
            _scope("platform_admin", "platform", ("cloud", "self-host")),
            "product_doc",
            "new.md",
            PRODUCT_MD.encode("utf-8"),
        )
    assert exc_info.value.status_code == 503
    assert "secret" not in exc_info.value.message
    assert pipeline.calls == []


async def test_delete_document_rules_and_cleanup() -> None:
    """验证平台管理员仅删除 product_doc，租户管理员仅删除本租户私有文档。"""
    product = _make_document(
        "prod-1",
        source_type="product_doc",
        tenant_scope="*",
        source_path="uploaded-documents/prod-1.md",
        metadata={"uploaded_via_api": True},
    )
    private = _make_document(
        "sop-1",
        source_type="sop",
        tenant_scope="tenant-a",
        source_path="uploaded-documents/sop-1.md",
        metadata={"uploaded_via_api": True},
    )
    repo = _FakeRepository([product, private])
    service, _repo, storage, vector, _pipeline, session = _service(repository=repo)
    platform_scope = _scope("platform_admin", "platform", ("cloud", "self-host"))

    await service.delete_document("prod-1", platform_scope)
    assert repo.deleted == [product]
    assert vector.delete_exprs == ['doc_id == "prod-1"']
    assert storage.deleted == ["uploaded-documents/prod-1.md"]
    assert session.commit_calls == 1

    with pytest.raises(DocumentManageForbiddenError):
        await service.delete_document("sop-1", platform_scope)
    with pytest.raises(DocumentManageForbiddenError):
        await service.delete_document("prod-1", _scope("admin"))

    await service.delete_document("sop-1", _scope("admin"))
    assert repo.deleted[-1] is private
    assert session.commit_calls == 2


async def test_delete_document_not_found_and_indexing_conflict() -> None:
    """验证删除不存在返回 404，入库中文档返回 409。"""
    repo = _FakeRepository([])
    service, *_ = _service(repository=repo)
    with pytest.raises(DocumentNotFoundError):
        await service.delete_document("missing", _scope("admin"))

    indexing = _make_document(status="indexing")
    repo_indexing = _FakeRepository([indexing])
    service_indexing, *_ = _service(repository=repo_indexing)
    with pytest.raises(DocumentConflictError):
        await service_indexing.delete_document("sop-new", _scope("admin"))


async def test_delete_document_maps_vector_failure() -> None:
    """验证向量删除失败返回 503 并回滚数据库删除。"""
    private = _make_document("sop-new")
    repo = _FakeRepository([private])

    class _FailingVectorStore(_FakeVectorStore):
        async def adelete(self, *, expr: str) -> None:
            raise RuntimeError("milvus secret")

    service, _repo, _storage, _vector, _pipeline, session = _service(
        repository=repo,
        vector_store=_FailingVectorStore(),
    )
    with pytest.raises(DocumentServiceUnavailableError) as exc_info:
        await service.delete_document("sop-new", _scope("admin"))
    assert exc_info.value.status_code == 503
    assert "milvus secret" not in exc_info.value.message
    assert repo.deleted == [private]
    assert session.commit_calls == 0
    assert session.rollback_calls == 1


async def test_trigger_ingest_reingests_uploaded_document() -> None:
    """验证租户管理员重新入库本租户在线上传文档。"""
    content = SOP_MD.encode("utf-8")
    document = _make_document(
        metadata={
            "uploaded_via_api": True,
            "original_file_name": "sop.md",
        }
    )
    storage = _FakeStorage()
    storage.objects["uploaded-documents/old.md"] = content
    repo = _FakeRepository([document])
    service, _repo, _storage, _vector, pipeline, _session = _service(
        repository=repo,
        storage=storage,
    )

    result = await service.trigger_ingest(
        _scope("admin"),
        TriggerIngestRequest(doc_ids=["sop-new"], force=True),
    )

    assert result.total == 1
    assert result.indexed == 1
    assert result.results[0].status == "indexed"
    assert pipeline.calls[0]["upload_images"] is False
    assert pipeline.calls[0]["force"] is True


async def test_trigger_ingest_skips_archived_and_enforces_target_rules() -> None:
    """验证归档文档跳过；平台管理员不能重新入库租户私有文档。"""
    archived = _make_document(status="archived")
    private = _make_document(
        "sop-new",
        metadata={"uploaded_via_api": True, "original_file_name": "sop.md"},
    )
    product = _make_document("prod-1", source_type="product_doc", tenant_scope="*")
    repo = _FakeRepository([archived, private, product])
    storage = _FakeStorage()
    storage.objects["uploaded-documents/old.md"] = SOP_MD.encode("utf-8")
    service, _repo, _storage, _vector, pipeline, _session = _service(
        repository=repo,
        storage=storage,
    )

    result = await service.trigger_ingest(
        _scope("admin"),
        TriggerIngestRequest(doc_ids=["sop-new"]),
    )
    assert result.results[0].status == "indexed"

    archived_repo = _FakeRepository([archived])
    archived_service, *_ = _service(repository=archived_repo)
    archived_result = await archived_service.trigger_ingest(
        _scope("admin"),
        TriggerIngestRequest(doc_ids=["sop-new"]),
    )
    assert archived_result.skipped == 1
    assert archived_result.results[0].error_message == ARCHIVED_SKIP_MESSAGE
    assert pipeline.calls == [
        {
            "doc_id": "sop-new",
            "source_path": "uploaded-documents/old.md",
            "force": False,
            "upload_images": False,
        }
    ]

    platform_scope = _scope("platform_admin", "platform", ("cloud", "self-host"))
    with pytest.raises(DocumentManageForbiddenError):
        await service.trigger_ingest(
            platform_scope,
            TriggerIngestRequest(doc_ids=["sop-new"]),
        )
    with pytest.raises(DocumentManageForbiddenError):
        await service.trigger_ingest(
            _scope("admin"),
            TriggerIngestRequest(doc_ids=["prod-1"]),
        )
    with pytest.raises(DocumentNotFoundError):
        await service.trigger_ingest(
            _scope("admin"),
            TriggerIngestRequest(doc_ids=["missing"]),
        )


async def test_trigger_ingest_marks_pipeline_failure_per_item() -> None:
    """验证单篇流水线失败只标记 failed 且返回脱敏错误。"""
    document = _make_document()
    repo = _FakeRepository([document])
    pipeline = _FakePipeline(error=RuntimeError("embedding secret"))
    storage = _FakeStorage()
    storage.objects["uploaded-documents/old.md"] = SOP_MD.encode("utf-8")
    service, _repo, _storage, _vector, _pipeline, _session = _service(
        repository=repo,
        storage=storage,
        pipeline=pipeline,
    )

    result = await service.trigger_ingest(
        _scope("admin"),
        TriggerIngestRequest(doc_ids=["sop-new"]),
    )

    assert result.failed == 1
    assert result.results[0].status == "failed"
    assert result.results[0].error_message == FAILED_INGEST_MESSAGE
    assert "secret" not in (result.results[0].error_message or "")


def test_trigger_ingest_request_validates_ids() -> None:
    """验证 doc_ids 去空白后拒绝空值和重复值。"""
    request = TriggerIngestRequest(doc_ids=[" sop-a ", "sop-b"])
    assert request.doc_ids == ["sop-a", "sop-b"]
    with pytest.raises(ValidationError):
        TriggerIngestRequest(doc_ids=[])
    with pytest.raises(ValidationError):
        TriggerIngestRequest(doc_ids=["sop-a", " sop-a "])
    with pytest.raises(ValidationError):
        TriggerIngestRequest(doc_ids=["  "])
