from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.infra.storage import StorageError, StorageNotFoundError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.images.exceptions import ImageNotFoundError
from app.modules.images.router import router as images_router
from app.modules.images.service import ImageService
from app.rag.models import Document, ImageAsset, ParentChunk

TEST_SCOPE = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))


class _FakeResult:
    """模拟 SQLAlchemy Result 的最小方法集。"""

    def __init__(self, rows: list[tuple[ImageAsset, ParentChunk, Document]]) -> None:
        self._rows = rows

    def all(self) -> list[tuple[ImageAsset, ParentChunk, Document]]:
        """返回预设查询结果行。"""
        return list(self._rows)


class _FakeSession:
    """提供图片 ACL 查询所需最小能力的会话替身。"""

    def __init__(self, rows: list[tuple[ImageAsset, ParentChunk, Document]]) -> None:
        self.rows = rows

    async def execute(self, statement: Any) -> _FakeResult:
        """忽略 SQL 语句并返回预设结果行。"""
        return _FakeResult(self.rows)


class _FakeStorage:
    """返回预设图片内容或异常的对象存储替身。"""

    def __init__(
        self,
        content: bytes = b"png-bytes",
        *,
        error: Exception | None = None,
    ) -> None:
        self.content = content
        self.error = error
        self.downloaded: list[str] = []

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """测试不使用上传方法。"""
        raise NotImplementedError

    async def download_bytes(self, key: str) -> bytes:
        """记录读取 key 并返回内容或抛出异常。"""
        self.downloaded.append(key)
        if self.error is not None:
            raise self.error
        return self.content

    async def exists(self, key: str) -> bool:
        """测试不使用存在判断。"""
        raise NotImplementedError

    async def delete(self, key: str) -> None:
        """测试不使用删除方法。"""
        raise NotImplementedError


def _make_asset(storage_key: str = "internal-folder/demo.png") -> ImageAsset:
    """构造图片资产测试对象。"""
    return ImageAsset(
        image_id="img_abc",
        storage_key=storage_key,
        tenant_scope="*",
        mime_type="image/png",
        file_size=9,
        sha256="a" * 64,
        status="active",
        asset_metadata={},
    )


def _make_parent(
    *,
    tenant_scope: str = "tenant-a",
    acl_groups: list[str] | None = None,
    edition: str = "cloud",
) -> ParentChunk:
    """构造用于 ACL 校验的父块对象。"""
    return ParentChunk(
        parent_id="sop-a#p000",
        doc_id="sop-a",
        tenant_scope=tenant_scope,
        acl_groups=list(acl_groups or ["agent", "admin"]),
        edition=edition,
    )


def _make_document(status: str = "active") -> Document:
    """构造用于查询结果行的文档对象。"""
    return Document(doc_id="sop-a", source_type="sop", status=status)


def _make_rows(
    *,
    tenant_scope: str = "tenant-a",
    acl_groups: list[str] | None = None,
    edition: str = "cloud",
    status: str = "active",
) -> list[tuple[ImageAsset, ParentChunk, Document]]:
    """构造仓储返回的图片、父块、文档结果行。"""
    return [
        (
            _make_asset(),
            _make_parent(tenant_scope=tenant_scope, acl_groups=acl_groups, edition=edition),
            _make_document(status),
        )
    ]


def _make_current_user(
    *,
    tenant_id: str = "tenant-a",
    role: str = "agent",
    editions: tuple[str, ...] = ("cloud",),
) -> CurrentUser:
    """构造服务端认证上下文中的当前用户。"""
    return CurrentUser(
        user_id=2,
        username=f"{role}-{tenant_id}",
        email=f"{role}-{tenant_id}@example.com",
        display_name="Test User",
        avatar_key=None,
        tenant_id=tenant_id,
        role=role,
        editions=editions,
    )


