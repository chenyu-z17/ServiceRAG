"""对象存储抽象：本地文件与阿里云 OSS 私有 Bucket 实现。

业务只通过 ObjectStorage 读写对象，不关心底层是本地磁盘还是 OSS。
"""

from __future__ import annotations

import asyncio
from pathlib import Path, PurePosixPath
from typing import Any, NoReturn, Protocol

import oss2

from app.core.config import PROJECT_ROOT, OssSettings, get_settings


class StorageError(Exception):
    """对象存储操作失败，消息不包含凭据或本地路径。"""


class StorageNotFoundError(StorageError):
    """请求的对象不存在。"""


class ObjectStorage(Protocol):
    """对象存储接口，key 为相对根目录或前缀的 POSIX 路径。"""

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """上传对象字节，已存在时覆盖。"""
        ...

    async def download_bytes(self, key: str) -> bytes:
        """读取对象字节，对象不存在时抛出 StorageNotFoundError。"""
        ...

    async def exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        ...

    async def delete(self, key: str) -> None:
        """删除对象，不存在时视为成功。"""
        ...


def _normalize_key(key: str) -> str:
    """校验对象 key，拒绝绝对路径和向上越界路径。

    参数:
        key: 相对对象路径。

    返回值:
        规范化后的 POSIX 路径。
    """
    # 1. 统一分隔符并检查是否为空、绝对路径或包含 ..
    path_text = key.strip().replace("\\", "/")
    posix_path = PurePosixPath(path_text)
    if not path_text or posix_path.is_absolute() or ".." in posix_path.parts:
        raise StorageError("非法对象存储 key")
    return posix_path.as_posix()


class LocalObjectStorage:
    """本地文件系统对象存储，用于本地开发与测试。"""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root).expanduser().resolve()

    def _resolve(self, key: str) -> Path:
        # 1. 拼接根目录并再次确认解析后的路径没有越出根目录。
        path = (self._root / _normalize_key(key)).resolve()
        try:
            path.relative_to(self._root)
        except ValueError as exc:
            raise StorageError("非法对象存储 key") from exc
        return path

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """把字节写入本地文件，自动创建父目录。"""
        path = self._resolve(key)

        def _write() -> None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            except OSError as exc:
                raise StorageError("对象存储操作失败") from exc

        await asyncio.to_thread(_write)

    async def download_bytes(self, key: str) -> bytes:
        """读取本地文件字节。"""
        path = self._resolve(key)

        def _read() -> bytes:
            try:
                return path.read_bytes()
            except FileNotFoundError as exc:
                raise StorageNotFoundError("对象不存在") from exc
            except OSError as exc:
                raise StorageError("对象存储操作失败") from exc

        return await asyncio.to_thread(_read)

    async def exists(self, key: str) -> bool:
        """判断本地文件是否存在。"""
        return await asyncio.to_thread(self._resolve(key).is_file)

    async def delete(self, key: str) -> None:
        """删除本地文件，文件不存在时忽略。"""
        path = self._resolve(key)

        def _unlink() -> None:
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                raise StorageError("对象存储操作失败") from exc

        await asyncio.to_thread(_unlink)


class OSSObjectStorage:
    """阿里云 OSS 私有 Bucket 对象存储。"""

    def __init__(self, settings: OssSettings, bucket: Any | None = None) -> None:
        # 1. 未注入 bucket 时按配置创建 oss2 Bucket 客户端（测试可传入替身）。
        if bucket is None:
            auth = oss2.Auth(
                settings.access_key_id,
                settings.access_key_secret.get_secret_value(),
            )
            bucket = oss2.Bucket(auth, settings.endpoint, settings.bucket)
        self._bucket = bucket
        prefix = settings.prefix.strip("/")
        self._prefix = prefix

    def _object_key(self, key: str) -> str:
        """按统一前缀拼接 OSS 对象 key。"""
        normalized = _normalize_key(key)
        return f"{self._prefix}/{normalized}" if self._prefix else normalized

    @staticmethod
    def _raise_storage_error(exc: Exception) -> NoReturn:
        """把 oss2/网络异常转换为不泄露细节的存储异常。"""
        if getattr(exc, "status", None) == 404:
            raise StorageNotFoundError("对象不存在") from exc
        raise StorageError("对象存储操作失败") from exc

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """上传字节到 OSS，并写入正确的 Content-Type。"""
        object_key = self._object_key(key)

        def _put() -> None:
            try:
                self._bucket.put_object(
                    object_key,
                    content,
                    headers={"Content-Type": content_type},
                )
            except Exception as exc:
                self._raise_storage_error(exc)

        await asyncio.to_thread(_put)

    async def download_bytes(self, key: str) -> bytes:
        """从 OSS 读取对象字节。"""
        object_key = self._object_key(key)

        def _get() -> bytes:
            try:
                return self._bucket.get_object(object_key).read()
            except Exception as exc:
                self._raise_storage_error(exc)

        return await asyncio.to_thread(_get)

    async def exists(self, key: str) -> bool:
        """判断 OSS 对象是否存在。"""
        object_key = self._object_key(key)

        def _exists() -> bool:
            try:
                return bool(self._bucket.object_exists(object_key))
            except Exception as exc:
                self._raise_storage_error(exc)

        return await asyncio.to_thread(_exists)

    async def delete(self, key: str) -> None:
        """删除 OSS 对象，对象不存在时视为成功。"""
        object_key = self._object_key(key)

        def _delete() -> None:
            try:
                self._bucket.delete_object(object_key)
            except Exception as exc:
                if getattr(exc, "status", None) == 404:
                    return
                self._raise_storage_error(exc)

        await asyncio.to_thread(_delete)


def create_object_storage() -> ObjectStorage:
    """按 STORAGE__BACKEND 创建对象存储实例。

    参数:
        无。

    返回值:
        本地存储或 OSS 存储实例。
    """
    # 1. 读取存储配置，OSS 后端使用私有 Bucket 客户端，否则使用本地目录。
    settings = get_settings()
    if settings.storage.backend == "oss":
        return OSSObjectStorage(settings.oss)
    root = Path(settings.storage.local_root)
    if not root.is_absolute():
        root = PROJECT_ROOT / root
    return LocalObjectStorage(root)
