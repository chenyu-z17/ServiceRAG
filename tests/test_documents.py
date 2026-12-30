from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

import app.rag as rag
from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.documents.exceptions import (
    DocumentNotFoundError,
    DocumentServiceUnavailableError,
    DocumentViewForbiddenError,
)
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.router import get_vector_store
from app.modules.documents.router import router as documents_router
from app.modules.documents.schemas import (
    DocumentDetailResponse,
    DocumentSummary,
    UpdateDocumentStatusRequest,
)
from app.modules.documents.service import DocumentService
from app.rag.acl import build_document_acl_conditions
from app.rag.models import Document
from app.rag.vector_store import count_child_chunks

TEST_SCOPE = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))


class _FakeResult:
    """模拟 SQLAlchemy Result 的 scalars().all() 方法。"""

    def __init__(self, rows: list[Document] | None = None) -> None:
        self._rows = list(rows or [])

    def scalars(self) -> _FakeResult:
        """返回自身以模拟 scalars()。"""
        return self

    def all(self) -> list[Document]:
        """返回预设文档行。"""
        return self._rows

    def scalar_one_or_none(self) -> Document | None:
        """返回单条文档或 None。"""
        return self._rows[0] if self._rows else None


class _FakeSession:
    """记录执行的 SQL 并返回预设查询结果的会话替身。"""

    def __init__(
        self,
        total: int = 1,
        rows: list[Document] | None = None,
        scalar_results: list[int] | None = None,
    ) -> None:
        self.total = total
        self.rows = list(rows or [])
        self.scalar_results = list(scalar_results) if scalar_results is not None else None
        self.scalar_statements: list[Any] = []
        self.execute_statements: list[Any] = []
        self.flush_calls = 0
        self.refresh_calls: list[Any] = []
        self.commit_calls = 0

    async def scalar(self, statement: Any) -> int:
        """记录 count 查询并返回预设总数或按调用顺序返回的计数。"""
        self.scalar_statements.append(statement)
        if self.scalar_results is not None:
            return self.scalar_results[len(self.scalar_statements) - 1]
        return self.total

    async def execute(self, statement: Any) -> _FakeResult:
        """记录分页或详情查询并返回预设行。"""
        self.execute_statements.append(statement)
        return _FakeResult(self.rows)

    async def flush(self) -> None:
        """记录一次 flush 调用。"""
        self.flush_calls += 1

    async def refresh(self, instance: Any) -> None:
        """记录一次 refresh 对象调用。"""
        self.refresh_calls.append(instance)

    async def commit(self) -> None:
        """记录一次事务提交。"""
        self.commit_calls += 1


class _FakeAsyncMilvusClient:
    """模拟 AsyncMilvusClient 的集合存在检查和计数查询。"""

    def __init__(
        self,
        *,
        rows: list[dict[str, int]] | None = None,
        collection_exists: bool = True,
        error: Exception | None = None,
    ) -> None:
        self.rows = list(rows or [])
        self.collection_exists = collection_exists
        self.error = error
        self.collection_calls: list[str] = []
        self.queries: list[dict[str, Any]] = []

    async def has_collection(self, collection_name: str) -> bool:
        """记录集合检查并返回预设结果。"""
        self.collection_calls.append(collection_name)
        return self.collection_exists

    async def query(
        self,
        *,
        collection_name: str,
        filter: str,
        output_fields: list[str],
    ) -> list[dict[str, int]]:
        """记录查询参数并返回预设计数结果或抛出预设异常。"""
        self.queries.append(
            {
                "collection_name": collection_name,
                "filter": filter,
                "output_fields": output_fields,
            }
        )
        if self.error is not None:
            raise self.error
        return self.rows


class _FakeVectorStore:
    """供文档详情测试使用的 Milvus 向量库替身。"""

    def __init__(
        self,
        *,
        child_count: int | None = 12,
        collection_exists: bool = True,
        error: Exception | None = None,
    ) -> None:
        self.collection_name = "test_chunks"
        rows = None if child_count is None else [{"count(*)": child_count}]
        self.aclient = _FakeAsyncMilvusClient(
            rows=rows,
            collection_exists=collection_exists,
            error=error,
        )


