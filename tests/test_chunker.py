from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import PROJECT_ROOT
from scripts.chunker import DocumentChunker
from scripts.dry_run import run_dry_run
from scripts.exceptions import ImageValidationError
from scripts.image_registry import ImageRegistry
from scripts.loader import load_document


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_data_root(tmp_path: Path) -> tuple[Path, ImageRegistry]:
    data_dir = tmp_path / "data"
    images_dir = data_dir / "images"
    images_dir.mkdir(parents=True)
    (images_dir / "demo.png").write_bytes(b"fake-png-content")
    return data_dir, ImageRegistry(images_dir)


def _load(data_dir: Path, relative: str, source_type: str):
    return load_document(data_dir / relative, source_type, data_dir)  # type: ignore[arg-type]


def test_product_doc_parent_child_and_image_binding(tmp_path: Path) -> None:
    data_dir, registry = _make_data_root(tmp_path)
    path = data_dir / "docs" / "demo-doc.md"
    _write(
        path,
        "---\n"
        "doc_id: demo-doc\n"
        "title: 演示文档\n"
        "edition: cloud\n"
        "topic: workflow\n"
        "---\n\n"
        "导语说明。\n\n"
        "## 配置 {#config}\n\n"
        "### 基础\n\n"
        "这是一段配置说明。\n\n"
        "![示意图](../images/demo.png)\n\n"
        "### 高级\n\n"
        "这是高级配置说明。\n",
    )
    chunker = DocumentChunker(registry)
    result = chunker.chunk(_load(data_dir, "docs/demo-doc.md", "product_doc"))

    assert [parent.heading_path for parent in result.parents] == [[], ["配置"]]
    first, config = result.parents
    assert first.parent_id == "demo-doc#p000"
    assert "导语说明" in first.content
    assert config.image_ids and len(config.image_ids) == 1
    assert len(config.images) == 1
    assert config.images[0].alt_text == "示意图"

    config_children = [child for child in result.children if child.parent_id == config.parent_id]
    assert config_children[0].chunk_id == "demo-doc#p001#c00"
    assert config_children[0].text.startswith("演示文档 > 配置")
    assert "[图片：示意图]" in "\n".join(child.content for child in config_children)
    assert all(child.image_ids == config.image_ids for child in config_children)


def test_product_doc_without_headings_becomes_single_parent(tmp_path: Path) -> None:
    data_dir, registry = _make_data_root(tmp_path)
    path = data_dir / "docs" / "no-heading.md"
    _write(
        path,
        "---\n"
        "doc_id: no-heading\n"
        "title: 无标题文档\n"
        "edition: self-host\n"
        "topic: deployment\n"
        "---\n\n"
        "只有正文，没有 Markdown 标题。\n",
    )
    result = DocumentChunker(registry).chunk(_load(data_dir, "docs/no-heading.md", "product_doc"))
    assert len(result.parents) == 1
    assert result.parents[0].heading_path == []
    assert len(result.children) == 1


def test_sop_sections_and_skipped_section(tmp_path: Path) -> None:
    data_dir, registry = _make_data_root(tmp_path)
    path = data_dir / "sop" / "sop-a-demo.md"
    _write(
        path,
        "---\n"
        "sop_id: sop-a-demo\n"
        "title: 演示 SOP\n"
        "tenant_id: tenant-a\n"
        "acl_groups: [agent, admin]\n"
        "edition: cloud\n"
        "topic: workflow\n"
        "---\n\n"
        "# 演示 SOP\n\n"
        "## 适用症状\n\n- 症状一\n\n"
        "## 排查与处理步骤\n\n1. 步骤一\n\n"
        "## 依据文档\n\n- [来源](https://example.com)\n",
    )
    result = DocumentChunker(registry).chunk(_load(data_dir, "sop/sop-a-demo.md", "sop"))
    assert [parent.heading_path for parent in result.parents] == [["适用症状"], ["排查与处理步骤"]]
    assert "依据文档" in result.skipped_sections
    assert all("依据文档" not in child.content for child in result.children)


def test_ticket_sections_skip_metadata_and_comments(tmp_path: Path) -> None:
    data_dir, registry = _make_data_root(tmp_path)
    path = data_dir / "tickets" / "DFY-ISSUE-1.md"
    _write(
        path,
        "---\n"
        "ticket_id: DFY-ISSUE-1\n"
        "title: 演示工单\n"
        "topic: workflow\n"
        "suggested_acl_groups: [agent, admin]\n"
        "---\n\n"
        "# 演示工单\n\n"
        "## 元数据\n\n| 字段 | 值 |\n\n"
        "## 问题描述\n\n问题正文\n\n"
        "## 处理结论\n\n结论正文\n\n"
        "## 评论（展示 1 / 全部 1）\n\n评论内容\n",
    )
    result = DocumentChunker(registry).chunk(_load(data_dir, "tickets/DFY-ISSUE-1.md", "ticket"))
    assert [parent.heading_path for parent in result.parents] == [["问题描述"], ["处理结论"]]
    assert "元数据" in result.skipped_sections
    assert "评论" in result.skipped_sections


def test_invalid_image_fails_document(tmp_path: Path) -> None:
    data_dir, registry = _make_data_root(tmp_path)
    path = data_dir / "docs" / "bad-image.md"
    _write(
        path,
        "---\n"
        "doc_id: bad-image\n"
        "title: 图片缺失\n"
        "edition: cloud\n"
        "topic: workflow\n"
        "---\n\n"
        "![缺失](../images/missing.png)\n",
    )
    with pytest.raises(ImageValidationError, match="不存在"):
        DocumentChunker(registry).chunk(_load(data_dir, "docs/bad-image.md", "product_doc"))


def test_dry_run_project_dataset_summary() -> None:
    report = run_dry_run(PROJECT_ROOT / "data")
    assert not report.errors
    assert len(report.documents) == 80
    assert all(item.parents for item in report.documents)
    assert all(item.children for item in report.documents)
    assert all(child.char_count <= 600 for item in report.documents for child in item.children)
    assert not report.warnings
