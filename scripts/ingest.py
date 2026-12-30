"""构建 RAG 知识库：加载 Markdown、分块并写入 Milvus 与 PostgreSQL。

运行方式：
    uv run python scripts/ingest.py --data-dir data
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path

# 保证直接运行脚本时能导入项目根目录下的 app 包。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.infra.database import close_database, init_database  # noqa: E402
from app.infra.storage import create_object_storage  # noqa: E402
from app.rag.vector_store import create_vector_store  # noqa: E402
from scripts.chunker import ChunkerConfig, DocumentChunker  # noqa: E402
from scripts.image_registry import ImageRegistry  # noqa: E402
from scripts.loader import iter_source_files, load_document  # noqa: E402
from scripts.pipeline import IngestPipeline  # noqa: E402

logger = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    """构建入库脚本的命令行参数解析器。

    参数:
        无。

    返回值:
        构建完成的 argparse 解析器。
    """
    # 1. 注册数据目录、数据源筛选、文档筛选和强制重建参数。
    parser = argparse.ArgumentParser(
        prog="servicerag-ingest",
        description="ServiceRAG 文档入库工具：写入 Milvus 与 PostgreSQL",
    )
    parser.add_argument("--data-dir", help="数据目录，默认读取 INGESTION__DATA_DIR 或 data")
    parser.add_argument(
        "--source",
        action="append",
        choices=["docs", "sop", "tickets", "product_doc", "ticket"],
        dest="sources",
        help="只处理指定数据源，可重复传入；默认处理 docs + sop + tickets",
    )
    parser.add_argument(
        "--doc-id",
        action="append",
        dest="doc_ids",
        help="只处理指定 doc_id/sop_id/ticket_id，可重复传入",
    )
    parser.add_argument("--force", action="store_true", help="忽略内容哈希，强制重新入库")
    return parser


async def run_ingest(
    data_dir: Path,
    sources: list[str] | None,
    doc_ids: list[str] | None,
    force: bool,
) -> int:
    """执行指定范围内全部文档的入库，并管理外部连接生命周期。

    参数:
        data_dir: 数据根目录。
        sources: 要处理的数据源列表；None 表示全部。
        doc_ids: 需要筛选的文档 ID 列表；None 表示不过滤。
        force: 是否强制重新入库。

    返回值:
        进程退出码：0 表示没有失败文档，1 表示存在失败。
    """
    task_started = time.perf_counter()
    logger.info(
        "准备入库 data_dir=%s sources=%s doc_ids=%s force=%s",
        data_dir,
        sources,
        doc_ids,
        force,
    )

    # 1. 初始化数据库连接池和 RAG 组件，生命周期与脚本运行一致。
    init_database()
    logger.info("PostgreSQL 连接池初始化完成")

    # 2. 根据配置创建图片注册表和分块器。
    settings = get_settings()
    ingestion = settings.ingestion
    config = ChunkerConfig(
        parent_max_chars=ingestion.parent_max_chars,
        child_chunk_size=ingestion.child_chunk_size,
        child_chunk_overlap=ingestion.child_chunk_overlap,
        min_child_chars=ingestion.min_child_chars,
    )
    registry = ImageRegistry(data_dir / "images")
    chunker = DocumentChunker(registry, config)
    logger.info(
        "分块配置 parent_max_chars=%s child_chunk_size=%s "
        "child_chunk_overlap=%s min_child_chars=%s",
        config.parent_max_chars,
        config.child_chunk_size,
        config.child_chunk_overlap,
        config.min_child_chars,
    )
    wanted_ids = set(doc_ids) if doc_ids else None
    counts = {"indexed": 0, "skipped": 0, "failed": 0}  # 入库结果计数
    local_vector_store = None

    try:
        local_vector_store = create_vector_store()
        storage = create_object_storage()
        ingest_pipeline = IngestPipeline(local_vector_store, storage=storage)
        logger.info(
            "Milvus 向量库和入库 Pipeline 初始化完成 storage_backend=%s",
            settings.storage.backend,
        )

        # 3. 逐个加载文档并调用 Pipeline 写入 Milvus 和 PostgreSQL。
        for path, source_type in iter_source_files(data_dir, sources):
            if wanted_ids is not None and path.stem not in wanted_ids:
                logger.debug("跳过未选中文件 path=%s", path)
                continue

            relative_path = path.relative_to(data_dir).as_posix()
            doc_started = time.perf_counter()
            logger.info("开始处理文档 path=%s source_type=%s", relative_path, source_type)
            try:
                document = load_document(path, source_type, data_dir)
                logger.debug(
                    "文档加载完成 doc_id=%s title=%s content_hash=%s",
                    document.doc_id,
                    document.title,
                    document.content_hash,
                )
                result = await ingest_pipeline.ingest(document, chunker, force=force)
                counts[result.status] = counts.get(result.status, 0) + 1
                elapsed_ms = int((time.perf_counter() - doc_started) * 1000)
                if result.status == "indexed":
                    logger.info(
                        "文档入库完成 doc_id=%s parents=%s children=%s images=%s elapsed_ms=%s",
                        result.doc_id,
                        result.parent_count,
                        result.child_count,
                        result.image_count,
                        elapsed_ms,
                    )
                else:
                    logger.info(
                        "文档未变化，跳过 doc_id=%s elapsed_ms=%s",
                        result.doc_id,
                        elapsed_ms,
                    )
            except Exception:
                # 单篇失败不影响其他文档，最后通过退出码汇总。
                counts["failed"] += 1
                elapsed_ms = int((time.perf_counter() - doc_started) * 1000)
                logger.exception(
                    "文档入库失败 path=%s source_type=%s elapsed_ms=%s",
                    relative_path,
                    source_type,
                    elapsed_ms,
                )

        elapsed_ms = int((time.perf_counter() - task_started) * 1000)
        logger.info(
            "入库任务结束 indexed=%s skipped=%s failed=%s elapsed_ms=%s",
            counts["indexed"],
            counts["skipped"],
            counts["failed"],
            elapsed_ms,
        )
        return 1 if counts["failed"] else 0
    finally:
        # 4. 关闭 Milvus 客户端和数据库连接池。
        logger.info("开始释放 Milvus 和数据库连接")
        if local_vector_store is not None:
            local_vector_store.client.close()
        await close_database()
        logger.info("Milvus 和数据库连接已释放")


def main(argv: list[str] | None = None) -> int:
    """入库脚本入口。

    参数:
        argv: 命令行参数列表；None 表示使用 sys.argv。

    返回值:
        进程退出码：0 表示成功，1 表示存在失败文档。
    """
    # 1. 解析命令行参数并初始化日志。
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log)

    # 2. 解析数据目录，相对路径以项目根为基准。
    raw_data_dir = args.data_dir or settings.ingestion.data_dir
    data_dir = Path(raw_data_dir)
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    data_dir = data_dir.resolve()

    # 3. 运行异步入库流程，顶层异常同样写入日志。
    logger.info(
        "开始入库 data_dir=%s sources=%s doc_ids=%s force=%s",
        data_dir,
        args.sources,
        args.doc_ids,
        args.force,
    )
    try:
        return asyncio.run(run_ingest(data_dir, args.sources, args.doc_ids, args.force))
    except Exception:
        logger.exception("入库流程异常终止")
        return 1


if __name__ == "__main__":
    sys.exit(main())
