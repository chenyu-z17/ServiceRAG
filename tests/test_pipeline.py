from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import scripts.pipeline as pipeline_module
from scripts.pipeline import IngestPipeline


class _FakeTransaction:
    """记录事务开始、提交或回滚。"""

    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def __aenter__(self) -> _FakeTransaction:
        """记录事务开始。"""
        self._events.append("begin")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """按异常情况记录提交或回滚，不吞掉异常。"""
        self._events.append("rollback" if exc_type is not None else "commit")
        return False


class _FakeSession:
    """提供异步上下文和事务上下文的最小会话替身。"""

    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def __aenter__(self) -> _FakeSession:
        """进入会话上下文。"""
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """退出会话上下文。"""
        return False

    def begin(self) -> _FakeTransaction:
        """返回记录事件的事务上下文。"""
        return _FakeTransaction(self.events)


class _FakeSessionFactory:
    """每次调用创建一个共享事件列表的会话。"""

    def __init__(self, events: list[str]) -> None:
        self._events = events

    def __call__(self) -> _FakeSession:
        """返回新的会话替身。"""
        return _FakeSession(self._events)


class _FakeRepository:
    """记录入库写库时机。"""

    def __init__(self, session: _FakeSession) -> None:
        self._session = session

    async def get_document(self, doc_id: str) -> None:
        """模拟首次入库且数据库不存在旧文档。"""
        return None

    async def save_document_bundle(self, document: Any, chunked: Any) -> None:
        """记录 PostgreSQL 保存事件。"""
        self._session.events.append("pg_save")


class _FakeMilvusClient:
    """让向量库认为集合已存在。"""

    def has_collection(self, collection_name: str) -> bool:
        """返回集合存在。"""
        return True


class _FakeVectorStore:
    """记录 Milvus 删除和写入事件，可按需模拟写入失败。"""

    def __init__(self, events: list[str], *, fail_add: bool = False) -> None:
        self.collection_name = "test_chunks"
        self.client = _FakeMilvusClient()
        self.events = events
        self.fail_add = fail_add

    async def adelete(self, *, expr: str) -> None:
        """记录旧向量删除事件。"""
        self.events.append("vector_delete")

    async def aadd_documents(self, documents: list[Any], ids: list[str]) -> None:
        """记录新向量写入事件或抛出异常。"""
        self.events.append("vector_add")
        if self.fail_add:
            raise RuntimeError("milvus unavailable")


def _build_pipeline(events: list[str], *, fail_add: bool = False) -> IngestPipeline:
    """组装使用替身会话工厂和向量库的入库流水线。"""
    return IngestPipeline(
        vector_store=_FakeVectorStore(events, fail_add=fail_add),  # type: ignore[arg-type]
        session_factory=_FakeSessionFactory(events),  # type: ignore[arg-type]
        storage=object(),  # type: ignore[arg-type]
    )


def _build_document_and_chunker() -> tuple[Any, Any]:
    """构造一条子块文档和返回该分块结果的分块器替身。"""
    document = SimpleNamespace(doc_id="doc-1")
    child = SimpleNamespace(
        chunk_id="doc-1#p000#c00",
        parent_id="doc-1#p000",
        doc_id="doc-1",
        child_index=0,
        content="子块内容",
        text="标题\n子块内容",
        char_count=8,
        content_hash="hash",
        source_type="product_doc",
        edition="cloud",
        topic="排障",
        tenant_scope="*",
        acl_groups=["agent"],
        heading_path=["配置"],
        source_url=None,
        image_ids=[],
    )
    chunked = SimpleNamespace(
        document=document,
        parents=[],
        children=[child],
        image_assets={},
    )
    chunker = SimpleNamespace(
        chunk=lambda _document: chunked,
        image_registry=SimpleNamespace(images_dir=Path(".")),
    )
    return document, chunker


async def test_pipeline_writes_postgres_before_milvus(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证入库先写 PostgreSQL 事务内数据，再写 Milvus，最后提交事务。"""
    events: list[str] = []
    monkeypatch.setattr(pipeline_module, "IngestRepository", _FakeRepository)
    pipeline = _build_pipeline(events)
    document, chunker = _build_document_and_chunker()

    result = await pipeline.ingest(document, chunker, upload_images=False)

    assert result.status == "indexed"
    assert events == [
        "begin",
        "pg_save",
        "vector_delete",
        "vector_add",
        "commit",
    ]


async def test_pipeline_rolls_back_database_when_milvus_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证 Milvus 写入失败时回滚 PostgreSQL 事务，不留半成功状态。"""
    events: list[str] = []
    monkeypatch.setattr(pipeline_module, "IngestRepository", _FakeRepository)
    pipeline = _build_pipeline(events, fail_add=True)
    document, chunker = _build_document_and_chunker()

    with pytest.raises(RuntimeError, match="milvus unavailable"):
        await pipeline.ingest(document, chunker, upload_images=False)

    assert events == [
        "begin",
        "pg_save",
        "vector_delete",
        "vector_add",
        "rollback",
    ]