def _build_client(
    *,
    rows: list[tuple[ImageAsset, ParentChunk, Document]] | None = None,
    storage: Any = None,
    current_user: CurrentUser | None = None,
    override_auth: bool = True,
    with_storage: bool = True,
) -> TestClient:
    """构造仅挂载图片路由的轻量 FastAPI 测试客户端。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(images_router)
    if with_storage:
        test_app.state.storage = storage or _FakeStorage()

    session = _FakeSession(rows if rows is not None else _make_rows())

    async def fake_current_user() -> CurrentUser:
        """返回预设当前用户。"""
        return current_user or _make_current_user()

    async def fake_session() -> AsyncIterator[Any]:
        """产出预设数据库会话替身。"""
        yield session

    test_app.dependency_overrides[get_session] = fake_session
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


def test_get_image_returns_binary_headers_without_storage_details() -> None:
    """验证成功获取图片返回二进制、MIME、长度和不共享缓存头。"""
    storage = _FakeStorage(b"\x89PNG-bytes")
    client = _build_client(storage=storage)

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 200
    assert response.content == b"\x89PNG-bytes"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["content-length"] == str(len(b"\x89PNG-bytes"))
    assert response.headers["cache-control"] == "private, max-age=300"
    assert "internal-folder" not in response.text
    assert storage.downloaded == ["internal-folder/demo.png"]


def test_get_image_uses_any_accessible_binding() -> None:
    """验证图片绑定的多个父块中任意一个可访问即可读取。"""
    blocked = _make_rows(tenant_scope="tenant-b")
    allowed = _make_rows()
    storage = _FakeStorage()
    client = _build_client(rows=[*blocked, *allowed], storage=storage)

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 200
    assert response.content == b"png-bytes"
    assert storage.downloaded == ["internal-folder/demo.png"]


def test_get_image_allows_platform_admin_across_tenant_and_edition() -> None:
    """验证平台管理员可读取其他租户和版本的 active 文档图片。"""
    storage = _FakeStorage()
    client = _build_client(
        rows=_make_rows(
            tenant_scope="tenant-b",
            acl_groups=["admin"],
            edition="self-host",
        ),
        storage=storage,
        current_user=_make_current_user(
            tenant_id="platform",
            role="platform_admin",
            editions=("cloud",),
        ),
    )

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 200
    assert response.content == b"png-bytes"
    assert storage.downloaded == ["internal-folder/demo.png"]


@pytest.mark.parametrize(
    "current_user",
    [
        _make_current_user(tenant_id="tenant-b"),
        _make_current_user(role="customer"),
        _make_current_user(editions=("self-host",)),
    ],
)
def test_get_image_returns_404_when_acl_denies(current_user: CurrentUser) -> None:
    """验证租户、角色或版本不匹配统一返回 404 且不读取对象存储。"""
    storage = _FakeStorage()
    client = _build_client(storage=storage, current_user=current_user)

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 404
    assert response.json() == {
        "code": "IMAGE_NOT_FOUND",
        "message": "图片不存在或无权访问",
        "data": None,
    }
    assert "sop-a" not in response.text
    assert storage.downloaded == []


def test_get_image_returns_404_when_missing_or_storage_object_missing() -> None:
    """验证数据库无记录或对象文件缺失都统一返回 404。"""
    missing_client = _build_client(rows=[])
    response = missing_client.get("/api/v1/images/img_abc")
    assert response.status_code == 404
    assert response.json()["code"] == "IMAGE_NOT_FOUND"

    missing_storage_client = _build_client(storage=_FakeStorage(error=StorageNotFoundError()))
    response = missing_storage_client.get("/api/v1/images/img_abc")
    assert response.status_code == 404
    assert response.json()["code"] == "IMAGE_NOT_FOUND"


def test_get_image_returns_503_and_redacts_storage_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证存储异常返回 503 且响应和日志不泄漏密钥或本地路径。"""
    secret = "test-access-key-secret C:\\secret\\demo.png"
    storage = _FakeStorage(error=StorageError(secret))
    client = _build_client(storage=storage)

    with caplog.at_level(logging.WARNING):
        response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 503
    assert response.json() == {
        "code": "SERVICE_UNAVAILABLE",
        "message": "图片服务暂不可用，请稍后重试",
        "data": None,
    }
    assert secret not in response.text
    assert secret not in caplog.text
    assert "internal-folder" not in response.text
    assert "internal-folder" not in caplog.text


def test_get_image_returns_401_without_token() -> None:
    """验证未登录访问受保护图片返回 401。"""
    client = _build_client(override_auth=False)

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_get_image_returns_503_when_storage_not_initialized() -> None:
    """验证对象存储未在应用生命周期初始化时返回 503。"""
    client = _build_client(with_storage=False)

    response = client.get("/api/v1/images/img_abc")

    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_UNAVAILABLE"


async def test_image_service_raises_not_found_without_candidates() -> None:
    """验证服务层在没有候选记录时抛出 IMAGE_NOT_FOUND。"""
    service = ImageService(
        _FakeSession([]),  # type: ignore[arg-type]
        _FakeStorage(),  # type: ignore[arg-type]
    )
    with pytest.raises(ImageNotFoundError):
        await service.get_image("img_abc", TEST_SCOPE)