class _FakeRepository:
    """供 DocumentService 单元测试使用的仓储替身。"""

    def __init__(
        self,
        documents: list[Document] | None = None,
        total: int = 0,
        *,
        document: Document | None = None,
        parent_count: int = 0,
        image_count: int = 0,
    ) -> None:
        self.documents = list(documents or [])
        self.total = total
        self.document = document
        self.parent_count = parent_count
        self.image_count = image_count
        self.calls: list[dict[str, Any]] = []
        self.detail_calls: list[dict[str, Any]] = []
        self.update_calls: list[dict[str, Any]] = []
        self.count_calls: list[str] = []

    async def list_documents(
        self,
        scope: AccessScope,
        *,
        page: int,
        page_size: int,
        source_type: str | None = None,
        status: str | None = None,
        q: str | None = None,
    ) -> tuple[list[Document], int]:
        """记录调用参数并返回预设结果。"""
        self.calls.append(
            {
                "scope": scope,
                "page": page,
                "page_size": page_size,
                "source_type": source_type,
                "status": status,
                "q": q,
            }
        )
        return self.documents, self.total

    async def get_document(self, doc_id: str, scope: AccessScope) -> Document | None:
        """记录详情查询并返回预设文档。"""
        self.detail_calls.append({"doc_id": doc_id, "scope": scope})
        return self.document

    async def update_status(self, document: Document, status: str) -> Document:
        """记录状态更新并修改文档对象。"""
        self.update_calls.append({"doc_id": document.doc_id, "status": status})
        document.status = status
        return document

    async def get_document_counts(self, doc_id: str) -> tuple[int, int]:
        """记录计数查询并返回预设父块和图片数量。"""
        self.count_calls.append(doc_id)
        return self.parent_count, self.image_count


def _make_document(
    doc_id: str = "sop-a-new-001",
    *,
    source_type: str = "sop",
    title: str = "应用无法运行或 API 返回 429",
    edition: str = "cloud",
    topic: str = "运行限制",
    tenant_scope: str = "tenant-a",
    acl_groups: list[str] | None = None,
    status: str = "active",
    updated_at: datetime | None = None,
) -> Document:
    """构造文档测试对象。"""
    return Document(
        doc_id=doc_id,
        source_type=source_type,
        source_id=doc_id,
        title=title,
        edition=edition,
        topic=topic,
        tenant_scope=tenant_scope,
        acl_groups=list(acl_groups or ["agent", "admin"]),
        source_path=f"docs/{doc_id}.md",
        source_url=None,
        source_commit=None,
        content_hash="hash",
        status=status,
        doc_metadata={"internal": "should-not-leak"},
        created_at=datetime(2026, 12, 26, 9, 59, 59, tzinfo=UTC),
        updated_at=updated_at or datetime(2026, 12, 26, 10, 0, 5, tzinfo=UTC),
    )


def _make_current_user(
    *,
    role: str = "agent",
    tenant_id: str = "tenant-a",
    editions: tuple[str, ...] = ("cloud",),
) -> CurrentUser:
    """构造服务端认证上下文中的当前用户。"""
    return CurrentUser(
        user_id=2,
        username=f"{role}-{tenant_id}",
        email=f"{role}-{tenant_id}@example.com",
        display_name="Test User",
        avatar_key=None,
        tenant_id=tenant_id,
        role=role,
        editions=editions,
    )


