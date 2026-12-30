"""统一的父子分块：每个 H2 章节是父块，父块再切分为带标题前缀的子块。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.markdown import replace_images_with_placeholders
from scripts.image_registry import ImageResolver
from scripts.parser import split_h2_sections, split_markdown_text
from scripts.schemas import (
    ChildChunk,
    ChunkedDocument,
    DocumentImageBinding,
    ImageAsset,
    LoadedDocument,
    ParentChunk,
)
from scripts.utils import sha256_text

# 不同来源中不需要进入知识库的章节标题。
SKIPPED_SECTIONS: dict[str, set[str]] = {
    "product_doc": set(),
    "sop": {"依据文档"},
    "ticket": {"元数据", "评论"},
}


@dataclass(slots=True)
class ChunkerConfig:
    """父子分块参数。"""

    parent_max_chars: int = 2000
    child_chunk_size: int = 600
    child_chunk_overlap: int = 80
    min_child_chars: int = 120

    def __post_init__(self) -> None:
        if self.parent_max_chars <= 0:
            raise ValueError("parent_max_chars 必须大于 0")
        if self.child_chunk_size <= 0:
            raise ValueError("child_chunk_size 必须大于 0")
        if not 0 <= self.child_chunk_overlap < self.child_chunk_size:
            raise ValueError("child_chunk_overlap 必须满足 0 <= overlap < child_chunk_size")
        if self.min_child_chars < 0:
            raise ValueError("min_child_chars 不能小于 0")


class DocumentChunker:
    """把一篇文档切分为父块、子块，并记录图片绑定。"""

    def __init__(
        self,
        image_registry: ImageResolver,
        config: ChunkerConfig | None = None,
    ) -> None:
        self.image_registry = image_registry
        self.config = config or ChunkerConfig()

    def chunk(self, document: LoadedDocument) -> ChunkedDocument:
        """生成父块和子块，返回完整分块结果。"""
        parents: list[ParentChunk] = []
        image_assets: dict[str, ImageAsset] = {}
        warnings: list[str] = []
        skipped_sections: list[str] = []

        preamble, sections = split_h2_sections(document.body)
        skipped_names = SKIPPED_SECTIONS.get(document.source_type, set())
        sources: list[tuple[list[str], str]] = []
        if preamble and _has_body_text(preamble):
            sources.append(([], preamble))
        for section in sections:
            base_title = _base_title(section.title)
            if base_title in skipped_names:
                skipped_sections.append(base_title)
                continue
            sources.append(([section.title], section.raw))

        for heading_path, content in sources:
            self._emit_parents(document, heading_path, content, parents, image_assets)

        children: list[ChildChunk] = []
        for parent in parents:
            children.extend(self._make_children(document, parent, warnings))

        if not parents:
            warnings.append("未生成父块，请检查文档正文是否为空")
        if not children and parents:
            warnings.append("未生成子块，请检查父块内容或分块参数")
        return ChunkedDocument(
            document=document,
            parents=parents,
            children=children,
            image_assets=image_assets,
            warnings=warnings,
            skipped_sections=skipped_sections,
        )

    def _emit_parents(
        self,
        document: LoadedDocument,
        heading_path: list[str],
        content: str,
        parents: list[ParentChunk],
        image_assets: dict[str, ImageAsset],
    ) -> None:
        """把章节内容切成不超过 parent_max_chars 的父块，并解析图片引用。"""
        cleaned = content.strip()
        if not cleaned:
            return
        if len(cleaned) <= self.config.parent_max_chars:
            parts = [cleaned]
        else:
            parts = split_markdown_text(
                cleaned,
                max_chars=self.config.parent_max_chars,
                overlap_chars=0,
                min_chars=0,
            )

        for part in parts:
            parent_index = len(parents)
            parent_id = f"{document.doc_id}#p{parent_index:03d}"
            _, references = replace_images_with_placeholders(part)
            bindings: list[DocumentImageBinding] = []
            image_ids: list[str] = []
            for order_index, reference in enumerate(references):
                asset = self.image_registry.resolve(reference.raw_path)
                image_assets.setdefault(asset.image_id, asset)
                if asset.image_id not in image_ids:
                    image_ids.append(asset.image_id)
                bindings.append(
                    DocumentImageBinding(
                        doc_id=document.doc_id,
                        parent_id=parent_id,
                        image_id=asset.image_id,
                        order_index=order_index,
                        alt_text=reference.alt_text,
                        caption=reference.caption,
                        heading_path=list(heading_path),
                        metadata={
                            "raw_path": reference.raw_path,
                            "placeholder": reference.placeholder,
                        },
                    )
                )
            parents.append(
                ParentChunk(
                    parent_id=parent_id,
                    doc_id=document.doc_id,
                    parent_index=parent_index,
                    heading_path=list(heading_path),
                    title=heading_path[-1] if heading_path else document.title,
                    content=part,
                    char_count=len(part),
                    content_hash=sha256_text(part),
                    source_url=document.source_url,
                    edition=document.edition,
                    topic=document.topic,
                    tenant_scope=document.tenant_scope,
                    acl_groups=list(document.acl_groups),
                    image_ids=image_ids,
                    images=bindings,
                )
            )

    def _make_children(
        self,
        document: LoadedDocument,
        parent: ParentChunk,
        warnings: list[str],
    ) -> list[ChildChunk]:
        """把一个父块切成带“文档标题 > 章节路径”前缀的子块。"""
        processed, _ = replace_images_with_placeholders(parent.content)
        path_parts = list(parent.heading_path)
        if document.title and path_parts and path_parts[0] == document.title:
            path_parts = path_parts[1:]
        header_parts = [document.title] if document.title else []
        header_parts.extend(path_parts)
        header = " > ".join(part for part in header_parts if part)

        content_budget = self.config.child_chunk_size - len(header) - 2
        if content_budget < 100:
            content_budget = max(100, self.config.child_chunk_size // 2)
        overlap = min(self.config.child_chunk_overlap, max(0, content_budget - 1))
        pieces = split_markdown_text(
            processed,
            max_chars=content_budget,
            overlap_chars=overlap,
            min_chars=self.config.min_child_chars,
        )
        if not pieces and processed.strip():
            pieces = [processed.strip()]

        children: list[ChildChunk] = []
        for child_index, piece in enumerate(pieces):
            content = piece.strip()
            if not content:
                continue
            text = f"{header}\n\n{content}" if header else content
            children.append(
                ChildChunk(
                    chunk_id=f"{parent.parent_id}#c{child_index:02d}",
                    parent_id=parent.parent_id,
                    doc_id=document.doc_id,
                    child_index=child_index,
                    content=content,
                    text=text,
                    char_count=len(text),
                    content_hash=sha256_text(text),
                    source_type=document.source_type,
                    edition=document.edition,
                    topic=document.topic,
                    tenant_scope=document.tenant_scope,
                    acl_groups=list(document.acl_groups),
                    heading_path=list(parent.heading_path),
                    source_url=document.source_url,
                    image_ids=list(parent.image_ids),
                )
            )
        if not children:
            warnings.append(f"父块 {parent.parent_id} 未生成子块")
        return children


def _base_title(title: str) -> str:
    """去掉“评论（展示 10 条）”这类后缀，得到用于匹配的章节名。"""
    return re.split(r"[（(]", title, maxsplit=1)[0].strip()


def _has_body_text(text: str) -> bool:
    """判断导语中是否存在标题行以外的正文。"""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not re.match(r"^#{1,6}\s+", stripped):
            return True
    return False
