from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.infra.storage import StorageError, StorageNotFoundError
from app.modules.auth.avatar import (
    MAX_AVATAR_BYTES,
    AvatarService,
    detect_avatar_type,
    load_avatar_content,
)
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.exceptions import (
    AvatarNotFoundError,
    AvatarStorageUnavailableError,
    FileTooLargeError,
    UnauthorizedError,
    UnsupportedFileTypeError,
)
from app.modules.auth.models import Tenant, User
from app.modules.auth.router import router as auth_router
from app.modules.auth.service import CurrentUser

TEST_USER_ID = 7
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"png-data"
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"jpeg-data"
WEBP_BYTES = b"RIFF" + (4).to_bytes(4, "little") + b"WEBP" + b"webp-data"


class _FakeTransaction:
    """头像服务测试使用的最小异步事务上下文。"""

    async def __aenter__(self) -> _FakeTransaction:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: Any,
    ) -> bool:
        return False


class _FakeResult:
    """模拟 SQLAlchemy Result 的 first() 方法。"""

    def __init__(self, record: tuple[User, Tenant] | None) -> None:
        self._record = record

    def first(self) -> tuple[User, Tenant] | None:
        """返回预设用户和租户记录。"""
        return self._record


class _FakeSession:
    """提供 AvatarService 所需最小能力的会话替身。"""

    def __init__(self, record: tuple[User, Tenant] | None = None) -> None:
        self.record = record
        self.flush_count = 0

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。"""
        return _FakeTransaction()

    async def flush(self) -> None:
        """模拟数据库 flush。"""
        self.flush_count += 1

    async def execute(self, statement: Any) -> _FakeResult:
        """忽略 SQL 语句并返回预设用户和租户记录。"""
        return _FakeResult(self.record)


class _FakeRepository:
    """内存版认证仓储，供头像服务单元测试使用。"""

    def __init__(self, record: tuple[User, Tenant] | None) -> None:
        self.record = record
        self.calls = 0

    async def get_user_with_tenant(self, user_id: int) -> tuple[User, Tenant] | None:
        """按用户主键返回预设记录。"""
        self.calls += 1
        if self.record is None or self.record[0].id != user_id:
            return None
        return self.record


class _FakeStorage:
    """记录头像对象读写删操作的对象存储替身。"""

    def __init__(
        self,
        objects: dict[str, bytes] | None = None,
        *,
        upload_error: Exception | None = None,
        download_error: Exception | None = None,
        delete_error: Exception | None = None,
    ) -> None:
        self.objects = dict(objects or {})
        self.upload_error = upload_error
        self.download_error = download_error
        self.delete_error = delete_error
        self.uploaded: list[tuple[str, bytes, str]] = []
        self.downloaded: list[str] = []
        self.deleted: list[str] = []

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """记录上传操作或模拟存储异常。"""
        if self.upload_error is not None:
            raise self.upload_error
        self.uploaded.append((key, content, content_type))
        self.objects[key] = content

    async def download_bytes(self, key: str) -> bytes:
        """记录读取操作或模拟对象缺失/存储异常。"""
        self.downloaded.append(key)
        if self.download_error is not None:
            raise self.download_error
        if key not in self.objects:
            raise StorageNotFoundError()
        return self.objects[key]

    async def exists(self, key: str) -> bool:
        """判断预设对象是否存在。"""
        return key in self.objects

    async def delete(self, key: str) -> None:
        """记录删除操作或模拟存储异常。"""
        self.deleted.append(key)
        if self.delete_error is not None:
            raise self.delete_error
        self.objects.pop(key, None)


def _make_tenant(status: str = "active") -> Tenant:
    """构造头像测试用租户对象。"""
    return Tenant(
        tenant_id="tenant-a",
        display_name="Tenant A",
        editions=["cloud"],
        status=status,
    )


def _make_user(avatar_key: str | None = None, status: str = "active") -> User:
    """构造头像测试用用户对象。"""
    return User(
        id=TEST_USER_ID,
        tenant_id="tenant-a",
        username="agent-tenant-a",
        email="agent-tenant-a@example.com",
        display_name="Agent A",
        avatar_key=avatar_key,
        role="agent",
        status=status,
    )


def _make_current_user(avatar_key: str | None = None) -> CurrentUser:
    """构造服务端认证上下文中的当前用户。"""
    return CurrentUser(
        user_id=TEST_USER_ID,
        username="agent-tenant-a",
        email="agent-tenant-a@example.com",
        display_name="Agent A",
        avatar_key=avatar_key,
        tenant_id="tenant-a",
        role="agent",
        editions=("cloud",),
    )


def _build_avatar_client(
    *,
    user: User | None = None,
    tenant: Tenant | None = None,
    current_user: CurrentUser | None = None,
    storage: Any = None,
    override_auth: bool = True,
    set_storage: bool = True,
) -> TestClient:
    """构造仅挂载认证路由的头像接口测试客户端。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(auth_router)
    if set_storage:
        test_app.state.storage = storage or _FakeStorage()

    test_user = user or _make_user()
    test_tenant = tenant or _make_tenant()
    session = _FakeSession((test_user, test_tenant))

    async def fake_current_user() -> CurrentUser:
        """返回预设当前用户。"""
        return current_user or _make_current_user(test_user.avatar_key)

    async def fake_session() -> AsyncIterator[Any]:
        """产出预设数据库会话替身。"""
        yield session

    test_app.dependency_overrides[get_session] = fake_session
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


