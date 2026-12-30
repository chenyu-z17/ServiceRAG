"""文档管理 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.modules.documents.schemas import DocumentSourceType, DocumentStatus
from app.rag.acl import build_document_acl_conditions
from app.rag.models import Document, DocumentImage, ImageAsset, ParentChunk


def _escape_like(keyword: str) -> str:
    """转义 LIKE 通配符并拼成包含匹配模式。"""
    # 1. 先转义反斜杠，再转义 % 和 _，避免用户输入被当成通配符。
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class DocumentRepository:
    """封装文档列表、详情查询与状态更新。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_documents(
        self,
        scope: AccessScope,
        *,
        page: int,
        page_size: int,
        source_type: DocumentSourceType | None = None,
        status: DocumentStatus | None = None,
        q: str | None = None,
    ) -> tuple[list[Document], int]:
        """按服务端 ACL、筛选条件分页查询文档。

        参数:
            scope: 服务端构造的当前请求访问范围。
            page: 页码，从 1 开始。
            page_size: 每页条数。
            source_type: 可选的文档来源类型筛选。
            status: 可选的文档状态筛选。
            q: 可选的标题或文档 ID 关键字。

        返回值:
            (当前页文档列表, 过滤后的总条数)。
        """
        # 1. 拼接 ACL、来源类型、状态和关键字条件，列表与总数使用同一组条件。
        conditions = list(build_document_acl_conditions(scope))
        if source_type is not None:
            conditions.append(Document.source_type == source_type)
        if status is not None:
            conditions.append(Document.status == status)

        keyword = q.strip() if q else ""
        if keyword:
            pattern = _escape_like(keyword)
            conditions.append(
                or_(
                    Document.title.ilike(pattern, escape="\\"),
                    Document.doc_id.ilike(pattern, escape="\\"),
                )
            )

        # 2. 先查询过滤后的总数，空结果直接返回且不再执行分页查询。
        count_result = await self._session.scalar(
            select(func.count()).select_from(Document).where(*conditions)
        )
        total = int(count_result or 0)
        if total == 0:
            return [], 0

        # 3. 按更新时间倒序、doc_id 升序稳定分页。
        stmt = (
            select(Document)
            .where(*conditions)
            .order_by(Document.updated_at.desc(), Document.doc_id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total

    async def get_document(self, doc_id: str, scope: AccessScope) -> Document | None:
        """按文档 ID 和服务端 ACL 查询单个文档。

        参数:
            doc_id: 文档唯一 ID。
            scope: 服务端构造的当前请求访问范围。

        返回值:
            可访问的文档；不存在或不在权限范围内时返回 None。
        """
        # 1. 文档不存在和无权访问统一返回 None，由服务层转换为 404。
        conditions = [
            Document.doc_id == doc_id,
            *build_document_acl_conditions(scope),
        ]
        stmt = select(Document).where(*conditions)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_document_by_id(self, doc_id: str) -> Document | None:
        """按文档 ID 查询文档，不应用 ACL，供上传冲突校验使用。"""
        # 1. 直接按主键查询，由服务层判断归属和冲突。
        return await self._session.get(Document, doc_id)

    async def get_active_images_by_keys(
        self,
        storage_keys: list[str],
        tenant_scope: str,
    ) -> list[ImageAsset]:
        """按图片归属范围批量查询正文引用的 active 图片资产。"""
        # 1. 没有引用时直接返回空列表，避免生成空 IN 查询。
        if not storage_keys:
            return []
        # 2. 只匹配同一归属范围内的图片，兼容新上传的 metadata.file_name 与历史 storage_key。
        stmt = select(ImageAsset).where(
            ImageAsset.tenant_scope == tenant_scope,
            ImageAsset.status == "active",
            or_(
                ImageAsset.storage_key.in_(storage_keys),
                ImageAsset.asset_metadata["file_name"].astext.in_(storage_keys),
            ),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_document(self, document: Document) -> None:
        """删除文档行，父块和图片绑定由数据库外键级联删除。"""
        # 1. 删除文档并 flush，事务由服务层统一提交。
        await self._session.delete(document)
        await self._session.flush()

    async def update_status(self, document: Document, status: DocumentStatus) -> Document:
        """更新文档状态并刷新数据库触发器生成的更新时间。

        参数:
            document: 当前事务中加载的文档对象。
            status: 目标文档状态。

        返回值:
            已 flush 并刷新服务端字段的文档对象。
        """
        # 1. 修改状态后 flush 触发 updated_at 更新，再刷新对象返回最新值。
        document.status = status
        await self._session.flush()
        await self._session.refresh(document)
        return document

    async def get_document_counts(self, doc_id: str) -> tuple[int, int]:
        """统计文档的父块数量和去重图片数量。

        参数:
            doc_id: 文档唯一 ID。

        返回值:
            (父块数量, 去重后的图片数量)。
        """
        # 1. 父块数量来自 parent_chunks 表。
        parent_result = await self._session.scalar(
            select(func.count()).select_from(ParentChunk).where(ParentChunk.doc_id == doc_id)
        )
        parent_count = int(parent_result or 0)

        # 2. 图片数量按 document_images 中的 image_id 去重统计。
        image_result = await self._session.scalar(
            select(func.count(func.distinct(DocumentImage.image_id))).where(
                DocumentImage.doc_id == doc_id
            )
        )
        image_count = int(image_result or 0)
        return parent_count, image_count
