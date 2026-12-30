"""在线检索的 PostgreSQL 父块、文档和图片回查。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import Document, DocumentImage, ImageAsset, ParentChunk


class RetrievalRepository:
    """封装在线检索回查所需的数据访问方法。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_parent_chunks_by_ids(self, parent_ids: list[str]) -> list[ParentChunk]:
        """按父块 ID 批量回查父块。"""
        if not parent_ids:
            return []
        stmt = select(ParentChunk).where(ParentChunk.parent_id.in_(parent_ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_documents_by_ids(self, doc_ids: list[str]) -> list[Document]:
        """按文档 ID 批量回查文档元数据。"""
        if not doc_ids:
            return []
        stmt = select(Document).where(Document.doc_id.in_(doc_ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_image_bindings_by_parent_ids(
        self, parent_ids: list[str]
    ) -> list[tuple[DocumentImage, ImageAsset]]:
        """查询父块绑定的可用图片，供检索结果展示。"""
        if not parent_ids:
            return []
        stmt = (
            select(DocumentImage, ImageAsset)
            .join(ImageAsset, DocumentImage.image_id == ImageAsset.image_id)
            .where(
                DocumentImage.parent_id.in_(parent_ids),
                ImageAsset.status == "active",
            )
            .order_by(DocumentImage.parent_id, DocumentImage.order_index)
        )
        result = await self.session.execute(stmt)
        return [(binding, asset) for binding, asset in result.all()]

    async def get_image_access_candidates(
        self, image_id: str
    ) -> list[tuple[ImageAsset, ParentChunk, Document]]:
        """查询图片资产及其绑定的父块和文档，用于受保护图片 ACL 校验。"""
        # 1. 只返回 active 状态的图片与文档，由服务层按当前 AccessScope 决定是否可读。
        stmt = (
            select(ImageAsset, ParentChunk, Document)
            .join(DocumentImage, DocumentImage.image_id == ImageAsset.image_id)
            .join(ParentChunk, ParentChunk.parent_id == DocumentImage.parent_id)
            .join(Document, Document.doc_id == ParentChunk.doc_id)
            .where(
                ImageAsset.image_id == image_id,
                ImageAsset.status == "active",
                Document.status == "active",
            )
        )
        result = await self.session.execute(stmt)
        return [(asset, parent, document) for asset, parent, document in result.all()]