def test_detect_avatar_type_supports_png_jpeg_webp_and_rejects_unknown() -> None:
    """验证头像魔数识别只接受 PNG、JPEG 和 WebP。"""
    assert detect_avatar_type(PNG_BYTES) == ("image/png", ".png")
    assert detect_avatar_type(JPEG_BYTES) == ("image/jpeg", ".jpg")
    assert detect_avatar_type(WEBP_BYTES) == ("image/webp", ".webp")
    assert detect_avatar_type(b"") is None
    assert detect_avatar_type(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>") is None
    assert detect_avatar_type(b"RIFF" + b"0000" + b"WAVE") is None


async def test_upload_avatar_validates_size_and_magic_without_storage_write() -> None:
    """验证超限和非图片内容会在写对象存储前被拒绝。"""
    user = _make_user()
    tenant = _make_tenant()
    storage = _FakeStorage()
    service = AvatarService(
        _FakeSession((user, tenant)),  # type: ignore[arg-type]
        storage,  # type: ignore[arg-type]
        repository=_FakeRepository((user, tenant)),  # type: ignore[arg-type]
    )

    with pytest.raises(FileTooLargeError) as too_large:
        await service.upload_avatar(TEST_USER_ID, PNG_BYTES + b"x" * MAX_AVATAR_BYTES)
    assert too_large.value.status_code == 413
    assert too_large.value.code == "FILE_TOO_LARGE"

    with pytest.raises(UnsupportedFileTypeError) as unsupported:
        await service.upload_avatar(TEST_USER_ID, b"<svg></svg>")
    assert unsupported.value.status_code == 415
    assert unsupported.value.code == "UNSUPPORTED_FILE_TYPE"

    assert storage.uploaded == []
    assert user.avatar_key is None


async def test_upload_avatar_replaces_old_avatar_and_returns_user_info() -> None:
    """验证上传新头像会更新 avatar_key 并删除旧对象。"""
    user = _make_user(avatar_key="old.png")
    tenant = _make_tenant()
    storage = _FakeStorage({"avatars/old.png": JPEG_BYTES})
    repository = _FakeRepository((user, tenant))
    service = AvatarService(
        _FakeSession((user, tenant)),  # type: ignore[arg-type]
        storage,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    info = await service.upload_avatar(TEST_USER_ID, PNG_BYTES)

    assert user.avatar_key is not None
    assert user.avatar_key != "old.png"
    assert user.avatar_key.endswith(".png")
    assert storage.uploaded == [(f"avatars/{user.avatar_key}", PNG_BYTES, "image/png")]
    assert storage.deleted == ["avatars/old.png"]
    assert info.avatar_url == f"/api/v1/auth/me/avatar?v={user.avatar_key}"
    assert "avatars/" not in info.avatar_url
    assert info.model_dump() == {
        "id": TEST_USER_ID,
        "username": "agent-tenant-a",
        "email": "agent-tenant-a@example.com",
        "display_name": "Agent A",
        "avatar_url": f"/api/v1/auth/me/avatar?v={user.avatar_key}",
        "tenant_id": "tenant-a",
        "role": "agent",
        "editions": ["cloud"],
    }


async def test_upload_avatar_cleans_new_object_when_user_unavailable() -> None:
    """验证数据库校验失败时清理刚上传的新对象并返回 401。"""
    user = _make_user(avatar_key="old.png")
    tenant = _make_tenant()
    storage = _FakeStorage({"avatars/old.png": JPEG_BYTES})
    service = AvatarService(
        _FakeSession((user, tenant)),  # type: ignore[arg-type]
        storage,  # type: ignore[arg-type]
        repository=_FakeRepository(None),  # type: ignore[arg-type]
    )

    with pytest.raises(UnauthorizedError):
        await service.upload_avatar(TEST_USER_ID, PNG_BYTES)

    assert len(storage.uploaded) == 1
    uploaded_key = storage.uploaded[0][0]
    assert storage.deleted == [uploaded_key]
    assert user.avatar_key == "old.png"


async def test_upload_avatar_storage_error_returns_503_without_leaking_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证对象存储写入异常映射为 503 且日志不泄漏内部路径。"""
    secret = "C:\\secret\\avatar.png secret-key"
    user = _make_user()
    tenant = _make_tenant()
    repository = _FakeRepository((user, tenant))
    storage = _FakeStorage(upload_error=StorageError(secret))
    service = AvatarService(
        _FakeSession((user, tenant)),  # type: ignore[arg-type]
        storage,  # type: ignore[arg-type]
        repository=repository,  # type: ignore[arg-type]
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(AvatarStorageUnavailableError) as exc_info:
            await service.upload_avatar(TEST_USER_ID, PNG_BYTES)

    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "SERVICE_UNAVAILABLE"
    assert secret not in exc_info.value.message
    assert secret not in caplog.text
    assert user.avatar_key is None
    assert repository.calls == 0


async def test_delete_avatar_deletes_object_and_is_idempotent(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证删除头像清理对象、返回空 avatar_url，未设置时幂等成功。"""
    user = _make_user(avatar_key="old.png")
    tenant = _make_tenant()
    storage = _FakeStorage({"avatars/old.png": JPEG_BYTES})
    session = _FakeSession((user, tenant))
    service = AvatarService(
        session,  # type: ignore[arg-type]
        storage,  # type: ignore[arg-type]
        repository=_FakeRepository((user, tenant)),  # type: ignore[arg-type]
    )

    info = await service.delete_avatar(TEST_USER_ID)
    assert user.avatar_key is None
    assert info.avatar_url is None
    assert storage.deleted == ["avatars/old.png"]
    assert session.flush_count == 1

    # 未设置头像时再次删除返回成功且不触碰对象存储。
    idle_storage = _FakeStorage()
    idle_service = AvatarService(
        _FakeSession((user, tenant)),  # type: ignore[arg-type]
        idle_storage,  # type: ignore[arg-type]
        repository=_FakeRepository((user, tenant)),  # type: ignore[arg-type]
    )
    second = await idle_service.delete_avatar(TEST_USER_ID)
    assert second.avatar_url is None
    assert idle_storage.deleted == []

    # 旧对象删除失败不阻断接口成功，日志不记录对象 key。
    broken_user = _make_user(avatar_key="broken.png")
    broken_storage = _FakeStorage(delete_error=StorageError("secret-key C:\\secret\\a.png"))
    broken_service = AvatarService(
        _FakeSession((broken_user, tenant)),  # type: ignore[arg-type]
        broken_storage,  # type: ignore[arg-type]
        repository=_FakeRepository((broken_user, tenant)),  # type: ignore[arg-type]
    )
    with caplog.at_level(logging.WARNING):
        broken = await broken_service.delete_avatar(TEST_USER_ID)
    assert broken.avatar_url is None
    assert broken_user.avatar_key is None
    assert "broken.png" not in caplog.text
    assert "secret" not in caplog.text


async def test_load_avatar_content_handles_success_missing_and_storage_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证头像读取返回正确 MIME、未设置/缺失 404 和存储异常 503。"""
    with pytest.raises(AvatarNotFoundError) as unset:
        await load_avatar_content(
            _FakeStorage(),  # type: ignore[arg-type]
            None,
            user_id=TEST_USER_ID,
            tenant_id="tenant-a",
        )
    assert unset.value.code == "AVATAR_NOT_FOUND"
    assert unset.value.message == "当前账号尚未设置头像"

    storage = _FakeStorage({"avatars/demo.jpg": JPEG_BYTES})
    content = await load_avatar_content(
        storage,  # type: ignore[arg-type]
        "demo.jpg",
        user_id=TEST_USER_ID,
        tenant_id="tenant-a",
    )
    assert content.content == JPEG_BYTES
    assert content.mime_type == "image/jpeg"
    assert storage.downloaded == ["avatars/demo.jpg"]

    with pytest.raises(AvatarNotFoundError):
        await load_avatar_content(
            storage,  # type: ignore[arg-type]
            "missing.png",
            user_id=TEST_USER_ID,
            tenant_id="tenant-a",
        )

    secret = "secret-key C:\\secret\\avatar.png"
    with caplog.at_level(logging.WARNING):
        with pytest.raises(AvatarStorageUnavailableError) as error:
            await load_avatar_content(
                _FakeStorage(download_error=StorageError(secret)),  # type: ignore[arg-type]
                "demo.png",
                user_id=TEST_USER_ID,
                tenant_id="tenant-a",
            )
    assert error.value.status_code == 503
    assert error.value.code == "SERVICE_UNAVAILABLE"
    assert secret not in error.value.message
    assert secret not in caplog.text
    assert "demo.png" not in caplog.text


def test_avatar_upload_endpoint_returns_updated_user_info() -> None:
    """验证 POST /api/v1/auth/me/avatar 上传成功并返回新的 avatar_url。"""
    user = _make_user()
    storage = _FakeStorage()
    client = _build_avatar_client(user=user, storage=storage)

    response = client.post(
        "/api/v1/auth/me/avatar",
        files={"file": ("avatar.png", PNG_BYTES, "image/png")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["data"]["id"] == TEST_USER_ID
    assert body["data"]["avatar_url"].startswith("/api/v1/auth/me/avatar?v=")
    assert body["data"]["avatar_url"].endswith(".png")
    assert user.avatar_key is not None
    assert storage.uploaded == [(f"avatars/{user.avatar_key}", PNG_BYTES, "image/png")]


def test_avatar_upload_endpoint_validates_missing_file_size_and_type() -> None:
    """验证上传接口缺少文件、超大文件和不支持类型分别返回 422/413/415。"""
    client = _build_avatar_client()

    missing = client.post("/api/v1/auth/me/avatar")
    assert missing.status_code == 422
    assert missing.json()["code"] == "VALIDATION_ERROR"
    assert missing.json()["data"]["errors"][0]["field"] == "file"

    too_large = client.post(
        "/api/v1/auth/me/avatar",
        files={"file": ("big.png", PNG_BYTES + b"x" * MAX_AVATAR_BYTES, "image/png")},
    )
    assert too_large.status_code == 413
    assert too_large.json() == {
        "code": "FILE_TOO_LARGE",
        "message": "头像图片不能超过 2 MB",
        "data": None,
    }

    unsupported = client.post(
        "/api/v1/auth/me/avatar",
        files={"file": ("avatar.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert unsupported.status_code == 415
    assert unsupported.json() == {
        "code": "UNSUPPORTED_FILE_TYPE",
        "message": "头像仅支持 PNG、JPEG 或 WebP 图片",
        "data": None,
    }


def test_avatar_delete_and_get_endpoints() -> None:
    """验证删除头像返回空 avatar_url，读取头像返回二进制和私有缓存头。"""
    user = _make_user(avatar_key="a.png")
    storage = _FakeStorage({"avatars/a.png": PNG_BYTES})
    client = _build_avatar_client(user=user, storage=storage)

    fetched = client.get("/api/v1/auth/me/avatar?v=a.png")
    assert fetched.status_code == 200
    assert fetched.content == PNG_BYTES
    assert fetched.headers["content-type"] == "image/png"
    assert fetched.headers["content-length"] == str(len(PNG_BYTES))
    assert fetched.headers["cache-control"] == "private, no-store"
    assert "avatars/" not in fetched.text

    deleted = client.delete("/api/v1/auth/me/avatar")
    assert deleted.status_code == 200
    assert deleted.json()["data"]["avatar_url"] is None
    assert user.avatar_key is None
    assert storage.deleted == ["avatars/a.png"]


def test_avatar_get_endpoint_returns_404_when_not_set_or_object_missing() -> None:
    """验证未设置头像和对象缺失都返回 404 AVATAR_NOT_FOUND。"""
    unset_client = _build_avatar_client(user=_make_user())
    unset = unset_client.get("/api/v1/auth/me/avatar")
    assert unset.status_code == 404
    assert unset.json() == {
        "code": "AVATAR_NOT_FOUND",
        "message": "当前账号尚未设置头像",
        "data": None,
    }

    missing_client = _build_avatar_client(
        user=_make_user(avatar_key="missing.png"),
        storage=_FakeStorage(),
    )
    missing = missing_client.get("/api/v1/auth/me/avatar")
    assert missing.status_code == 404
    assert missing.json()["code"] == "AVATAR_NOT_FOUND"


def test_avatar_endpoints_require_authentication_and_storage() -> None:
    """验证头像接口未登录返回 401，对象存储未初始化返回 503。"""
    unauthenticated = _build_avatar_client(override_auth=False)
    assert unauthenticated.get("/api/v1/auth/me/avatar").status_code == 401
    assert unauthenticated.delete("/api/v1/auth/me/avatar").status_code == 401

    no_storage = _build_avatar_client(set_storage=False)
    response = no_storage.get("/api/v1/auth/me/avatar")
    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"