def _build_client(
    *,
    current_user: CurrentUser | None = None,
    session: Any = None,
    vector_store: Any = None,
    override_auth: bool = True,
    override_vector_store: bool = True,
) -> TestClient:
    """构造仅挂载文档路由的轻量 FastAPI 测试客户端。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(documents_router)

    fake_session = session or _FakeSession(total=1, rows=[_make_document()])
    fake_vector_store = vector_store or _FakeVectorStore()

    async def fake_current_user() -> CurrentUser:
        """返回预设当前用户。"""
        return current_user or _make_current_user()

    async def fake_session_dependency() -> AsyncIterator[Any]:
        """产出预设数据库会话替身。"""
        yield fake_session

    async def fake_vector_store_dependency() -> Any:
        """返回预设 Milvus 向量库替身。"""
        return fake_vector_store

    test_app.dependency_overrides[get_session] = fake_session_dependency
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    if override_vector_store:
        test_app.dependency_overrides[get_vector_store] = fake_vector_store_dependency
    return TestClient(test_app)


def test_build_document_acl_conditions_matches_scope() -> None:
    """验证 PostgreSQL ACL 条件包含租户、角色和版本过滤。"""
    scope = AccessScope(
        tenant_id="tenant-a",
        role="agent",
        editions=("cloud", "self-host"),
    )
    statement = select(Document).where(*build_document_acl_conditions(scope))
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)

    assert "documents.tenant_scope IN" in sql
    assert "ANY (documents.acl_groups)" in sql
    assert "documents.edition IN" in sql
    params: list[Any] = []
    for value in compiled.params.values():
        if isinstance(value, (list, tuple)):
            params.extend(value)
        else:
            params.append(value)
    assert "tenant-a" in params
    assert "*" in params
    assert "agent" in params
    assert "cloud" in params
    assert "self-host" in params
    assert "both" in params


async def test_repository_applies_filters_escaping_sorting_and_pagination() -> None:
    """验证仓储拼接 ACL、筛选、LIKE 转义、排序和分页。"""
    documents = [_make_document()]
    session = _FakeSession(total=3, rows=documents)
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    rows, total = await repository.list_documents(
        TEST_SCOPE,
        page=2,
        page_size=10,
        source_type="sop",
        status="active",
        q=" 429%_ ",
    )

    assert rows == documents
    assert total == 3
    assert len(session.scalar_statements) == 1
    assert len(session.execute_statements) == 1

    count_stmt = session.scalar_statements[0]
    count_compiled = count_stmt.compile(dialect=postgresql.dialect())
    count_sql = str(count_compiled)
    assert "documents.source_type =" in count_sql
    assert "documents.status =" in count_sql
    assert "documents.title ILIKE" in count_sql
    assert "documents.doc_id ILIKE" in count_sql
    assert "ESCAPE" in count_sql
    assert "%429\\%\\_%" in count_compiled.params.values()

    page_stmt = session.execute_statements[0]
    page_compiled = page_stmt.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )
    page_sql = str(page_compiled)
    assert "ORDER BY documents.updated_at DESC, documents.doc_id ASC" in page_sql
    assert "LIMIT 10 OFFSET 10" in page_sql


async def test_repository_returns_empty_without_page_query_when_total_zero() -> None:
    """验证总数为零时不执行分页查询。"""
    session = _FakeSession(total=0, rows=[])
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    rows, total = await repository.list_documents(TEST_SCOPE, page=1, page_size=20)

    assert rows == []
    assert total == 0
    assert len(session.scalar_statements) == 1
    assert session.execute_statements == []


async def test_document_service_forbids_customer_role() -> None:
    """验证 customer 访问文档列表返回 403 FORBIDDEN。"""
    repository = _FakeRepository()
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )
    scope = AccessScope(tenant_id="tenant-a", role="customer", editions=("cloud",))

    with pytest.raises(DocumentViewForbiddenError) as exc_info:
        await service.list_documents(scope)

    error = exc_info.value
    assert error.status_code == 403
    assert error.code == "FORBIDDEN"
    assert error.message == "当前账号无权查看文档列表"
    assert repository.calls == []


async def test_document_service_maps_summaries_and_pagination() -> None:
    """验证服务层传递筛选参数、返回分页结构且不泄漏内部字段。"""
    document = _make_document()
    repository = _FakeRepository([document], total=1)
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    result = await service.list_documents(
        TEST_SCOPE,
        page=2,
        page_size=10,
        source_type="sop",
        status="active",
        q=" 429 ",
    )

    assert isinstance(result, PageResult)
    assert result.page == 2
    assert result.page_size == 10
    assert result.total == 1
    assert repository.calls == [
        {
            "scope": TEST_SCOPE,
            "page": 2,
            "page_size": 10,
            "source_type": "sop",
            "status": "active",
            "q": " 429 ",
        }
    ]
    item = result.items[0]
    assert isinstance(item, DocumentSummary)
    dumped = item.model_dump(mode="json")
    assert dumped == {
        "doc_id": "sop-a-new-001",
        "source_type": "sop",
        "title": "应用无法运行或 API 返回 429",
        "edition": "cloud",
        "topic": "运行限制",
        "tenant_scope": "tenant-a",
        "acl_groups": ["agent", "admin"],
        "status": "active",
        "created_at": "2026-12-26T09:59:59Z",
        "updated_at": "2026-12-26T10:00:05Z",
    }
    for hidden in ("source_id", "source_path", "content_hash", "metadata"):
        assert hidden not in dumped


@pytest.mark.parametrize("role", ["agent", "admin", "platform_admin"])
def test_documents_endpoint_returns_page_result(role: str) -> None:
    """验证 agent、admin 和 platform_admin 均可获取文档列表分页结果。"""
    session = _FakeSession(total=1, rows=[_make_document()])
    client = _build_client(
        current_user=_make_current_user(role=role),
        session=session,
    )

    response = client.get(
        "/api/v1/documents?page=1&page_size=20&source_type=sop&status=active&q=429"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["data"]["page"] == 1
    assert body["data"]["page_size"] == 20
    assert body["data"]["total"] == 1
    item = body["data"]["items"][0]
    assert item["doc_id"] == "sop-a-new-001"
    assert item["acl_groups"] == ["agent", "admin"]
    assert "content_hash" not in item
    assert "source_path" not in item
    assert len(session.scalar_statements) == 1
    assert len(session.execute_statements) == 1


def test_documents_endpoint_forbids_customer_and_requires_login() -> None:
    """验证 customer 返回 403，未登录返回 401。"""
    customer_client = _build_client(
        current_user=_make_current_user(role="customer"),
    )
    forbidden = customer_client.get("/api/v1/documents")
    assert forbidden.status_code == 403
    assert forbidden.json() == {
        "code": "FORBIDDEN",
        "message": "当前账号无权查看文档列表",
        "data": None,
    }

    unauthenticated = _build_client(override_auth=False)
    unauthorized = unauthenticated.get("/api/v1/documents")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("source_type=unknown", "source_type"),
        ("status=pending", "status"),
        (f"q={'x' * 101}", "q"),
        ("page=0", "page"),
        ("page=10001", "page"),
        ("page_size=0", "page_size"),
        ("page_size=101", "page_size"),
    ],
)
def test_documents_endpoint_validates_query_params(query: str, field: str) -> None:
    """验证非法查询参数返回 422 且错误字段路径可定位。"""
    client = _build_client()

    response = client.get(f"/api/v1/documents?{query}")

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["data"]["errors"][0]["field"] == field


async def test_repository_get_document_applies_acl() -> None:
    """验证单文档查询同时按 doc_id 和服务端 ACL 过滤。"""
    document = _make_document()
    session = _FakeSession(rows=[document])
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    result = await repository.get_document("sop-a-new-001", TEST_SCOPE)

    assert result is document
    assert len(session.execute_statements) == 1
    compiled = session.execute_statements[0].compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "documents.doc_id =" in sql
    assert "documents.tenant_scope IN" in sql
    assert "ANY (documents.acl_groups)" in sql
    assert "documents.edition IN" in sql
    assert "sop-a-new-001" in compiled.params.values()


async def test_repository_get_document_returns_none_when_inaccessible() -> None:
    """验证文档不存在或无权访问时仓储返回 None。"""
    session = _FakeSession(rows=[])
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    result = await repository.get_document("missing-doc", TEST_SCOPE)

    assert result is None


async def test_repository_get_document_counts_queries_parent_and_distinct_images() -> None:
    """验证父块按 parent_chunks 计数，图片按 image_id 去重计数。"""
    session = _FakeSession(scalar_results=[4, 2])
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    parent_count, image_count = await repository.get_document_counts("sop-a-new-001")

    assert (parent_count, image_count) == (4, 2)
    assert len(session.scalar_statements) == 2
    parent_sql = str(session.scalar_statements[0].compile(dialect=postgresql.dialect()))
    image_sql = str(session.scalar_statements[1].compile(dialect=postgresql.dialect()))
    assert "parent_chunks" in parent_sql
    assert "parent_chunks.doc_id =" in parent_sql
    assert "distinct(document_images.image_id)" in image_sql.lower()
    assert "document_images.image_id" in image_sql
    assert "document_images.doc_id =" in image_sql


async def test_count_child_chunks_queries_milvus_with_json_filter() -> None:
    """验证子块计数使用 JSON 转义过滤表达式并读取 count(*) 结果。"""
    vector_store = _FakeVectorStore(child_count=12)

    count = await count_child_chunks(
        vector_store,  # type: ignore[arg-type]
        'doc-"x"',
    )

    assert count == 12
    assert vector_store.aclient.collection_calls == ["test_chunks"]
    assert vector_store.aclient.queries == [
        {
            "collection_name": "test_chunks",
            "filter": 'doc_id == "doc-\\"x\\""',
            "output_fields": ["count(*)"],
        }
    ]


async def test_count_child_chunks_returns_zero_when_collection_or_rows_missing() -> None:
    """验证集合不存在或查询结果为空时子块数量为 0。"""
    missing_collection = _FakeVectorStore(collection_exists=False)
    empty_rows = _FakeVectorStore(child_count=None)

    assert await count_child_chunks(missing_collection, "sop-a-new-001") == 0  # type: ignore[arg-type]
    assert missing_collection.aclient.queries == []
    assert await count_child_chunks(empty_rows, "sop-a-new-001") == 0  # type: ignore[arg-type]


async def test_document_service_detail_forbids_customer_role() -> None:
    """验证 customer 请求文档详情返回 403 且不查询仓储。"""
    repository = _FakeRepository(document=_make_document())
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )
    scope = AccessScope(tenant_id="tenant-a", role="customer", editions=("cloud",))

    with pytest.raises(DocumentViewForbiddenError) as exc_info:
        await service.get_document_detail(
            "sop-a-new-001",
            scope,
            _FakeVectorStore(),  # type: ignore[arg-type]
        )

    assert exc_info.value.status_code == 403
    assert repository.detail_calls == []


async def test_document_service_detail_raises_not_found_when_inaccessible() -> None:
    """验证文档不存在或不在 ACL 范围时抛出 404。"""
    repository = _FakeRepository(document=None)
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    with pytest.raises(DocumentNotFoundError) as exc_info:
        await service.get_document_detail(
            "missing-doc",
            TEST_SCOPE,
            _FakeVectorStore(),  # type: ignore[arg-type]
        )

    error = exc_info.value
    assert error.status_code == 404
    assert error.code == "DOCUMENT_NOT_FOUND"
    assert error.message == "文档不存在或不在当前权限范围内"
    assert repository.detail_calls == [{"doc_id": "missing-doc", "scope": TEST_SCOPE}]
    assert repository.count_calls == []


async def test_document_service_detail_returns_metadata_and_counts() -> None:
    """验证详情响应包含来源链接和三类数量且不泄漏内部字段。"""
    document = _make_document()
    document.source_url = "https://example.com/docs/sop-a-new-001"
    repository = _FakeRepository(document=document, parent_count=4, image_count=2)
    vector_store = _FakeVectorStore(child_count=12)
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    result = await service.get_document_detail(
        "sop-a-new-001",
        TEST_SCOPE,
        vector_store,  # type: ignore[arg-type]
    )

    assert isinstance(result, DocumentDetailResponse)
    dumped = result.model_dump(mode="json")
    assert dumped == {
        "document": {
            "doc_id": "sop-a-new-001",
            "source_type": "sop",
            "title": "应用无法运行或 API 返回 429",
            "edition": "cloud",
            "topic": "运行限制",
            "tenant_scope": "tenant-a",
            "acl_groups": ["agent", "admin"],
            "status": "active",
            "created_at": "2026-12-26T09:59:59Z",
            "updated_at": "2026-12-26T10:00:05Z",
            "source_url": "https://example.com/docs/sop-a-new-001",
        },
        "parent_count": 4,
        "child_count": 12,
        "image_count": 2,
    }
    for hidden in ("source_id", "source_path", "content_hash", "metadata"):
        assert hidden not in dumped["document"]
    assert repository.count_calls == ["sop-a-new-001"]
    assert vector_store.aclient.queries[0]["filter"] == 'doc_id == "sop-a-new-001"'


async def test_document_service_detail_maps_milvus_error_to_503(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证 Milvus 查询异常映射为 503 且日志不包含异常详情。"""
    repository = _FakeRepository(
        document=_make_document(),
        parent_count=4,
        image_count=2,
    )
    vector_store = _FakeVectorStore(error=RuntimeError("milvus-token-secret"))
    service = DocumentService(
        _FakeSession(),  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    with caplog.at_level("ERROR", logger="app.modules.documents.service"):
        with pytest.raises(DocumentServiceUnavailableError) as exc_info:
            await service.get_document_detail(
                "sop-a-new-001",
                TEST_SCOPE,
                vector_store,  # type: ignore[arg-type]
            )

    error = exc_info.value
    assert error.status_code == 503
    assert error.code == "SERVICE_UNAVAILABLE"
    assert "error_type=RuntimeError" in caplog.text
    assert "milvus-token-secret" not in caplog.text
    assert "milvus-token-secret" not in str(error)


async def test_get_vector_store_returns_initialized_store_or_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证 RAG 向量库未初始化时依赖抛出 503。"""
    vector_store = _FakeVectorStore()
    monkeypatch.setattr(rag, "vector_store", vector_store)
    assert await get_vector_store() is vector_store

    monkeypatch.setattr(rag, "vector_store", None)
    with pytest.raises(DocumentServiceUnavailableError) as exc_info:
        await get_vector_store()
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "SERVICE_UNAVAILABLE"


@pytest.mark.parametrize("role", ["agent", "admin", "platform_admin"])
def test_document_detail_endpoint_returns_detail(role: str) -> None:
    """验证 agent、admin 和 platform_admin 均可获取文档详情及统计。"""
    document = _make_document()
    document.source_url = "https://example.com/docs/sop-a-new-001"
    session = _FakeSession(rows=[document], scalar_results=[4, 2])
    vector_store = _FakeVectorStore(child_count=12)
    client = _build_client(
        current_user=_make_current_user(role=role),
        session=session,
        vector_store=vector_store,
    )

    response = client.get("/api/v1/documents/sop-a-new-001")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["message"] == "success"
    assert body["data"] == {
        "document": {
            "doc_id": "sop-a-new-001",
            "source_type": "sop",
            "title": "应用无法运行或 API 返回 429",
            "edition": "cloud",
            "topic": "运行限制",
            "tenant_scope": "tenant-a",
            "acl_groups": ["agent", "admin"],
            "status": "active",
            "created_at": "2026-12-26T09:59:59Z",
            "updated_at": "2026-12-26T10:00:05Z",
            "source_url": "https://example.com/docs/sop-a-new-001",
        },
        "parent_count": 4,
        "child_count": 12,
        "image_count": 2,
    }
    assert "latest_job" not in body["data"]
    assert "content_hash" not in body["data"]["document"]
    assert len(session.execute_statements) == 1
    assert len(session.scalar_statements) == 2


def test_document_detail_endpoint_returns_404_when_inaccessible() -> None:
    """验证文档不存在或不在 ACL 范围返回 404 DOCUMENT_NOT_FOUND。"""
    client = _build_client(session=_FakeSession(rows=[]))

    response = client.get("/api/v1/documents/missing-doc")

    assert response.status_code == 404
    assert response.json() == {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "文档不存在或不在当前权限范围内",
        "data": None,
    }


def test_document_detail_endpoint_forbids_customer_and_requires_login() -> None:
    """验证 customer 返回 403，未登录返回 401。"""
    customer_client = _build_client(
        current_user=_make_current_user(role="customer"),
    )
    forbidden = customer_client.get("/api/v1/documents/sop-a-new-001")
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    unauthenticated = _build_client(override_auth=False)
    unauthorized = unauthenticated.get("/api/v1/documents/sop-a-new-001")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "UNAUTHORIZED"


def test_document_detail_endpoint_returns_503_when_vector_store_unavailable() -> None:
    """验证向量库查询失败返回 503 且响应不泄漏内部错误。"""
    session = _FakeSession(rows=[_make_document()], scalar_results=[4, 2])
    vector_store = _FakeVectorStore(error=RuntimeError("milvus-token-secret"))
    client = _build_client(session=session, vector_store=vector_store)

    response = client.get("/api/v1/documents/sop-a-new-001")

    assert response.status_code == 503
    assert response.json() == {
        "code": "SERVICE_UNAVAILABLE",
        "message": "文档服务暂不可用，请稍后重试",
        "data": None,
    }
    assert "milvus-token-secret" not in response.text


def test_document_detail_endpoint_returns_503_when_vector_store_not_initialized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证 lifespan 未初始化向量库时接口返回 503。"""
    monkeypatch.setattr(rag, "vector_store", None)
    client = _build_client(override_vector_store=False)

    response = client.get("/api/v1/documents/sop-a-new-001")

    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"


async def test_repository_get_document_for_platform_admin_skips_acl() -> None:
    """验证平台管理员查询不附加租户、角色和版本 ACL 条件。"""
    document = _make_document(tenant_scope="tenant-b")
    session = _FakeSession(rows=[document])
    repository = DocumentRepository(session)  # type: ignore[arg-type]
    scope = AccessScope(tenant_id="platform", role="platform_admin", editions=("cloud",))

    result = await repository.get_document("sop-a-new-001", scope)

    assert result is document
    assert len(session.execute_statements) == 1
    sql = str(session.execute_statements[0].compile(dialect=postgresql.dialect()))
    assert "documents.doc_id =" in sql
    where_sql = sql.split("WHERE", 1)[1]
    assert "tenant_scope" not in where_sql
    assert "acl_groups" not in where_sql
    assert "edition" not in where_sql


async def test_repository_list_documents_for_platform_admin_skips_acl() -> None:
    """验证平台管理员文档列表不附加 ACL 条件。"""
    document = _make_document(tenant_scope="tenant-b")
    session = _FakeSession(total=1, rows=[document])
    repository = DocumentRepository(session)  # type: ignore[arg-type]
    scope = AccessScope(tenant_id="platform", role="platform_admin", editions=("cloud",))

    rows, total = await repository.list_documents(scope, page=1, page_size=20)

    assert rows == [document]
    assert total == 1
    count_sql = str(session.scalar_statements[0].compile(dialect=postgresql.dialect()))
    assert "tenant_scope" not in count_sql
    assert "acl_groups" not in count_sql
    assert "edition" not in count_sql


async def test_repository_update_status_flushes_and_refreshes() -> None:
    """验证状态更新会 flush 并 refresh 数据库生成的更新时间。"""
    document = _make_document(status="active")
    session = _FakeSession(rows=[document])
    repository = DocumentRepository(session)  # type: ignore[arg-type]

    updated = await repository.update_status(document, "archived")

    assert updated is document
    assert document.status == "archived"
    assert session.flush_calls == 1
    assert session.refresh_calls == [document]


async def test_document_service_platform_admin_updates_document() -> None:
    """验证 platform_admin 通过统一 ACL 查询并更新文档状态。"""
    document = _make_document(doc_id="global-doc", tenant_scope="*")
    repository = _FakeRepository(document=document)
    session = _FakeSession()
    service = DocumentService(
        session,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )
    scope = AccessScope(tenant_id="platform", role="platform_admin", editions=("cloud",))

    result = await service.update_document_status(
        "global-doc",
        scope,
        UpdateDocumentStatusRequest(status="archived"),
    )

    assert result.doc_id == "global-doc"
    assert result.status == "archived"
    assert repository.detail_calls == [{"doc_id": "global-doc", "scope": scope}]
    assert repository.update_calls == [{"doc_id": "global-doc", "status": "archived"}]
    assert session.commit_calls == 1


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [("active", "archived"), ("archived", "active")],
)
def test_document_status_endpoint_archives_and_restores(
    initial_status: str,
    target_status: str,
) -> None:
    """验证 tenant admin 可以归档和恢复本租户文档。"""
    document = _make_document(status=initial_status)
    session = _FakeSession(rows=[document])
    client = _build_client(
        current_user=_make_current_user(role="admin"),
        session=session,
    )

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": target_status},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["message"] == "success"
    assert body["data"]["doc_id"] == "sop-a-new-001"
    assert body["data"]["status"] == target_status
    assert body["data"]["acl_groups"] == ["agent", "admin"]
    for hidden in ("source_url", "source_path", "content_hash", "metadata"):
        assert hidden not in body["data"]
    assert document.status == target_status
    assert session.flush_calls == 1
    assert session.refresh_calls == [document]
    assert session.commit_calls == 1


