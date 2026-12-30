from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import app.infra.storage as storage_module
from app.core.config import OssSettings, StorageSettings
from app.infra.storage import (
    LocalObjectStorage,
    OSSObjectStorage,
    StorageError,
    StorageNotFoundError,
    create_object_storage,
)


class _FakeOssError(Exception):
    """模拟 oss2 异常，只携带 HTTP 状态码。"""

    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"oss status {status}")


class _FakeBody:
    """模拟 oss2 返回的可读对象。"""

    def __init__(self, content: bytes) -> None:
        self._content = content

    def read(self) -> bytes:
        """返回对象字节。"""
        return self._content


class _FakeBucket:
    """记录 OSS 客户端调用的 Bucket 替身。"""

    def __init__(self, error_status: int | None = None) -> None:
        self.objects: dict[str, bytes] = {}
        self.put_calls: list[tuple[str, bytes, dict[str, str] | None]] = []
        self.get_calls: list[str] = []
        self.delete_calls: list[str] = []
        self.error_status = error_status

    def _fail_if_needed(self) -> None:
        if self.error_status is not None:
            raise _FakeOssError(self.error_status)

    def put_object(
        self,
        key: str,
        content: bytes,
        headers: dict[str, str] | None = None,
    ) -> None:
        """保存对象并记录 Content-Type。"""
        self._fail_if_needed()
        self.put_calls.append((key, content, headers))
        self.objects[key] = content

    def get_object(self, key: str) -> _FakeBody:
        """读取对象，缺失时模拟 404。"""
        self._fail_if_needed()
        self.get_calls.append(key)
        if key not in self.objects:
            raise _FakeOssError(404)
        return _FakeBody(self.objects[key])

    def object_exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        self._fail_if_needed()
        return key in self.objects

    def delete_object(self, key: str) -> None:
        """删除对象，缺失时模拟 404。"""
        self._fail_if_needed()
        self.delete_calls.append(key)
        if key not in self.objects:
            raise _FakeOssError(404)
        del self.objects[key]


def _oss_settings() -> OssSettings:
    """构造测试用 OSS 配置。"""
    return OssSettings(
        endpoint="https://oss-cn-hangzhou.aliyuncs.com",
        bucket="servicerag-private",
        access_key_id="test-access-key-id",
        access_key_secret="test-access-key-secret",
        prefix="servicerag/images",
    )


async def test_local_storage_upload_download_exists_and_delete(tmp_path: Path) -> None:
    """验证本地存储的上传、读取、存在判断和删除。"""
    storage = LocalObjectStorage(tmp_path)
    await storage.upload_bytes("docs/demo.png", b"png-bytes", "image/png")

    assert (tmp_path / "docs" / "demo.png").read_bytes() == b"png-bytes"
    assert await storage.exists("docs/demo.png")
    assert await storage.download_bytes("docs/demo.png") == b"png-bytes"

    await storage.delete("docs/demo.png")
    assert not await storage.exists("docs/demo.png")
    await storage.delete("docs/demo.png")


async def test_local_storage_raises_not_found_and_rejects_traversal(tmp_path: Path) -> None:
    """验证本地存储缺失对象和越界 key 的处理。"""
    storage = LocalObjectStorage(tmp_path)

    with pytest.raises(StorageNotFoundError):
        await storage.download_bytes("missing.png")
    with pytest.raises(StorageError):
        await storage.upload_bytes("../escape.png", b"x", "image/png")
    with pytest.raises(StorageError):
        await storage.download_bytes("/absolute.png")


async def test_oss_storage_uses_prefix_content_type_and_idempotent_delete() -> None:
    """验证 OSS 对象 key 前缀、Content-Type 和幂等删除。"""
    bucket = _FakeBucket()
    storage = OSSObjectStorage(_oss_settings(), bucket=bucket)

    await storage.upload_bytes("docs/demo.png", b"png-bytes", "image/png")
    assert bucket.put_calls == [
        (
            "servicerag/images/docs/demo.png",
            b"png-bytes",
            {"Content-Type": "image/png"},
        )
    ]
    assert await storage.exists("docs/demo.png")
    assert await storage.download_bytes("docs/demo.png") == b"png-bytes"

    await storage.delete("docs/demo.png")
    await storage.delete("docs/demo.png")
    assert not await storage.exists("docs/demo.png")


async def test_oss_storage_maps_missing_and_service_errors_without_secrets() -> None:
    """验证 OSS 404 映射为缺失异常，其他错误不泄漏内部细节。"""
    missing_storage = OSSObjectStorage(_oss_settings(), bucket=_FakeBucket())
    with pytest.raises(StorageNotFoundError):
        await missing_storage.download_bytes("docs/missing.png")

    failing_storage = OSSObjectStorage(
        _oss_settings(),
        bucket=_FakeBucket(error_status=403),
    )
    with pytest.raises(StorageError) as exc_info:
        await failing_storage.upload_bytes("docs/demo.png", b"x", "image/png")
    assert "test-access-key-secret" not in str(exc_info.value)
    assert "oss-cn-hangzhou" not in str(exc_info.value)


def test_create_object_storage_switches_backend(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """验证工厂按 STORAGE__BACKEND 创建本地或 OSS 存储。"""
    local_settings = SimpleNamespace(
        storage=StorageSettings(backend="local", local_root=str(tmp_path)),
        oss=_oss_settings(),
    )
    monkeypatch.setattr(storage_module, "get_settings", lambda: local_settings)
    local_storage = create_object_storage()
    assert isinstance(local_storage, LocalObjectStorage)

    oss_settings = SimpleNamespace(
        storage=StorageSettings(backend="oss"),
        oss=_oss_settings(),
    )
    monkeypatch.setattr(storage_module, "get_settings", lambda: oss_settings)
    oss_storage: Any = create_object_storage()
    assert isinstance(oss_storage, OSSObjectStorage)
