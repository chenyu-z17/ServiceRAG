"""离线预检：只做加载、分块和图片校验，不写数据库、不调用模型。

运行方式：
    uv run python scripts/dry_run.py --data-dir data
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings  # noqa: E402
from scripts.chunker import ChunkerConfig, DocumentChunker  # noqa: E402
from scripts.exceptions import DocumentLoadError, ImageValidationError  # noqa: E402
from scripts.image_registry import ImageRegistry  # noqa: E402
from scripts.loader import iter_source_files, load_document  # noqa: E402
from scripts.schemas import ChunkedDocument  # noqa: E402


@dataclass(slots=True)
class DryRunError:
    source: str
    message: str


@dataclass(slots=True)
class DryRunReport:
    data_dir: Path
    config: ChunkerConfig
    documents: list[ChunkedDocument] = field(default_factory=list)
    errors: list[DryRunError] = field(default_factory=list)

    @property
    def warnings(self) -> list[str]:
        return [
            f"{item.document.doc_id}: {warning}"
            for item in self.documents
            for warning in item.warnings
        ]


def run_dry_run(
    data_dir: Path,
    sources: list[str] | None = None,
    doc_ids: list[str] | None = None,
    config: ChunkerConfig | None = None,
) -> DryRunReport:
    """逐篇执行加载、分块和图片校验，单篇失败只记录错误。"""
    resolved_data_dir = data_dir.resolve()
    config = config or ChunkerConfig()
    registry = ImageRegistry(resolved_data_dir / "images")
    chunker = DocumentChunker(registry, config)
    wanted_ids = set(doc_ids) if doc_ids else None
    report = DryRunReport(data_dir=resolved_data_dir, config=config)

    for path, source_type in iter_source_files(resolved_data_dir, sources):
        if wanted_ids is not None and path.stem not in wanted_ids:
            continue
        try:
            report.documents.append(
                chunker.chunk(load_document(path, source_type, resolved_data_dir))
            )
        except (DocumentLoadError, ImageValidationError) as exc:
            report.errors.append(DryRunError(source=str(path), message=str(exc)))
    return report


def format_report_text(report: DryRunReport, *, show_docs: int = 0) -> str:
    """生成终端可读的简单汇总报告。"""
    parents = sum(len(item.parents) for item in report.documents)
    children = sum(len(item.children) for item in report.documents)
    images = len({key for item in report.documents for key in item.image_assets})
    lines = [
        "=== ServiceRAG 入库 Dry Run ===",
        f"数据目录: {report.data_dir}",
        f"文档: {len(report.documents)} | 父块: {parents} | 子块: {children} | 图片: {images}",
    ]
    warnings = report.warnings
    if warnings:
        lines.append(f"警告（{len(warnings)}）:")
        lines.extend(f"  - {warning}" for warning in warnings)
    if report.errors:
        lines.append(f"错误（{len(report.errors)}）:")
        lines.extend(f"  - {error.source}: {error.message}" for error in report.errors)
    if show_docs > 0:
        lines.append("--- 预览 ---")
        for item in report.documents[:show_docs]:
            document = item.document
            lines.append(
                f"[{document.doc_id}] {document.title} | "
                f"parents={len(item.parents)} children={len(item.children)} "
                f"images={len(item.image_assets)}"
            )
            for child in item.children[:3]:
                preview = " ".join(child.content.split())[:80]
                lines.append(f"  {child.chunk_id}: {preview}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="servicerag-dry-run")
    parser.add_argument("--data-dir", help="数据目录，默认读取 INGESTION__DATA_DIR 或 data")
    parser.add_argument(
        "--source",
        action="append",
        choices=["docs", "sop", "tickets", "product_doc", "ticket"],
        dest="sources",
    )
    parser.add_argument("--doc-id", action="append", dest="doc_ids")
    parser.add_argument("--show", type=int, default=0, help="预览前 N 篇文档")
    args = parser.parse_args(argv)

    settings = get_settings()
    raw_data_dir = args.data_dir or settings.ingestion.data_dir
    data_dir = Path(raw_data_dir)
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    data_dir = data_dir.resolve()
    ingestion = settings.ingestion
    config = ChunkerConfig(
        parent_max_chars=ingestion.parent_max_chars,
        child_chunk_size=ingestion.child_chunk_size,
        child_chunk_overlap=ingestion.child_chunk_overlap,
        min_child_chars=ingestion.min_child_chars,
    )
    report = run_dry_run(data_dir, args.sources, args.doc_ids, config)
    print(format_report_text(report, show_docs=args.show))
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
