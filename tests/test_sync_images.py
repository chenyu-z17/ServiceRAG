from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

import scripts.sync_images_to_oss as sync_module
from app.infra.storage import ObjectStorage, StorageError
from app.rag.models import ImageAsset
from scripts.pipeline import IngestPipeline
from scripts.schemas import ChunkedDocument
from scripts.sync_images_to_oss import run_sync, sync_images


class _FakeStorage:
    """记录图片上传调用的对象存储替身。"""

    def __init__(
        self,
        existing: set[str] | None = None,
        *,
        exists_error: bool = False,
        upload_error: bool = False,
    ) -> None:
        self.existing = set(existing or set())
        self.exists_error = exists_error
        self.upload_error = upload_error
        self.uploaded: list[tuple[str, bytes, str]] = []
        self.exists_calls: list[str] = []

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """记录上传内容或模拟存储异常。"""
        if self.upload_error:
            raise StorageError("对象存储操作失败")
        self.uploaded.append((key, content, content_type))
        self.existing.add(key)

    async def download_bytes(self, key: str) -> bytes:
        """测试不使用下载方法。"""
        raise NotImplementedError

    async def exists(self, key: str) -> bool:
        """判断预设对象是否存在或模拟存储异常。"""
        self.exists_calls.append(key)
        if self.exists_error:
            raise StorageError("对象存储操作失败")
        return key in self.existing

    async def delete(self, key: str) -> None:
        """测试不使用删除方法。"""
        raise NotImplementedError


def _make_asset(
    image_id: str,
    storage_key: str,
    content: bytes | None = None,
) -> ImageAsset:
    """构造图片资产 ORM 对象，sha256 默认按内容生成。"""
    digest = (
        hashlib.sha256(content).hexdigest()
        if content is not None
        else hashlib.sha256(b"x").hexdigest()
    )
    return ImageAsset(
        image_id=image_id,
        storage_key=storage_key,
        mime_type="image/png",
        file_size=len(content or b""),
        sha256=digest,
        status="active",
        asset_metadata={},
    )


async def test_sync_images_uploads_skips_and_reports_failures(tmp_path: Path) -> None:
    """验证同步脚本幂等跳过、强制上传和失败计数。"""
    images_dir = tmp_path / "images"
    (images_dir / "sub").mkdir(parents=True)
    good_content = b"good-png"
    (images_dir / "sub" / "good.png").write_bytes(good_content)
    (images_dir / "sub" / "skip.png").write_bytes(b"skip-png")
    (images_dir / "sub" / "bad-hash.png").write_bytes(b"changed")
    assets = [
        _make_asset("img_upload", "sub/good.png", good_content),
        _make_asset("img_skip", "sub/skip.png", b"skip-png"),
        _make_asset("img_missing", "sub/missing.png", b"missing"),
        _make_asset("img_bad_hash", "sub/bad-hash.png", b"original"),
        _make_asset("img_escape", "../secret.png", b"secret"),
    ]
    storage = _FakeStorage(existing={"sub/skip.png"})

    result = await sync_images(assets, images_dir, storage)

    assert result.total == 5
    assert result.uploaded == 1
    assert result.skipped == 1
    assert result.failed == 3
    assert storage.uploaded == [("sub/good.png", good_content, "image/png")]

    forced_storage = _FakeStorage(existing={"sub/skip.png"})
    forced = await sync_images(
        [_make_asset("img_skip", "sub/skip.png", b"skip-png")],
        images_dir,
        forced_storage,
        force=True,
    )
    assert forced.uploaded == 1
    assert forced_storage.uploaded == [("sub/skip.png", b"skip-png", "image/png")]

    error_storage = _FakeStorage(upload_error=True)
    failed = await sync_images(
        [_make_asset("img_upload", "sub/good.png", good_content)],
        images_dir,
        error_storage,
    )
    assert failed.failed == 1


async def test_run_sync_requires_oss_backend(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """验证本地存储后端下同步脚本拒绝执行。"""
    monkeypatch.setattr(
        sync_module,
        "get_settings",
        lambda: SimpleNamespace(storage=SimpleNamespace(backend="local")),
    )
    assert await run_sync(tmp_path) == 1


async def test_pipeline_uploads_chunked_images_to_storage(tmp_path: Path) -> None:
    """验证入库流水线把分块引用的图片上传到对象存储。"""
    images_dir = tmp_path / "images"
    (images_dir / "sub").mkdir(parents=True)
    content = b"pipeline-image"
    (images_dir / "sub" / "demo.png").write_bytes(content)
    asset = _make_asset("img_demo", "sub/demo.png", content)
    chunked = SimpleNamespace(image_assets={asset.image_id: asset})
    storage = _FakeStorage()
    pipeline = IngestPipeline(
        vector_store=cast(object, object),  # type: ignore[arg-type]
        session_factory=object(),  # type: ignore[arg-type]
        storage=cast(ObjectStorage, storage),
    )

    await pipeline._upload_images(cast(ChunkedDocument, chunked), images_dir)

    assert storage.uploaded == [("sub/demo.png", content, "image/png")]
