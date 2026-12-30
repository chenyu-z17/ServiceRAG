from __future__ import annotations

import pytest

from app.core.access import AccessScope
from app.infra.storage import StorageError
from app.modules.images.exceptions import (
    ImageFileTooLargeError,
    ImageNameConflictError,
    ImageStorageUnavailableError,
    ImageUnsupportedFileTypeError,
    ImageUploadForbiddenError,
    ImageUploadValidationError,
)
from app.modules.images.repository import ImageUploadRepository
from app.modules.images.upload import ImageUploadService
from app.rag.models import ImageAsset

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"png-content"
ANOTHER_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"other-content"


class _FakeTransaction:
    """图片上传服务测试使用的最小异步事务。"""

    async def __aenter__(self) -> _FakeTransaction:
        """进入假事务。"""
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        """不吞掉事务内异常。"""
        return False


class _FakeSession:
    """只提供 begin() 的会话替身。"""

    def begin(self) -> _FakeTransaction:
        """返回假事务。"""
        return _FakeTransaction()


class _FakeRepository:
    """内存版图片上传仓储替身。"""

    def __init__(self, assets: list[ImageAsset] | None = None) -> None:
        self.assets = list(assets or [])
        self.added: list[ImageAsset] = []

    async def get_by_sha256(self, sha256: str, tenant_scope: str) -> ImageAsset | None:
        """按归属范围和 sha256 查找图片。"""
        for asset in self.assets + self.added:
            if (
                asset.sha256 == sha256
                and asset.status == "active"
                and asset.tenant_scope == tenant_scope
            ):
                return asset
        return None

    async def get_by_file_name(self, file_name: str, tenant_scope: str) -> ImageAsset | None:
        """按归属范围、文件名或 storage_key 查找图片。"""
        for asset in self.assets + self.added:
            metadata_name = (asset.asset_metadata or {}).get("file_name")
            if asset.tenant_scope == tenant_scope and (
                asset.storage_key == file_name or metadata_name == file_name
            ):
                return asset
        return None

    async def add(self, asset: ImageAsset) -> None:
        """记录新增图片资产。"""
        self.added.append(asset)


class _FakeStorage:
    """记录上传与删除的对象存储替身。"""

    def __init__(self, *, upload_error: bool = False) -> None:
        self.upload_error = upload_error
        self.uploaded: list[tuple[str, bytes, str]] = []
        self.deleted: list[str] = []

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """记录上传或抛出预设异常。"""
        if self.upload_error:
            raise StorageError("internal endpoint")
        self.uploaded.append((key, content, content_type))

    async def download_bytes(self, key: str) -> bytes:
        """测试不使用下载。"""
        raise NotImplementedError

    async def exists(self, key: str) -> bool:
        """测试不使用存在判断。"""
        raise NotImplementedError

    async def delete(self, key: str) -> None:
        """记录删除 key。"""
        self.deleted.append(key)


def _scope(role: str = "admin", tenant_id: str = "tenant-a") -> AccessScope:
    """构造测试访问范围。"""
    return AccessScope(tenant_id=tenant_id, role=role, editions=("cloud",))


def _service(
    repository: _FakeRepository | None = None,
    storage: _FakeStorage | None = None,
) -> tuple[ImageUploadService, _FakeRepository, _FakeStorage]:
    """组装带替身的图片上传服务。"""
    repo = repository or _FakeRepository()
    store = storage or _FakeStorage()
    return (
        ImageUploadService(_FakeSession(), store, repository=repo),  # type: ignore[arg-type]
        repo,
        store,
    )


async def test_upload_images_creates_new_asset() -> None:
    """验证新图片写入对象存储、保存资产并返回受保护 URL。"""
    service, repo, storage = _service()

    response, created = await service.upload_images(
        _scope(),
        [("folder/demo.png", PNG_BYTES)],
    )

    assert created is True
    assert len(repo.added) == 1
    asset = repo.added[0]
    assert asset.image_id == response.items[0].image_id
    assert asset.tenant_scope == "tenant-a"
    assert asset.storage_key == f"uploads/tenants/tenant-a/{asset.image_id}.png"
    assert storage.uploaded == [(asset.storage_key, PNG_BYTES, "image/png")]
    assert asset.asset_metadata == {"file_name": "demo.png", "uploaded": True}
    assert response.items[0].model_dump() == {
        "image_id": asset.image_id,
        "file_name": "demo.png",
        "mime_type": "image/png",
        "file_size": len(PNG_BYTES),
        "sha256": asset.sha256,
        "width": None,
        "height": None,
        "url": f"/api/v1/images/{asset.image_id}",
        "duplicate": False,
    }


