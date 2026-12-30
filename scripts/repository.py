"""离线入库的 PostgreSQL 幂等查询与写库。"""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import Document, DocumentImage, ImageAsset, ParentChunk
from scripts.schemas import ChunkedDocument, LoadedDocument


class IngestRepository:
    """封装离线入库所需的数据访问方法。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_document(self, doc_id: str) -> Document | None:
        """按 doc_id 查询已有文档，用于内容哈希幂等判断。"""
        return await self.session.get(Document, doc_id)

    async def save_document_bundle(
        self,
        document: LoadedDocument,
        chunked: ChunkedDocument,
    ) -> None:
        """在调用方事务内保存图片、文档、父块和图片绑定。"""
        # 1. 先 upsert 图片资产，保证绑定表外键存在。
        for asset in chunked.image_assets.values():
            await self.session.merge(
                ImageAsset(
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
                    asset_metadata=asset.metadata,
                )
            )

        # 2. upsert 文档元数据。
        await self.session.merge(
            Document(
                doc_id=document.doc_id,
                source_type=document.source_type,
                source_id=document.doc_id,
                title=document.title,
                edition=document.edition,
                topic=document.topic,
                tenant_scope=document.tenant_scope,
                acl_groups=list(document.acl_groups),
                source_path=document.source_path,
                source_url=document.source_url,
                source_commit=document.source_commit,
                content_hash=document.content_hash,
                status="active",
                doc_metadata=document.metadata,
            )
        )
        await self.session.flush()

        # 3. 删除旧父块（图片绑定随外键级联删除），再写入新父块和绑定。
        await self.session.execute(delete(ParentChunk).where(ParentChunk.doc_id == document.doc_id))
        self.session.add_all(
            [
                ParentChunk(
                    parent_id=parent.parent_id,
                    doc_id=parent.doc_id,
                    parent_index=parent.parent_index,
                    heading_path=list(parent.heading_path),
                    title=parent.title,
                    content=parent.content,
                    char_count=parent.char_count,
                    content_hash=parent.content_hash,
                    source_url=parent.source_url,
                    edition=parent.edition,
                    topic=parent.topic,
                    tenant_scope=parent.tenant_scope,
                    acl_groups=list(parent.acl_groups),
                    image_ids=list(parent.image_ids),
                )
                for parent in chunked.parents
            ]
        )
        await self.session.flush()
        self.session.add_all(
            [
                DocumentImage(
                    doc_id=binding.doc_id,
                    parent_id=binding.parent_id,
                    image_id=binding.image_id,
                    order_index=binding.order_index,
                    alt_text=binding.alt_text,
                    caption=binding.caption,
                    heading_path=list(binding.heading_path),
                    binding_metadata=binding.metadata,
                )
                for parent in chunked.parents
                for binding in parent.images
            ]
        )
        await self.session.flush()