def test_document_status_endpoint_is_idempotent() -> None:
    """验证目标状态与当前状态一致时直接返回且不更新数据库。"""
    document = _make_document(status="archived")
    session = _FakeSession(rows=[document])
    client = _build_client(
        current_user=_make_current_user(role="admin"),
        session=session,
    )

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": "archived"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "archived"
    assert response.json()["data"]["updated_at"] == "2026-12-26T10:00:05Z"
    assert session.flush_calls == 0
    assert session.commit_calls == 0


def test_document_status_endpoint_forbids_non_admin_roles() -> None:
    """验证 agent 和 customer 返回 403 且不查询文档。"""
    for role in ("agent", "customer"):
        session = _FakeSession(rows=[_make_document()])
        client = _build_client(
            current_user=_make_current_user(role=role),
            session=session,
        )

        response = client.patch(
            "/api/v1/documents/sop-a-new-001",
            json={"status": "archived"},
        )

        assert response.status_code == 403
        assert response.json() == {
            "code": "FORBIDDEN",
            "message": "当前账号无权管理该文档",
            "data": None,
        }
        assert session.execute_statements == []


def test_document_status_endpoint_forbids_admin_managing_global_document() -> None:
    """验证租户管理员尝试管理全局产品文档返回 403。"""
    document = _make_document(tenant_scope="*")
    session = _FakeSession(rows=[document])
    client = _build_client(
        current_user=_make_current_user(role="admin"),
        session=session,
    )

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": "archived"},
    )

    assert response.status_code == 403
    assert response.json() == {
        "code": "FORBIDDEN",
        "message": "当前账号无权管理该文档",
        "data": None,
    }
    assert document.status == "active"
    assert session.commit_calls == 0


