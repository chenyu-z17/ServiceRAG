"""离线入库流水线：内容幂等判断、Milvus 向量写入、PostgreSQL 元数据写入。"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document as LangChainDocument
from langchain_milvus import Milvus
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infra.database import get_session_factory
from app.infra.storage import ObjectStorage, create_object_storage
from scripts.chunker import DocumentChunker
from scripts.repository import IngestRepository
from scripts.schemas import ChunkedDocument, LoadedDocument


@dataclass(slots=True)
class IngestResult:
    """单篇文档的入库结果。"""

    doc_id: str
    status: str  # indexed / skipped
    parent_count: int = 0
    child_count: int = 0
    image_count: int = 0


class IngestPipeline:
    """把一篇文档写入 Milvus 和 PostgreSQL。"""

    def __init__(
        self,
        vector_store: Milvus,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        storage: ObjectStorage | None = None,
    ) -> None:
        self._vector_store = vector_store
        self._session_factory = session_factory or get_session_factory()
        self._storage = storage or create_object_storage()

    async def ingest(
        self,
        document: LoadedDocument,
        chunker: DocumentChunker,
        *,
        force: bool = False,
        upload_images: bool = True,
    ) -> IngestResult:
        """未变化时跳过；否则依次写 Milvus 和 PostgreSQL。"""
        # 1. 幂等判断：文档仍为 active 且内容哈希一致时跳过。
        if not force:
            async with self._session_factory() as session:
                existing = await IngestRepository(session).get_document(document.doc_id)
            if (
                existing is not None
                and existing.status == "active"
                and existing.content_hash == document.content_hash
            ):
                return IngestResult(doc_id=document.doc_id, status="skipped")

        # 2. 分块后上传图片；在线文档的图片已由上传接口写入对象存储，可跳过重复上传。
        chunked = chunker.chunk(document)
        if upload_images:
            await self._upload_images(chunked, chunker.image_registry.images_dir)

        # 3. 在单个 PostgreSQL 事务内先写入文档、父块和图片绑定，再写 Milvus 子块；
        #    Milvus 失败时回滚数据库事务，避免向量已替换而数据库仍是旧版本。
        async with self._session_factory() as session:
            async with session.begin():
                await IngestRepository(session).save_document_bundle(document, chunked)
                await self._write_vectors(chunked)

        return IngestResult(
            doc_id=document.doc_id,
            status="indexed",
            parent_count=len(chunked.parents),
            child_count=len(chunked.children),
            image_count=len(chunked.image_assets),
        )

    async def _upload_images(self, chunked: ChunkedDocument, images_dir: Path) -> None:
        """把本文档引用的图片上传到对象存储。"""
        # 1. 逐张读取本地校验通过的图片并写入对象存储。
        root = images_dir.resolve()
        for asset in chunked.image_assets.values():
            source = (root / asset.storage_key).resolve()
            source.relative_to(root)
            content = await asyncio.to_thread(source.read_bytes)
            await self._storage.upload_bytes(asset.storage_key, content, asset.mime_type)

    async def _write_vectors(self, chunked: ChunkedDocument) -> None:
        """删除该文档旧向量，并写入新的子块向量。"""
        if self._vector_store.client.has_collection(self._vector_store.collection_name):
            doc_id_expr = json.dumps(chunked.document.doc_id, ensure_ascii=False)
            await self._vector_store.adelete(expr=f"doc_id == {doc_id_expr}")

        if not chunked.children:
            return

        documents = [
            LangChainDocument(
                page_content=child.text,
                metadata={
                    "parent_id": child.parent_id,
                    "doc_id": child.doc_id,
                    "source_type": child.source_type,
                    "edition": child.edition,
                    "topic": child.topic,
                    "tenant_scope": child.tenant_scope,
                    "acl_groups": list(child.acl_groups),
                    "heading_path": list(child.heading_path),
                    "source_url": child.source_url or "",
                    "image_ids": list(child.image_ids),
                },
            )
            for child in chunked.children
        ]
        ids = [child.chunk_id for child in chunked.children]
        await self._vector_store.aadd_documents(documents, ids=ids)
