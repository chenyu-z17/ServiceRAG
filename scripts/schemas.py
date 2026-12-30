"""入库流水线的数据结构，字段与 PostgreSQL / Milvus 设计保持一致。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

# 支持入库的三类知识来源。
SourceType = Literal["product_doc", "sop", "ticket"]


@dataclass(slots=True)
class LoadedDocument:
    """从 Markdown 文件加载出的统一文档记录。"""

    doc_id: str  # 文档唯一 ID：doc_id / sop_id / ticket_id
    source_type: SourceType  # 来源类型：产品文档、SOP、工单
    title: str  # 文档标题
    edition: str  # 适用版本：cloud / self-host / both
    topic: str  # 知识主题，用于后续过滤
    tenant_scope: str  # 租户范围；"*" 表示所有租户共享
    acl_groups: list[str]  # 可见角色列表
    source_path: str  # 数据集内相对路径
    source_url: str | None  # 上游来源链接
    source_commit: str | None  # 上游文档提交号
    content_hash: str  # frontmatter + 正文的 SHA-256
    body: str  # Markdown 正文
    frontmatter: dict[str, Any]  # 原始 YAML frontmatter
    metadata: dict[str, Any]  # 未映射到固定列的扩展元数据
    file_path: Path  # 本地文件路径


@dataclass(slots=True)
class ImageAsset:
    """图片资产元数据，对应 image_assets 表。"""

    image_id: str  # 由图片内容 SHA-256 派生的稳定 ID
    storage_key: str  # 相对 images 根目录的存储路径
    source_url: str | None  # manifest 中记录的来源链接
    mime_type: str  # 图片 MIME 类型
    file_size: int  # 文件字节数
    sha256: str  # 图片内容 SHA-256
    width: int | None = None  # 图片宽度，当前阶段未读取
    height: int | None = None  # 图片高度，当前阶段未读取
    status: str = "active"  # 资产状态：active / failed
    tenant_scope: str = "*"  # 图片归属：* 表示全局产品图片，否则为租户 ID
    metadata: dict[str, Any] = field(default_factory=dict)  # manifest 扩展信息


@dataclass(slots=True)
class DocumentImageBinding:
    """父块与图片的绑定关系，对应 document_images 表。"""

    doc_id: str  # 所属文档 ID
    parent_id: str  # 所属父块 ID
    image_id: str  # 被引用图片 ID
    order_index: int  # 在所属父块内的图片出现顺序，从 0 开始
    alt_text: str | None  # 图片 alt 文本
    caption: str | None  # 图片 caption
    heading_path: list[str]  # 图片所在标题路径
    metadata: dict[str, Any] = field(default_factory=dict)  # 原始路径和占位文本


@dataclass(slots=True)
class ParentChunk:
    """父块记录，对应 parent_chunks 表。"""

    parent_id: str  # {doc_id}#p000
    doc_id: str  # 所属文档 ID
    parent_index: int  # 文档内父块顺序号
    heading_path: list[str]  # 例如 ["知识库", "索引方式"]
    title: str  # 父块标题
    content: str  # 完整 Markdown 原文（保留图片相对路径）
    char_count: int  # 正文字符数
    content_hash: str  # 父块内容 SHA-256
    source_url: str | None  # 来源链接
    edition: str  # 适用版本
    topic: str  # 知识主题
    tenant_scope: str  # 租户范围
    acl_groups: list[str]  # 可见角色列表
    image_ids: list[str] = field(default_factory=list)  # 去重后的图片 ID，按出现顺序
    images: list[DocumentImageBinding] = field(default_factory=list)  # 每次图片出现


@dataclass(slots=True)
class ChildChunk:
    """子块记录，后续写入 Milvus child_chunks。"""

    chunk_id: str  # {parent_id}#c00
    parent_id: str  # 所属父块 ID
    doc_id: str  # 所属文档 ID
    child_index: int  # 在所属父块内的子块序号
    content: str  # 图片占位文本版本，保留 Markdown 结构
    text: str  # content + 文档标题/heading_path 前缀，后续写入 Milvus text
    char_count: int  # text 字符数
    content_hash: str  # text SHA-256
    source_type: SourceType  # 来源类型
    edition: str  # 适用版本
    topic: str  # 知识主题
    tenant_scope: str  # 租户范围
    acl_groups: list[str]  # 可见角色列表
    heading_path: list[str]  # 子块所在标题路径
    source_url: str | None  # 来源链接
    image_ids: list[str] = field(default_factory=list)  # 所属父块引用的图片 ID


@dataclass(slots=True)
class ChunkedDocument:
    """一篇文档解析、分块后的完整结果。"""

    document: LoadedDocument  # 原始文档记录
    parents: list[ParentChunk] = field(default_factory=list)  # 父块列表
    children: list[ChildChunk] = field(default_factory=list)  # 子块列表
    image_assets: dict[str, ImageAsset] = field(default_factory=dict)  # 本文档引用的去重图片
    warnings: list[str] = field(default_factory=list)  # 非致命提示
    skipped_sections: list[str] = field(default_factory=list)  # 被跳过的章节，如依据文档

    @property
    def image_reference_count(self) -> int:
        """父块中记录的全部图片出现次数。

        参数:
            无。

        返回值:
            图片引用总次数。
        """
        # 1. 累加所有父块中的图片出现次数。
        return sum(len(parent.images) for parent in self.parents)
