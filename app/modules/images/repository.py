"""图片上传的 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import ImageAsset


class ImageUploadRepository:
    """封装图片资产按内容和文件名查询及新增。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_sha256(self, sha256: str, tenant_scope: str) -> ImageAsset | None:
        """按内容、归属范围和状态查询已存在的图片资产。"""
        # 1. 同一归属范围内相同内容复用同一个稳定 image_id，按创建时间取最早记录。
        stmt = (
            select(ImageAsset)
            .where(
                ImageAsset.sha256 == sha256,
                ImageAsset.tenant_scope == tenant_scope,
                ImageAsset.status == "active",
            )
            .order_by(ImageAsset.created_at.asc(), ImageAsset.image_id.asc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_file_name(self, file_name: str, tenant_scope: str) -> ImageAsset | None:
        """按归属范围、对象 key 或元数据文件名查询已有图片资产。"""
        # 1. 只匹配同一归属范围的图片，兼容种子图片和在线图片（metadata.file_name）。
        stmt = (
            select(ImageAsset)
            .where(
                ImageAsset.tenant_scope == tenant_scope,
                or_(
                    ImageAsset.storage_key == file_name,
                    ImageAsset.asset_metadata["file_name"].astext == file_name,
                ),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add(self, asset: ImageAsset) -> None:
        """新增图片资产并立即 flush，供同批次后续查重。"""
        self._session.add(asset)
        await self._session.flush()