def test_document_status_endpoint_returns_404_when_document_not_visible() -> None:
    """验证文档不存在或不在权限范围返回 404。"""
    client = _build_client(
        current_user=_make_current_user(role="admin"),
        session=_FakeSession(rows=[]),
    )

    response = client.patch(
        "/api/v1/documents/missing-doc",
        json={"status": "archived"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "文档不存在或不在当前权限范围内",
        "data": None,
    }


def test_document_status_endpoint_returns_409_for_indexing_document() -> None:
    """验证入库中的文档不能修改归档状态。"""
    document = _make_document(status="indexing")
    session = _FakeSession(rows=[document])
    client = _build_client(
        current_user=_make_current_user(role="admin"),
        session=session,
    )

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": "archived"},
    )

    assert response.status_code == 409
    assert response.json() == {
        "code": "DOCUMENT_CONFLICT",
        "message": "文档正在入库，暂不能修改归档状态",
        "data": None,
    }
    assert document.status == "indexing"
    assert session.commit_calls == 0


def test_document_status_endpoint_allows_platform_admin_global_document() -> None:
    """验证 platform_admin 可按文档 ID 查询并管理全局文档。"""
    document = _make_document(tenant_scope="*")
    session = _FakeSession(rows=[document])
    client = _build_client(
        current_user=_make_current_user(role="platform_admin", tenant_id="platform"),
        session=session,
    )

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": "archived"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "archived"
    sql = str(session.execute_statements[0].compile(dialect=postgresql.dialect()))
    assert "documents.doc_id =" in sql
    where_sql = sql.split("WHERE", 1)[1]
    assert "tenant_scope" not in where_sql
    assert "acl_groups" not in where_sql
    assert "edition" not in where_sql
    assert session.commit_calls == 1


def test_document_status_endpoint_requires_login() -> None:
    """验证未登录请求返回 401。"""
    client = _build_client(override_auth=False)

    response = client.patch(
        "/api/v1/documents/sop-a-new-001",
        json={"status": "archived"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({}, "status"),
        ({"status": "indexing"}, "status"),
        ({"status": "archived", "tenant_id": "tenant-b"}, "tenant_id"),
    ],
)
def test_document_status_endpoint_validates_body(payload: dict[str, Any], field: str) -> None:
    """验证缺失字段、非法状态和额外字段返回 422。"""
    client = _build_client()

    response = client.patch("/api/v1/documents/sop-a-new-001", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert field in [error["field"] for error in body["data"]["errors"]]
