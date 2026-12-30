from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.documents import Document as LangChainDocument
from langfuse import Langfuse
from pydantic import ValidationError

import app.observability.tracing as tracing_module
import app.rag as rag
from app.core.access import AccessScope
from app.core.config import clear_settings_cache
from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.search.exceptions import SearchUnavailableError
from app.modules.search.router import get_retriever
from app.modules.search.router import router as search_router
from app.modules.search.schemas import SearchRequest
from app.modules.search.service import SearchService
from app.rag.models import Document, DocumentImage, ImageAsset, ParentChunk
from app.rag.query_rewrite import rewrite_search_queries
from app.rag.repository import RetrievalRepository
from app.rag.retriever import ParentChunkRetriever, RetrievedParent

# 测试用 JWT 密钥，长度满足配置校验要求。
TEST_JWT_SECRET = "unit-test-jwt-secret-must-be-at-least-32-chars"
# 测试使用固定的服务端权限范围。
TEST_SCOPE = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))


@pytest.fixture(autouse=True)
def search_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """为检索测试注入确定性的 JWT 密钥和默认重排数量。

    参数:
        monkeypatch: pytest 环境变量修改工具。

    返回值:
        无（yield 后清理配置缓存）。
    """
    # 1. 覆盖 JWT 密钥与重排 TOP_N，避免测试结果依赖本机 .env 配置。
    monkeypatch.setenv("AUTH__JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setenv("MODEL__RERANK__TOP_N", "8")
    clear_settings_cache()
    yield
    # 2. 测试结束后清理配置缓存，避免影响其他测试。
    clear_settings_cache()


def _make_parent(
    parent_id: str,
    doc_id: str,
    *,
    content: str = "父块正文",
    title: str = "429 排查",
    heading_path: list[str] | None = None,
    edition: str = "cloud",
    topic: str = "运行限制",
    tenant_scope: str = "tenant-a",
    acl_groups: list[str] | None = None,
    source_url: str | None = None,
    image_ids: list[str] | None = None,
) -> ParentChunk:
    """构造不依赖数据库的父块测试对象。

    参数:
        parent_id: 父块 ID。
        doc_id: 所属文档 ID。
        content: 父块 Markdown 内容。
        title: 父块标题。
        heading_path: 标题路径。
        edition: 适用版本。
        topic: 知识主题。
        tenant_scope: 租户范围。
        acl_groups: 可见角色列表。
        source_url: 来源链接。
        image_ids: 父块关联图片 ID。

    返回值:
        未持久化的 ParentChunk ORM 对象。
    """
    # 1. 显式填充检索与响应需要的字段，避免依赖数据库默认值。
    return ParentChunk(
        parent_id=parent_id,
        doc_id=doc_id,
        parent_index=0,
        heading_path=list(heading_path or []),
        title=title,
        content=content,
        char_count=len(content),
        content_hash="parent-hash",
        source_url=source_url,
        edition=edition,
        topic=topic,
        tenant_scope=tenant_scope,
        acl_groups=list(acl_groups or ["agent", "admin"]),
        image_ids=list(image_ids or []),
    )


def _make_retrieved(
    parent: ParentChunk | None = None,
    *,
    score: float = 0.9903,
    child_id: str | None = None,
    child_text: str = "命中子块文本",
    source_type: str = "sop",
) -> RetrievedParent:
    """构造检索器返回的父块命中结果。

    参数:
        parent: 父块对象；None 时创建一个默认父块。
        score: 重排或 hybrid 得分。
        child_id: 命中子块 ID；None 时由父块 ID 派生。
        child_text: 命中子块文本。
        source_type: 所属文档来源类型。

    返回值:
        RetrievedParent 测试对象。
    """
    # 1. 组装父块、得分、最佳子块和来源类型。
    chunk = parent or _make_parent("sop-a#p000", "sop-a")
    return RetrievedParent(
        parent=chunk,
        score=score,
        child_id=child_id or f"{chunk.parent_id}#c01",
        child_text=child_text,
        source_type=source_type,
    )


def _make_asset(image_id: str) -> ImageAsset:
    """构造图片资产测试对象。

    参数:
        image_id: 图片资产 ID。

    返回值:
        未持久化的 ImageAsset ORM 对象。
    """
    # 1. 存储 key 使用内部相对路径，用于验证不会出现在响应中。
    return ImageAsset(
        image_id=image_id,
        storage_key=f"internal-folder/{image_id}.png",
        mime_type="image/png",
        file_size=128,
        sha256="a" * 64,
        width=10,
        height=10,
        status="active",
        asset_metadata={},
    )


def _make_binding(
    parent_id: str,
    order_index: int,
    asset: ImageAsset,
    *,
    alt: str | None = None,
    caption: str | None = None,
) -> tuple[DocumentImage, ImageAsset]:
    """构造父块图片绑定与资产的联表查询结果行。

    参数:
        parent_id: 父块 ID。
        order_index: 父块内图片顺序。
        asset: 图片资产对象。
        alt: 图片 alt 文本。
        caption: 图片说明。

    返回值:
        (DocumentImage, ImageAsset) 元组。
    """
    # 1. 组装绑定记录并保留图片资产引用。
    binding = DocumentImage(
        doc_id="sop-a",
        parent_id=parent_id,
        image_id=asset.image_id,
        order_index=order_index,
        alt_text=alt,
        caption=caption,
        heading_path=[],
        binding_metadata={},
    )
    return binding, asset


class _FakeResult:
    """模拟 SQLAlchemy Result 的最小方法集。"""

    def __init__(self, rows: list[tuple[DocumentImage, ImageAsset]]) -> None:
        self._rows = rows

    def all(self) -> list[tuple[DocumentImage, ImageAsset]]:
        """返回预设查询结果行。

        参数:
            无。

        返回值:
            测试注入的结果行列表。
        """
        # 1. 直接返回拷贝后的结果行。
        return list(self._rows)


class _FakeSession:
    """提供 SearchService 图片查询所需最小能力的会话替身。"""

    def __init__(self, rows: list[tuple[DocumentImage, ImageAsset]] | None = None) -> None:
        self.rows = list(rows or [])
        self.statements: list[Any] = []

    async def execute(self, statement: Any) -> _FakeResult:
        """记录执行过的查询语句并返回预设结果行。

        参数:
            statement: 待执行的 SQLAlchemy 语句。

        返回值:
            包装预设结果行的假 Result 对象。
        """
        # 1. 记录语句用于断言空结果时不查询图片绑定。
        self.statements.append(statement)
        return _FakeResult(self.rows)


class _FakeRetriever:
    """记录调用参数并可注入异常的检索器替身。"""

    def __init__(
        self,
        results: list[RetrievedParent] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.results = list(results or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def retrieve(
        self,
        query: str,
        *,
        scope: AccessScope,
        k: int | None = None,
        fetch_k: int = 30,
    ) -> list[RetrievedParent]:
        """记录检索参数并返回预设结果或抛出预设异常。

        参数:
            query: 查询文本。
            scope: 服务端构造的访问范围。
            k: 返回父块数量。
            fetch_k: hybrid 预召回数量。

        返回值:
            预设的父块命中结果列表。
        """
        # 1. 记录调用参数，模拟依赖异常时直接抛出。
        self.calls.append({"query": query, "scope": scope, "k": k, "fetch_k": fetch_k})
        if self.error is not None:
            raise self.error
        return list(self.results)


class _FakeVectorStore:
    """记录 hybrid 检索参数并返回预设子块结果的向量库替身。"""

    def __init__(self, results: list[tuple[LangChainDocument, float]]) -> None:
        self.results = results
        self.calls: list[dict[str, Any]] = []

    async def asimilarity_search_with_score(
        self,
        *,
        query: str,
        k: int,
        fetch_k: int,
        expr: str,
        reranker: Any = None,
    ) -> list[tuple[LangChainDocument, float]]:
        """记录检索参数并返回预设的子块召回结果。

        参数:
            query: 查询文本。
            k: 最终返回子块数量。
            fetch_k: 每路预召回数量。
            expr: ACL 过滤表达式。
            reranker: Milvus 重排 Function。

        返回值:
            预设的 (子块 Document, 得分) 列表。
        """
        # 1. 保存调用参数供断言，再返回预设结果。
        self.calls.append(
            {"query": query, "k": k, "fetch_k": fetch_k, "expr": expr, "reranker": reranker}
        )
        return list(self.results)


class _FakeSessionContext:
    """模拟 SQLAlchemy 异步 Session 上下文管理器。"""

    async def __aenter__(self) -> object:
        """进入假会话上下文。

        参数:
            无。

        返回值:
            占位会话对象。
        """
        # 1. 返回占位对象即可满足 RetrievalRepository 构造。
        return object()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> bool:
        """退出假会话上下文。

        参数:
            exc_type: 异常类型。
            exc: 异常实例。
            traceback: 异常堆栈。

        返回值:
            固定返回 False，不吞掉异常。
        """
        # 1. 让异常原样向上抛出。
        return False


def _fake_session_factory() -> _FakeSessionContext:
    """创建假 SQLAlchemy 会话上下文。

    参数:
        无。

    返回值:
     _FakeSessionContext 实例。
    """
    # 1. 每次调用返回新的假会话上下文。
    return _FakeSessionContext()


def _make_current_user() -> CurrentUser:
    """构造 tenant-a 的 agent 登录用户上下文。

    参数:
        无。

    返回值:
        CurrentUser 实例。
    """
    # 1. 用户与租户权限仅来自服务端上下文。
    return CurrentUser(
        user_id=2,
        username="agent-tenant-a",
        email="agent-tenant-a@example.com",
        display_name="Tenant A Agent",
        avatar_key=None,
        tenant_id="tenant-a",
        role="agent",
        editions=("cloud",),
    )


def _build_client(
    *,
    retriever: Any = None,
    session: Any = None,
    override_auth: bool = True,
) -> TestClient:
    """构造仅挂载检索路由的轻量 FastAPI 测试客户端。

    参数:
        retriever: 搜索路由使用的检索器替身。
        session: 搜索路由使用的数据库会话替身。
        override_auth: 是否覆盖当前用户依赖，False 时走真实认证依赖。

    返回值:
        用于检索接口测试的 TestClient。
    """
    # 1. 创建独立应用并注册统一异常处理器和检索路由。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(search_router)

    async def fake_current_user() -> CurrentUser:
        """返回预设的当前登录用户。"""
        return _make_current_user()

    async def fake_retriever() -> Any:
        """返回预设的检索器替身。"""
        return retriever if retriever is not None else _FakeRetriever()

    async def fake_session() -> AsyncIterator[Any]:
        """产出预设的数据库会话替身。"""
        # 1. 避免测试连接真实 PostgreSQL。
        yield session if session is not None else _FakeSession()

    # 2. 覆盖数据库会话与检索器依赖，按需覆盖认证依赖。
    test_app.dependency_overrides[get_retriever] = fake_retriever
    test_app.dependency_overrides[get_session] = fake_session
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


def test_search_request_validates_query_k_and_rejects_extra_fields() -> None:
    """验证检索请求去除首尾空白、限制长度和 k 范围并拒绝额外字段。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 查询文本会去除首尾空白，k 可省略或传入合法范围。
    request = SearchRequest(query="  如何排查 429 错误  ", k=5)
    assert request.query == "如何排查 429 错误"
    assert request.k == 5
    assert SearchRequest(query="q").k is None
    assert SearchRequest(query="q", k=20).k == 20

    # 2. 空白查询、超长查询、越界 k 和权限字段注入都会触发校验失败。
    invalid_payloads = [
        {"query": "   "},
        {"query": ""},
        {"query": "x" * 2001},
        {"query": "q", "k": 0},
        {"query": "q", "k": 21},
        {"query": "q", "tenant_id": "tenant-b"},
        {"query": "q", "role": "admin"},
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            SearchRequest(**payload)


async def test_search_service_calls_retriever_with_server_scope_and_default_k() -> None:
    """验证检索服务使用服务端 scope 和默认 k，并映射父块字段与图片占位。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造包含图片语法的父块结果并调用搜索服务。
    content = "先确认 429 来源。\n\n![索引设置](../images/indexing.png)"
    parent = _make_parent(
        "sop-a#p000",
        "sop-a",
        content=content,
        title="429 排查",
        heading_path=["运行限制", "429 排查"],
        source_url=None,
    )
    retriever = _FakeRetriever(
        [
            _make_retrieved(
                parent,
                score=0.99,
                child_id="sop-a#p000#c01",
                child_text="命中子块",
                source_type="sop",
            )
        ]
    )
    service = SearchService(_FakeSession(), retriever)  # type: ignore[arg-type]
    response = await service.search(SearchRequest(query="如何排查 429"), TEST_SCOPE)

    # 2. 检索器只接收服务端 scope 和配置默认 k=8。
    assert retriever.calls == [
        {"query": "如何排查 429", "scope": TEST_SCOPE, "k": 8, "fetch_k": 30}
    ]

    # 3. 响应包含追踪 ID 和完整父块字段，图片语法已替换为占位文本。
    assert response.query == "如何排查 429"
    assert response.trace_id.startswith("trace_")
    assert len(response.trace_id) == len("trace_") + 16
    assert response.images == []
    item = response.results[0]
    assert item.parent_id == "sop-a#p000"
    assert item.doc_id == "sop-a"
    assert item.source_type == "sop"
    assert item.title == "429 排查"
    assert item.heading_path == ["运行限制", "429 排查"]
    assert item.content == "先确认 429 来源。\n\n[图片：索引设置]"
    assert "../images/" not in item.content
    assert item.score == 0.99
    assert item.child_id == "sop-a#p000#c01"
    assert item.child_text == "命中子块"
    assert item.edition == "cloud"
    assert item.topic == "运行限制"
    assert item.source_url is None


async def test_search_service_truncates_to_requested_k() -> None:
    """验证检索服务按请求 k 截断并透传 k 给检索器。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 检索器返回 3 条结果，请求 k=2 时只保留前 2 条。
    retrieved = [
        _make_retrieved(_make_parent(f"sop-a#p{index:03d}", "sop-a"), score=0.9 - index)
        for index in range(3)
    ]
    retriever = _FakeRetriever(retrieved)
    service = SearchService(_FakeSession(), retriever)  # type: ignore[arg-type]
    response = await service.search(SearchRequest(query="q", k=2), TEST_SCOPE)

    # 2. 透传的 k 和返回结果数量都按请求限制。
    assert retriever.calls[0]["k"] == 2
    assert [item.parent_id for item in response.results] == ["sop-a#p000", "sop-a#p001"]


async def test_search_service_orders_and_deduplicates_images_by_parent_and_order() -> None:
    """验证图片按父块结果顺序和 order_index 排序并按父块内图片去重。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 准备两个结果父块和乱序返回的图片绑定行。
    first_parent = _make_parent("sop-a#p000", "sop-a")
    second_parent = _make_parent("sop-a#p001", "sop-a")
    retriever = _FakeRetriever(
        [
            _make_retrieved(first_parent, score=0.9, source_type="sop"),
            _make_retrieved(second_parent, score=0.8, source_type="sop"),
        ]
    )
    asset_a = _make_asset("img_a")
    asset_b = _make_asset("img_b")
    asset_c = _make_asset("img_c")
    asset_d = _make_asset("img_d")
    session = _FakeSession(
        [
            _make_binding("sop-a#p001", 0, asset_b, alt="alt-b"),
            _make_binding("sop-a#p000", 1, asset_a, alt="alt-a", caption="图 a"),
            _make_binding("sop-a#p000", 0, asset_c),
            _make_binding("sop-a#p000", 2, asset_a, alt="重复图片"),
            _make_binding("sop-a#p001", 1, asset_d, alt="alt-d"),
        ]
    )
    service = SearchService(session, retriever)  # type: ignore[arg-type]
    response = await service.search(SearchRequest(query="q"), TEST_SCOPE)

    # 2. 图片顺序跟随父块结果顺序与 order_index，同一父块内重复图片只保留首次出现。
    assert [image.image_id for image in response.images] == ["img_c", "img_a", "img_b", "img_d"]
    assert [image.parent_id for image in response.images] == [
        "sop-a#p000",
        "sop-a#p000",
        "sop-a#p001",
        "sop-a#p001",
    ]
    assert response.images[1].alt == "alt-a"
    assert response.images[1].caption == "图 a"
    assert response.images[0].alt is None
    assert response.images[0].caption is None
    assert response.images[0].url == "/api/v1/images/img_c"
    assert all("internal-folder" not in image.url for image in response.images)


async def test_search_service_returns_empty_results_without_querying_images() -> None:
    """验证空检索结果返回空列表且不执行图片绑定查询。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 即使会话预置了数据行，没有命中父块时也不应查询图片绑定。
    session = _FakeSession([_make_binding("sop-a#p000", 0, _make_asset("img_a"))])
    service = SearchService(session, _FakeRetriever([]))  # type: ignore[arg-type]
    response = await service.search(SearchRequest(query="不存在的内容"), TEST_SCOPE)

    # 2. 返回空结果与有效追踪 ID。
    assert response.results == []
    assert response.images == []
    assert session.statements == []
    assert response.trace_id.startswith("trace_")


async def test_search_service_maps_dependency_errors_to_503_without_leaking_details() -> None:
    """验证检索依赖异常映射为 503 且不泄漏底层细节。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 模拟向量库异常并触发搜索服务。
    retriever = _FakeRetriever(error=RuntimeError("milvus unavailable C:\\secret\\api-key"))
    service = SearchService(_FakeSession(), retriever)  # type: ignore[arg-type]
    with pytest.raises(SearchUnavailableError) as exc_info:
        await service.search(SearchRequest(query="q"), TEST_SCOPE)

    # 2. 业务异常状态码、错误码和提示固定且不包含底层异常文本。
    error = exc_info.value
    assert error.status_code == 503
    assert error.code == "SERVICE_UNAVAILABLE"
    assert "milvus" not in error.message.lower()
    assert "secret" not in error.message
    assert "api-key" not in error.message


async def test_retriever_filters_archived_and_blocked_parents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证检索器回查父块后过滤归档文档和无权父块并填充来源类型。

    参数:
        monkeypatch: pytest 属性替换工具。

    返回值:
        无返回值。
    """
    # 1. 准备 active、archived 和跨租户三类父块及对应的 Milvus 召回子块。
    scope = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))
    active_parent = _make_parent("doc-a#p000", "doc-a")
    archived_parent = _make_parent("doc-arch#p000", "doc-arch")
    blocked_parent = _make_parent("doc-b#p000", "doc-b", tenant_scope="tenant-b")
    documents = [
        Document(doc_id="doc-a", source_type="sop", status="active"),
        Document(doc_id="doc-arch", source_type="sop", status="archived"),
        Document(doc_id="doc-b", source_type="product_doc", status="active"),
    ]
    vector_store = _FakeVectorStore(
        [
            (
                LangChainDocument(
                    page_content="命中子块 1",
                    metadata={"parent_id": "doc-a#p000", "chunk_id": "doc-a#p000#c01"},
                ),
                0.82,
            ),
            (
                LangChainDocument(
                    page_content="命中子块 2",
                    metadata={"parent_id": "doc-arch#p000", "chunk_id": "doc-arch#p000#c01"},
                ),
                0.71,
            ),
            (
                LangChainDocument(
                    page_content="命中子块 3",
                    metadata={"parent_id": "doc-b#p000", "chunk_id": "doc-b#p000#c01"},
                ),
                0.63,
            ),
            (
                LangChainDocument(
                    page_content="命中子块 4",
                    metadata={"parent_id": "doc-a#p000", "chunk_id": "doc-a#p000#c02"},
                ),
                0.55,
            ),
        ]
    )

    async def fake_get_parents(
        self: RetrievalRepository,
        parent_ids: list[str],
    ) -> list[ParentChunk]:
        """返回预设父块。"""
        return [active_parent, archived_parent, blocked_parent]

    async def fake_get_documents(
        self: RetrievalRepository,
        doc_ids: list[str],
    ) -> list[Document]:
        """返回预设文档元数据。"""
        return documents

    # 2. 替换仓储数据库查询并调用真实检索器逻辑。
    monkeypatch.setattr(RetrievalRepository, "get_parent_chunks_by_ids", fake_get_parents)
    monkeypatch.setattr(RetrievalRepository, "get_documents_by_ids", fake_get_documents)
    retriever = ParentChunkRetriever(
        vector_store,  # type: ignore[arg-type]
        session_factory=_fake_session_factory,  # type: ignore[arg-type]
    )
    results = await retriever.retrieve("429 排查", scope=scope, k=5)

    # 3. 只有 active 且通过二次 ACL 的父块被保留，重复父块保留最高分的首个子块。
    assert len(results) == 1
    result = results[0]
    assert result.parent.parent_id == "doc-a#p000"
    assert result.score == 0.82
    assert result.child_id == "doc-a#p000#c01"
    assert result.child_text == "命中子块 1"
    assert result.source_type == "sop"

    # 4. Milvus 过滤表达式来自服务端 scope，并携带 SiliconFlow 重排 Function。
    call = vector_store.calls[0]
    assert call["k"] == 15
    assert 'tenant_scope in ["*", "tenant-a"]' in call["expr"]
    assert 'ARRAY_CONTAINS(acl_groups, "agent")' in call["expr"]
    assert 'edition in ["cloud", "both"]' in call["expr"]
    assert call["reranker"] is not None


async def test_retriever_multi_query_merges_dedupes_and_limits_per_doc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证多查询合并保留最高分子块、去重父块并限制单文档父块数量。"""
    # 1. 准备两条查询的候选子块，doc-a 有 4 个父块，doc-b 和 doc-c 各 1 个。
    scope = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))

    def hit(parent_id: str, chunk_id: str, text: str, score: float) -> tuple[Any, float]:
        """构造子块命中和分数。"""
        return (
            LangChainDocument(
                page_content=text,
                metadata={"parent_id": parent_id, "chunk_id": chunk_id},
            ),
            score,
        )

    class _QueryVectorStore:
        """按查询返回预设结果的向量库替身。"""

        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []
            self.mapping = {
                "q1": [
                    hit("doc-a#p000", "c00", "q1 命中", 0.9),
                    hit("doc-a#p001", "c01", "q1 命中", 0.8),
                    hit("doc-a#p002", "c02", "q1 命中", 0.7),
                    hit("doc-a#p003", "c03", "q1 命中", 0.6),
                    hit("doc-b#p000", "c04", "q1 命中", 0.5),
                ],
                "q2": [
                    hit("doc-a#p000", "c00", "q2 更高分命中", 0.95),
                    hit("doc-c#p000", "c05", "q2 命中", 0.85),
                ],
            }

        async def asimilarity_search_with_score(
            self,
            *,
            query: str,
            k: int,
            fetch_k: int,
            expr: str,
            reranker: Any = None,
        ) -> list[tuple[Any, float]]:
            """记录查询并返回预设结果。"""
            self.calls.append({"query": query, "k": k, "fetch_k": fetch_k})
            return list(self.mapping.get(query, []))

    parents = [_make_parent(f"doc-a#p{index:03d}", "doc-a") for index in range(4)] + [
        _make_parent("doc-b#p000", "doc-b"),
        _make_parent("doc-c#p000", "doc-c"),
    ]
    documents = [
        Document(doc_id="doc-a", source_type="sop", status="active"),
        Document(doc_id="doc-b", source_type="sop", status="active"),
        Document(doc_id="doc-c", source_type="product_doc", status="active"),
    ]

    async def fake_get_parents(
        self: RetrievalRepository,
        parent_ids: list[str],
    ) -> list[ParentChunk]:
        """按 ID 返回预设父块。"""
        return [parent for parent in parents if parent.parent_id in parent_ids]

    async def fake_get_documents(
        self: RetrievalRepository,
        doc_ids: list[str],
    ) -> list[Document]:
        """按 ID 返回预设文档。"""
        return [document for document in documents if document.doc_id in doc_ids]

    monkeypatch.setattr(RetrievalRepository, "get_parent_chunks_by_ids", fake_get_parents)
    monkeypatch.setattr(RetrievalRepository, "get_documents_by_ids", fake_get_documents)
    vector_store = _QueryVectorStore()
    retriever = ParentChunkRetriever(
        vector_store,  # type: ignore[arg-type]
        session_factory=_fake_session_factory,  # type: ignore[arg-type]
    )

    # 2. 两条查询各执行一次检索，合并后 doc-a 最多保留 3 个父块且保留最高分子块。
    results = await retriever.retrieve_multi(["q1", "q2"], scope=scope, k=5)

    assert [call["query"] for call in vector_store.calls] == ["q1", "q2"]
    assert all(call["k"] == 15 and call["fetch_k"] == 30 for call in vector_store.calls)
    assert [item.parent.parent_id for item in results] == [
        "doc-a#p000",
        "doc-c#p000",
        "doc-a#p001",
        "doc-a#p002",
        "doc-b#p000",
    ]
    assert results[0].score == 0.95
    assert results[0].child_text == "q2 更高分命中"


class _FakeRewriteLLM:
    """查询改写测试使用的假模型。"""

    def __init__(self, text: str = "", error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.bind_calls: list[dict[str, Any]] = []

    def bind(self, **kwargs: Any) -> _FakeRewriteLLM:
        """记录会话头和生成参数绑定。"""
        self.bind_calls.append(kwargs)
        return self

    async def ainvoke(self, messages: list[Any]) -> Any:
        """返回预设文本或抛出预设异常。"""
        if self.error is not None:
            raise self.error
        from types import SimpleNamespace

        return SimpleNamespace(text=self.text)


async def test_rewrite_search_queries_parses_and_falls_back(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证查询改写清理编号、去重限量，并在失败时回退原始问题。"""
    # 1. 模型返回编号列表、重复问题和空行，结果保留原始问题并去重限量。
    llm = _FakeRewriteLLM(text="1. 如何排查 429？\n2. 429 限流排查\n\n3. 每分钟请求数\n4. 多余查询")
    queries = await rewrite_search_queries(llm, "如何排查 429？", session_id="rewrite-test")
    assert queries == ["如何排查 429？", "429 限流排查", "每分钟请求数"]
    assert llm.bind_calls == [
        {
            "extra_headers": {"x-opencode-session": "rewrite-test"},
            "max_tokens": 512,
        }
    ]

    # 2. 改写模型异常时记录告警并只返回原始问题。
    failing = _FakeRewriteLLM(error=RuntimeError("rewrite down"))
    caplog.set_level("WARNING", logger="app.rag.query_rewrite")
    fallback = await rewrite_search_queries(failing, "如何排查 429？", session_id="rewrite-fail")
    assert fallback == ["如何排查 429？"]
    assert "查询改写失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text


async def test_get_retriever_raises_when_rag_not_initialized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证 RAG 检索器未初始化时依赖返回 503 业务异常。

    参数:
        monkeypatch: pytest 属性替换工具。

    返回值:
        无返回值。
    """
    # 1. 模拟 lifespan 尚未初始化检索器的状态。
    monkeypatch.setattr(rag, "retriever", None)

    # 2. 依赖函数抛出统一的 503 服务不可用异常。
    with pytest.raises(SearchUnavailableError) as exc_info:
        await get_retriever()
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "SERVICE_UNAVAILABLE"


def test_search_endpoint_returns_results_and_images() -> None:
    """验证 POST /api/v1/search 返回统一响应、结果字段和受保护图片引用。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造带图片引用的父块结果和图片绑定数据。
    parent = _make_parent(
        "sop-a#p000",
        "sop-a",
        content="正文\n![索引设置](../images/indexing.png)\n结束",
        title="429 排查",
        heading_path=["运行限制", "429 排查"],
        source_url="https://example.com/source",
    )
    retriever = _FakeRetriever(
        [
            _make_retrieved(
                parent,
                score=0.9903,
                child_id="sop-a#p000#c01",
                child_text="命中子块",
                source_type="sop",
            )
        ]
    )
    session = _FakeSession(
        [_make_binding("sop-a#p000", 0, _make_asset("img_one"), alt="索引设置", caption="图 1")]
    )
    client = _build_client(retriever=retriever, session=session)

    # 2. 调用接口并校验统一响应结构与业务字段。
    response = client.post("/api/v1/search", json={"query": "  如何排查 429 错误  "})
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["message"] == "success"
    data = body["data"]
    assert data["query"] == "如何排查 429 错误"
    assert data["trace_id"].startswith("trace_")
    assert data["results"] == [
        {
            "parent_id": "sop-a#p000",
            "doc_id": "sop-a",
            "source_type": "sop",
            "title": "429 排查",
            "heading_path": ["运行限制", "429 排查"],
            "content": "正文\n[图片：索引设置]\n结束",
            "score": 0.9903,
            "child_id": "sop-a#p000#c01",
            "child_text": "命中子块",
            "edition": "cloud",
            "topic": "运行限制",
            "source_url": "https://example.com/source",
        }
    ]
    assert data["images"] == [
        {
            "image_id": "img_one",
            "url": "/api/v1/images/img_one",
            "alt": "索引设置",
            "caption": "图 1",
            "parent_id": "sop-a#p000",
        }
    ]

    # 3. 默认 k 来自配置，接口只把服务端 scope 传给检索器，响应不含内部存储路径。
    assert retriever.calls == [
        {"query": "如何排查 429 错误", "scope": TEST_SCOPE, "k": 8, "fetch_k": 30}
    ]
    assert "../images/" not in response.text
    assert "internal-folder" not in response.text


def test_search_endpoint_rejects_invalid_payload() -> None:
    """验证检索接口对非法参数和权限字段注入返回统一 422。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造测试客户端并提交各类非法请求。
    retriever = _FakeRetriever()
    client = _build_client(retriever=retriever)
    invalid_payloads = [
        ({"query": "   "}, "query"),
        ({"query": "q", "k": 0}, "k"),
        ({"query": "q", "k": 21}, "k"),
        ({"query": "q", "tenant_id": "tenant-b"}, "tenant_id"),
        ({"query": "q", "role": "admin"}, "role"),
    ]
    for payload, field in invalid_payloads:
        response = client.post("/api/v1/search", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["code"] == "VALIDATION_ERROR"
        assert body["message"] == "请求参数校验失败"
        assert body["data"]["errors"][0]["field"] == field

    # 2. 参数校验失败时不会调用检索器。
    assert retriever.calls == []


def test_search_endpoint_requires_bearer_token() -> None:
    """验证未登录、错误方案和无效令牌访问检索接口返回 401。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 使用真实认证依赖构造客户端。
    client = _build_client(override_auth=False)

    # 2. 缺失 Authorization 头返回统一 401 并声明 Bearer 认证。
    missing = client.post("/api/v1/search", json={"query": "如何排查 429"})
    assert missing.status_code == 401
    assert missing.headers.get("www-authenticate") == "Bearer"
    assert missing.json() == {
        "code": "UNAUTHORIZED",
        "message": "未登录或访问令牌缺失",
        "data": None,
    }

    # 3. 非 Bearer 方案和非法 JWT 同样返回统一 401。
    wrong_scheme = client.post(
        "/api/v1/search",
        json={"query": "如何排查 429"},
        headers={"Authorization": "Basic abc"},
    )
    assert wrong_scheme.status_code == 401
    assert wrong_scheme.json()["code"] == "UNAUTHORIZED"

    invalid_token = client.post(
        "/api/v1/search",
        json={"query": "如何排查 429"},
        headers={"Authorization": "Bearer " + "not-a-valid-jwt"},
    )
    assert invalid_token.status_code == 401
    assert invalid_token.json()["code"] == "UNAUTHORIZED"


def test_search_endpoint_returns_503_when_retriever_unavailable() -> None:
    """验证检索依赖异常时接口返回统一 503 且不泄漏底层错误信息。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 模拟 Milvus 不可用并携带内部路径和密钥文本的异常。
    retriever = _FakeRetriever(error=RuntimeError("milvus down at C:\\Users\\secret\\api-key"))
    client = _build_client(retriever=retriever)

    # 2. 接口返回统一 503 响应，响应体不含异常细节。
    response = client.post("/api/v1/search", json={"query": "如何排查 429"})
    assert response.status_code == 503
    assert response.json() == {
        "code": "SERVICE_UNAVAILABLE",
        "message": "检索服务暂不可用，请稍后重试",
        "data": None,
    }
    assert "milvus" not in response.text.lower()
    assert "secret" not in response.text
    assert "api-key" not in response.text


class _TracingObservation:
    """记录 Langfuse 观察更新内容的测试替身。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self.updates: list[dict[str, Any]] = []

    def update(self, **kwargs: Any) -> None:
        """记录观察更新参数。"""
        self.updates.append(kwargs)


class _TracingClient:
    """记录 Langfuse 观察调用的测试客户端替身。"""

    def __init__(self) -> None:
        self.start_calls: list[dict[str, Any]] = []
        self.observations: list[_TracingObservation] = []

    @contextmanager
    def start_as_current_observation(self, **kwargs: Any) -> Iterator[_TracingObservation]:
        """记录观察参数并返回观察替身。"""
        observation = _TracingObservation(str(kwargs.get("name", "")))
        self.start_calls.append(kwargs)
        self.observations.append(observation)
        yield observation


async def test_search_service_traces_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证检索服务创建 Langfuse trace 并记录结果摘要。"""
    # 1. 启用假追踪并执行一次检索。
    client = _TracingClient()
    propagate_calls: list[dict[str, Any]] = []

    @contextmanager
    def fake_propagate(**kwargs: Any) -> Iterator[None]:
        propagate_calls.append(kwargs)
        yield

    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "propagate_attributes", fake_propagate)
    parent = _make_parent("sop-a#p000", "sop-a")
    retriever = _FakeRetriever([_make_retrieved(parent, score=0.99)])
    service = SearchService(_FakeSession(), retriever)  # type: ignore[arg-type]
    response = await service.search(SearchRequest(query="如何排查 429"), TEST_SCOPE)

    # 2. trace ID 与业务响应一致，输入、权限元数据和输出结果完整记录。
    call = client.start_calls[0]
    assert call["trace_context"] == {"trace_id": Langfuse.create_trace_id(seed=response.trace_id)}
    assert call["name"] == "search"
    assert call["as_type"] == "retriever"
    assert call["input"] == {"query": "如何排查 429", "k": 8}
    assert call["metadata"]["tenant_id"] == "tenant-a"
    assert call["metadata"]["role"] == "agent"
    assert "user_id" not in propagate_calls[0]
    assert "session_id" not in propagate_calls[0]
    output = client.observations[0].updates[-1]["output"]
    assert output["result_count"] == 1
    assert output["image_count"] == 0
    assert output["results"][0] == {
        "parent_id": "sop-a#p000",
        "doc_id": "sop-a",
        "score": 0.99,
    }
