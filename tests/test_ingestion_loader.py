from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import PROJECT_ROOT
from scripts.exceptions import DocumentLoadError
from scripts.loader import load_document, load_documents, split_frontmatter


def _write(path: Path, text: str) -> None:
    """把文本写入指定路径，并自动创建父目录。

    参数:
        path: 文件路径。
        text: 待处理的 Markdown 文本。

    返回值:
        无返回值。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_split_frontmatter() -> None:
    """验证 frontmatter 与正文拆分。

    参数:
        无。

    返回值:
        无返回值。
    """
    frontmatter, body = split_frontmatter("---\ndoc_id: demo\ntitle: 示例\n---\n\n# 标题\n\n正文\n")
    assert frontmatter == {"doc_id": "demo", "title": "示例"}
    assert body == "# 标题\n\n正文\n"


def test_split_frontmatter_requires_delimiters() -> None:
    """验证缺少分隔符时抛出加载错误。

    参数:
        无。

    返回值:
        无返回值。
    """
    with pytest.raises(DocumentLoadError):
        split_frontmatter("# 没有 frontmatter")
    with pytest.raises(DocumentLoadError):
        split_frontmatter("---\ndoc_id: demo\n# 没有结束分隔符")


def test_load_document_maps_three_sources(tmp_path: Path) -> None:
    """验证三类数据源到统一文档字段的映射。

    参数:
        tmp_path: pytest 提供的临时目录。

    返回值:
        无返回值。
    """
    data_dir = tmp_path / "data"
    docs_path = data_dir / "docs" / "demo-doc.md"
    sop_path = data_dir / "sop" / "sop-a-demo.md"
    ticket_path = data_dir / "tickets" / "DFY-ISSUE-1.md"

    _write(
        docs_path,
        "---\n"
        "doc_id: demo-doc\n"
        "title: 演示文档\n"
        "edition: cloud\n"
        "topic: workflow\n"
        "source_path: zh/demo.mdx\n"
        "source_url: https://example.com/demo\n"
        "source_commit: abc123\n"
        "---\n\n# 演示\n",
    )
    _write(
        sop_path,
        "---\n"
        "sop_id: sop-a-demo\n"
        "title: 演示 SOP\n"
        "tenant_id: tenant-a\n"
        "acl_groups: [agent, admin]\n"
        "edition: cloud\n"
        "topic: workflow\n"
        "severity: high\n"
        "source_docs:\n"
        "  - doc_id: demo-doc\n"
        "    source_url: https://example.com/source\n"
        "---\n\n# SOP\n",
    )
    _write(
        ticket_path,
        "---\n"
        "ticket_id: DFY-ISSUE-1\n"
        "title: 演示工单\n"
        "topic: workflow\n"
        "status: closed\n"
        "source_url: https://example.com/issue/1\n"
        "suggested_acl_groups: [agent, admin]\n"
        "---\n\n# 工单\n",
    )

    documents = load_documents(data_dir)
    assert [item.doc_id for item in documents] == [
        "demo-doc",
        "sop-a-demo",
        "DFY-ISSUE-1",
    ]
    doc, sop, ticket = documents

    assert doc.source_type == "product_doc"
    assert doc.source_path == "docs/demo-doc.md"
    assert doc.tenant_scope == "*"
    assert doc.acl_groups == ["customer", "agent", "admin"]
    assert doc.metadata["upstream_source_path"] == "zh/demo.mdx"
    assert doc.content_hash

    assert sop.source_type == "sop"
    assert sop.tenant_scope == "tenant-a"
    assert sop.acl_groups == ["agent", "admin"]
    assert sop.source_url == "https://example.com/source"
    assert sop.metadata["severity"] == "high"

    assert ticket.source_type == "ticket"
    assert ticket.tenant_scope == "*"
    assert ticket.edition == "both"
    assert ticket.acl_groups == ["agent", "admin"]
    # 工单自身状态保存在 metadata，不能覆盖 documents.status。
    assert ticket.metadata["status"] == "closed"


def test_load_document_requires_required_fields(tmp_path: Path) -> None:
    """验证缺少 doc_id 时抛出加载错误。

    参数:
        tmp_path: pytest 提供的临时目录。

    返回值:
        无返回值。
    """
    data_dir = tmp_path / "data"
    path = data_dir / "docs" / "bad.md"
    _write(path, "---\ntitle: 缺少 doc_id\nedition: cloud\n---\n\n正文\n")
    with pytest.raises(DocumentLoadError, match="doc_id"):
        load_document(path, "product_doc", data_dir)


def test_load_project_dataset_counts() -> None:
    """验证项目数据集的文档数量与来源分布。

    参数:
        无。

    返回值:
        无返回值。
    """
    documents = load_documents(PROJECT_ROOT / "data")
    assert len(documents) == 80
    assert sum(item.source_type == "product_doc" for item in documents) == 30
    assert sum(item.source_type == "sop" for item in documents) == 20
    assert sum(item.source_type == "ticket" for item in documents) == 30
    assert all(item.content_hash for item in documents)
    assert all(item.source_path.startswith(("docs/", "sop/", "tickets/")) for item in documents)
