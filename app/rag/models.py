"""PostgreSQL ORM 模型，对应文档、父块、图片和图片绑定四张表。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class Document(Base):
    """文档元数据表 documents。"""

    __tablename__ = "documents"

    doc_id: Mapped[str] = mapped_column(Text, primary_key=True)  # 统一文档 ID
    source_type: Mapped[str] = mapped_column(Text, nullable=False)  # 来源类型
    source_id: Mapped[str] = mapped_column(Text, nullable=False)  # 原始来源 ID
    title: Mapped[str] = mapped_column(Text, nullable=False)  # 文档标题
    edition: Mapped[str] = mapped_column(Text, nullable=False, default="both")  # 适用版本
    topic: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 知识主题
    tenant_scope: Mapped[str] = mapped_column(Text, nullable=False, default="*")  # 租户范围
    acl_groups: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    source_path: Mapped[str | None] = mapped_column(Text)  # 数据集内相对路径
    source_url: Mapped[str | None] = mapped_column(Text)  # 来源链接
    source_commit: Mapped[str | None] = mapped_column(Text)  # 来源提交号
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)  # 全文内容哈希
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")  # 文档状态
    doc_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ParentChunk(Base):
    """父块全文表 parent_chunks。"""

    __tablename__ = "parent_chunks"

    parent_id: Mapped[str] = mapped_column(Text, primary_key=True)  # 父块 ID
    doc_id: Mapped[str] = mapped_column(
        Text, ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False
    )
    parent_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 文档内父块顺序号
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 父块标题
    content: Mapped[str] = mapped_column(Text, nullable=False)  # 父块 Markdown 正文
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 字符数
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)  # 父块内容哈希
    source_url: Mapped[str | None] = mapped_column(Text)  # 来源链接
    edition: Mapped[str] = mapped_column(Text, nullable=False, default="both")  # 适用版本
    topic: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 知识主题
    tenant_scope: Mapped[str] = mapped_column(Text, nullable=False, default="*")  # 租户范围
    acl_groups: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    image_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ImageAsset(Base):
    """图片资产元数据表 image_assets。"""

    __tablename__ = "image_assets"
    __table_args__ = (
        UniqueConstraint("tenant_scope", "sha256", name="uq_image_assets_scope_sha256"),
    )

    image_id: Mapped[str] = mapped_column(String(32), primary_key=True)  # 稳定图片 ID
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)  # 相对 images 的路径
    tenant_scope: Mapped[str] = mapped_column(Text, nullable=False, default="*")  # 全局或租户范围
    source_url: Mapped[str | None] = mapped_column(Text)  # 图片来源链接
    mime_type: Mapped[str] = mapped_column(Text, nullable=False, default="image/png")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)  # 文件大小
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)  # 内容哈希
    width: Mapped[int | None] = mapped_column(Integer)  # 图片宽度
    height: Mapped[int | None] = mapped_column(Integer)  # 图片高度
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    asset_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DocumentImage(Base):
    """父块与图片的绑定表 document_images。"""

    __tablename__ = "document_images"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    doc_id: Mapped[str] = mapped_column(
        Text, ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[str] = mapped_column(
        Text, ForeignKey("parent_chunks.parent_id", ondelete="CASCADE"), nullable=False
    )
    image_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("image_assets.image_id", ondelete="RESTRICT"), nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 父块内出现顺序
    alt_text: Mapped[str | None] = mapped_column(Text)  # 图片 alt 文本
    caption: Mapped[str | None] = mapped_column(Text)  # 图片说明
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    binding_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
