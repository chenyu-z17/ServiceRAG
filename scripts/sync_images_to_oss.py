"""把数据库中已有的图片资产同步到 OSS 私有 Bucket。

运行方式：
    uv run python scripts/sync_images_to_oss.py --data-dir data
    uv run python scripts/sync_images_to_oss.py --force

说明：
    1. 需要先在 .env 中把 STORAGE__BACKEND 设为 oss 并填写 OSS 配置。
    2. 脚本可重复执行：对象已存在时跳过，加 --force 可覆盖重新上传。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

# 保证直接运行脚本时能导入项目根目录下的 app 包。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.infra.database import close_database, get_session_factory, init_database  # noqa: E402
from app.infra.storage import (  # noqa: E402
    ObjectStorage,
    StorageError,
    create_object_storage,
)
from app.rag.models import ImageAsset  # noqa: E402

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SyncResult:
    """图片同步结果计数。"""

    total: int = 0
    uploaded: int = 0
    skipped: int = 0
    failed: int = 0


def _build_parser() -> argparse.ArgumentParser:
    """构建图片同步脚本的命令行参数解析器。

    参数:
        无。

    返回值:
        构建完成的 argparse 解析器。
    """
    # 1. 注册数据目录和强制覆盖参数。
    parser = argparse.ArgumentParser(
        prog="servicerag-sync-images-to-oss",
        description="把 image_assets 中已有图片幂等上传到 OSS 私有 Bucket",
    )
    parser.add_argument("--data-dir", help="数据目录，默认读取 INGESTION__DATA_DIR 或 data")
    parser.add_argument("--force", action="store_true", help="对象已存在时也重新上传")
    return parser


def _resolve_local_image(images_dir: Path, storage_key: str) -> Path:
    """把 storage_key 解析为 images 目录内的本地文件路径。

    参数:
        images_dir: 本地图片根目录。
        storage_key: image_assets.storage_key。

    返回值:
        校验后的图片文件路径。
    """
    # 1. 解析路径并确认未越出 images 根目录。
    root = images_dir.resolve()
    file_path = (root / storage_key).resolve()
    file_path.relative_to(root)
    return file_path


async def sync_images(
    assets: Sequence[ImageAsset],
    images_dir: Path,
    storage: ObjectStorage,
    *,
    force: bool = False,
) -> SyncResult:
    """把图片资产同步到对象存储，单张失败不影响其余图片。

    参数:
        assets: 数据库中的图片资产记录。
        images_dir: 本地 images 根目录。
        storage: 目标对象存储。
        force: 是否覆盖已存在的对象。

    返回值:
        上传、跳过和失败数量统计。
    """
    result = SyncResult(total=len(assets))

    # 1. 逐张检查对象是否存在、校验本地文件内容后上传。
    for asset in assets:
        try:
            if not force and await storage.exists(asset.storage_key):
                result.skipped += 1
                continue
            file_path = _resolve_local_image(images_dir, asset.storage_key)
            content = await asyncio.to_thread(file_path.read_bytes)
            if hashlib.sha256(content).hexdigest() != asset.sha256:
                logger.warning(
                    "图片内容哈希不一致 image_id=%s storage_key=%s",
                    asset.image_id,
                    asset.storage_key,
                )
                result.failed += 1
                continue
            await storage.upload_bytes(asset.storage_key, content, asset.mime_type)
            result.uploaded += 1
        except FileNotFoundError:
            logger.warning(
                "本地图片文件不存在 image_id=%s storage_key=%s",
                asset.image_id,
                asset.storage_key,
            )
            result.failed += 1
        except (OSError, ValueError, StorageError) as exc:
            logger.warning(
                "图片同步失败 image_id=%s storage_key=%s error=%s",
                asset.image_id,
                asset.storage_key,
                type(exc).__name__,
            )
            result.failed += 1

    return result


async def run_sync(data_dir: Path, *, force: bool = False) -> int:
    """从数据库读取图片资产并同步到 OSS。

    参数:
        data_dir: 数据根目录。
        force: 是否覆盖已存在的对象。

    返回值:
        进程退出码：0 表示全部成功，1 表示存在失败或配置错误。
    """
    # 1. 校验存储后端必须为 OSS。
    settings = get_settings()
    if settings.storage.backend != "oss":
        logger.error("当前存储后端不是 oss，请先配置 STORAGE__BACKEND=oss")
        return 1

    # 2. 创建对象存储并读取数据库中的全部可用图片资产。
    storage = create_object_storage()
    init_database()
    try:
        async with get_session_factory()() as session:
            stmt = (
                select(ImageAsset)
                .where(ImageAsset.status == "active")
                .order_by(ImageAsset.image_id)
            )
            assets = list((await session.execute(stmt)).scalars().all())

        # 3. 执行幂等同步并输出汇总。
        result = await sync_images(assets, data_dir / "images", storage, force=force)
        logger.info(
            "图片同步完成 total=%s uploaded=%s skipped=%s failed=%s",
            result.total,
            result.uploaded,
            result.skipped,
            result.failed,
        )
        return 1 if result.failed else 0
    finally:
        await close_database()


def main(argv: list[str] | None = None) -> int:
    """同步脚本入口。

    参数:
        argv: 命令行参数列表；None 表示使用 sys.argv。

    返回值:
        进程退出码：0 表示成功，1 表示存在失败。
    """
    # 1. 解析参数、初始化日志与数据目录。
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log)
    raw_data_dir = args.data_dir or settings.ingestion.data_dir
    data_dir = Path(raw_data_dir)
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    data_dir = data_dir.resolve()

    # 2. 运行同步流程，顶层异常写入日志并返回失败码（日志不输出本地绝对路径）。
    logger.info("开始同步图片到 OSS force=%s", args.force)
    try:
        return asyncio.run(run_sync(data_dir, force=args.force))
    except Exception:
        logger.exception("图片同步流程异常终止")
        return 1


if __name__ == "__main__":
    sys.exit(main())