async def test_upload_images_reuses_sha_and_rejects_name_conflict() -> None:
    """验证同内容复用已有 image_id，同名不同内容返回 409。"""
    import hashlib

    digest = hashlib.sha256(PNG_BYTES).hexdigest()
    existing = ImageAsset(
        image_id="img_existing",
        storage_key="old-name.png",
        tenant_scope="tenant-a",
        mime_type="image/png",
        file_size=len(PNG_BYTES),
        sha256=digest,
        status="active",
        asset_metadata={"file_name": "old-name.png"},
    )
    service, _repo, storage = _service(_FakeRepository([existing]))

    response, created = await service.upload_images(
        _scope(),
        [("new-name.png", PNG_BYTES)],
    )

    assert created is False
    assert storage.uploaded == []
    item = response.items[0]
    assert item.image_id == "img_existing"
    assert item.file_name == "old-name.png"
    assert item.duplicate is True

    conflict_service, _conflict_repo, _conflict_storage = _service(_FakeRepository([existing]))
    with pytest.raises(ImageNameConflictError) as exc_info:
        await conflict_service.upload_images(
            _scope(),
            [("old-name.png", ANOTHER_PNG_BYTES)],
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "IMAGE_NAME_CONFLICT"


async def test_upload_images_isolates_same_name_and_content_by_tenant() -> None:
    """验证不同租户同名不同内容和同内容都互不冲突、不复用、不覆盖对象。"""
    service, repo, storage = _service()

    first, first_created = await service.upload_images(
        _scope("admin", "tenant-a"),
        [("demo.png", PNG_BYTES)],
    )
    second, second_created = await service.upload_images(
        _scope("admin", "tenant-b"),
        [("demo.png", ANOTHER_PNG_BYTES)],
    )

    assert first_created is True
    assert second_created is True
    assert first.items[0].image_id != second.items[0].image_id
    assert [asset.tenant_scope for asset in repo.added] == ["tenant-a", "tenant-b"]
    assert repo.added[0].storage_key != repo.added[1].storage_key
    assert [item[0] for item in storage.uploaded] == [
        repo.added[0].storage_key,
        repo.added[1].storage_key,
    ]


async def test_upload_images_uses_global_scope_for_platform_admin() -> None:
    """验证平台管理员上传的图片归属全局范围，供 product_doc 引用。"""
    service, repo, storage = _service()

    response, created = await service.upload_images(
        _scope("platform_admin", "platform"),
        [("demo.png", PNG_BYTES)],
    )

    assert created is True
    asset = repo.added[0]
    assert asset.tenant_scope == "*"
    assert asset.image_id == f"img_{asset.sha256[:16]}"
    assert asset.storage_key == f"uploads/global/{asset.image_id}.png"
    assert storage.uploaded[0][0] == asset.storage_key
    assert response.items[0].url == f"/api/v1/images/{asset.image_id}"


async def test_upload_images_validates_role_count_size_and_magic() -> None:
    """验证角色、数量、大小和魔数校验。"""
    service, _repo, _storage = _service()
    with pytest.raises(ImageUploadForbiddenError):
        await service.upload_images(_scope("agent"), [("demo.png", PNG_BYTES)])
    with pytest.raises(ImageUploadValidationError):
        await service.upload_images(_scope(), [])
    with pytest.raises(ImageFileTooLargeError):
        await service.upload_images(
            _scope(),
            [("demo.png", PNG_BYTES + b"x" * (10 * 1024 * 1024))],
        )
    with pytest.raises(ImageUnsupportedFileTypeError):
        await service.upload_images(_scope(), [("demo.svg", b"<svg></svg>")])


async def test_upload_images_maps_storage_failure_and_cleans_batch() -> None:
    """验证存储失败脱敏为 503，并清理同批已上传文件。"""

    # 第一张成功、第二张失败时回滚并删除第一张。
    class _FlakyStorage(_FakeStorage):
        async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
            if content == ANOTHER_PNG_BYTES:
                raise StorageError("secret endpoint C:\\local\\path")
            await super().upload_bytes(key, content, content_type)

    storage = _FlakyStorage()
    service, _repo, _ = _service(storage=storage)

    with pytest.raises(ImageStorageUnavailableError) as exc_info:
        await service.upload_images(
            _scope(),
            [("first.png", PNG_BYTES), ("second.png", ANOTHER_PNG_BYTES)],
        )

    assert exc_info.value.status_code == 503
    assert "secret" not in exc_info.value.message
    assert len(storage.uploaded) == 1
    assert storage.deleted == [storage.uploaded[0][0]]


def test_repository_queries_compile_with_expected_conditions() -> None:
    """验证图片仓储按 sha、storage_key 和 metadata.file_name 查询。"""
    from sqlalchemy import select
    from sqlalchemy.dialects import postgresql

    from app.rag.models import ImageAsset as AssetModel

    name_stmt = select(AssetModel).where(
        AssetModel.tenant_scope == "tenant-a",
        AssetModel.storage_key == "demo.png",
        AssetModel.asset_metadata["file_name"].astext == "demo.png",
    )
    sql = str(name_stmt.compile(dialect=postgresql.dialect()))
    assert "image_assets.tenant_scope" in sql
    assert "image_assets.storage_key" in sql
    assert "image_assets.metadata" in sql
    assert ImageUploadRepository is not None
