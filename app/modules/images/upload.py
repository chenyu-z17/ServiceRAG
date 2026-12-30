"""知识库图片资产上传：校验、内容去重和对象存储写入。"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.media import detect_image_type
from app.infra.storage import ObjectStorage, StorageError
from app.modules.images.exceptions import (
    ImageFileTooLargeError,
    ImageNameConflictError,
    ImageStorageUnavailableError,
    ImageUnsupportedFileTypeError,
    ImageUploadForbiddenError,
    ImageUploadValidationError,
)
from app.modules.images.repository import ImageUploadRepository
from app.modules.images.schemas import UploadedImageItem, UploadImagesResponse
from app.rag.models import ImageAsset

logger = logging.getLogger(__name__)

# 图片上传限制与允许角色，与文档上传契约保持一致。
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_UPLOAD_IMAGES = 10
IMAGE_UPLOAD_ROLES = frozenset({"admin", "platform_admin"})


def _safe_file_name(raw_name: str | None) -> str:
    """只保留文件名 basename，并拒绝空名、空字节和路径越界标记。"""
    # 1. 统一路径分隔符后取最后一段，避免客户端传入目录或越界路径。
    if not raw_name:
        raise ImageUploadValidationError("图片文件名不合法")
    base_name = raw_name.replace("\\", "/").split("/")[-1].strip()
    if not base_name or base_name in {".", ".."} or "\x00" in base_name:
        raise ImageUploadValidationError("图片文件名不合法")
    return base_name


def _asset_file_name(asset: ImageAsset) -> str:
    """返回图片资产的原始文件名，兼容历史种子的 storage_key 文件名。"""
    metadata_name = asset.asset_metadata.get("file_name") if asset.asset_metadata else None
    if isinstance(metadata_name, str) and metadata_name.strip():
        return metadata_name
    return Path(asset.storage_key).name


def _image_scope(scope: AccessScope) -> str:
    """返回图片归属范围：平台管理员为全局产品图片，租户管理员为当前租户。"""
    # 1. 与文档归属保持一致，product_doc 使用全局范围，其余使用租户 ID。
    return "*" if scope.role == "platform_admin" else scope.tenant_id


def _image_id(scope_key: str, sha256: str) -> str:
    """按归属范围和内容生成不会跨范围冲突的稳定图片 ID。"""
    # 1. 全局图片保持种子规则；租户图片混入租户 ID 后取哈希前 16 位。
    if scope_key == "*":
        return f"img_{sha256[:16]}"
    digest = hashlib.sha256(f"{scope_key}:{sha256}".encode()).hexdigest()
    return f"img_{digest[:16]}"


def _storage_key(scope_key: str, image_id: str, extension: str) -> str:
    """生成带归属前缀的对象存储 key，避免不同租户同名文件互相覆盖。"""
    # 1. 全局图片和租户图片分别放在独立前缀下。
    folder = "global" if scope_key == "*" else f"tenants/{scope_key}"
    return f"uploads/{folder}/{image_id}{extension}"


class ImageUploadService:
    """上传图片资产并按 sha256 / 文件名去重。"""

    def __init__(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
        repository: ImageUploadRepository | None = None,
    ) -> None:
        self._session = session
        self._storage = storage
        self._repository = repository or ImageUploadRepository(session)

    async def upload_images(
        self,
        scope: AccessScope,
        files: list[tuple[str | None, bytes]],
    ) -> tuple[UploadImagesResponse, bool]:
        """校验并保存一组图片资产。

        参数:
            scope: 服务端构造的当前请求访问范围。
            files: 客户端上传的 (原始文件名, 文件字节) 列表。

        返回值:
            (上传响应, 是否至少创建了一张新图片)。

        异常:
            ImageUploadForbiddenError: 当前角色不是 admin 或 platform_admin。
            ImageUploadValidationError: 文件数量或文件名不合法。
            ImageFileTooLargeError: 超过单文件 10 MB 限制。
            ImageUnsupportedFileTypeError: 魔数不是 PNG / JPEG / WebP。
            ImageNameConflictError: 同名文件对应不同内容。
            ImageStorageUnavailableError: 对象存储写入失败。
        """
        # 1. 只允许管理员和平台管理员上传，并校验数量范围。
        if scope.role not in IMAGE_UPLOAD_ROLES:
            raise ImageUploadForbiddenError()
        if not 1 <= len(files) <= MAX_UPLOAD_IMAGES:
            raise ImageUploadValidationError()

        items: list[UploadedImageItem] = []
        created = False
        uploaded_keys: list[str] = []
        scope_key = _image_scope(scope)
        try:
            async with self._session.begin():
                # 2. 逐张校验大小、魔数和文件名，按当前归属范围内的内容或文件名复用已有资产。
                for raw_name, content in files:
                    file_name = _safe_file_name(raw_name)
                    if len(content) > MAX_IMAGE_BYTES:
                        raise ImageFileTooLargeError()
                    detected = detect_image_type(content)
                    if detected is None:
                        raise ImageUnsupportedFileTypeError()
                    mime_type, extension = detected
                    sha256 = hashlib.sha256(content).hexdigest()

                    same_name = await self._repository.get_by_file_name(file_name, scope_key)
                    if same_name is not None and same_name.sha256 != sha256:
                        raise ImageNameConflictError(f"图片文件名 {file_name} 已对应不同内容")

                    existing = same_name or await self._repository.get_by_sha256(sha256, scope_key)
                    if existing is not None:
                        items.append(self._build_item(existing, duplicate=True))
                        continue

                    # 3. 新图片写入带归属前缀的对象存储 key 并保存元数据。
                    image_id = _image_id(scope_key, sha256)
                    storage_key = _storage_key(scope_key, image_id, extension)
                    try:
                        await self._storage.upload_bytes(storage_key, content, mime_type)
                    except StorageError as exc:
                        logger.error(
                            "图片资产上传存储失败 image_id=%s error_type=%s",
                            image_id,
                            type(exc).__name__,
                        )
                        raise ImageStorageUnavailableError() from exc
                    uploaded_keys.append(storage_key)

                    asset = ImageAsset(
                        image_id=image_id,
                        storage_key=storage_key,
                        tenant_scope=scope_key,
                        source_url=None,
                        mime_type=mime_type,
                        file_size=len(content),
                        sha256=sha256,
                        width=None,
                        height=None,
                        status="active",
                        asset_metadata={"file_name": file_name, "uploaded": True},
                    )
                    await self._repository.add(asset)
                    items.append(
                        UploadedImageItem(
                            image_id=asset.image_id,
                            file_name=file_name,
                            mime_type=mime_type,
                            file_size=asset.file_size,
                            sha256=sha256,
                            width=None,
                            height=None,
                            url=f"/api/v1/images/{asset.image_id}",
                            duplicate=False,
                        )
                    )
                    created = True
        except Exception:
            # 4. 任意一步失败时回滚事务，并清理本批次已上传的对象。
            for key in uploaded_keys:
                await self._delete_storage_safely(key)
            raise

        logger.info(
            "图片资产上传完成 tenant_id=%s total=%s created=%s",
            scope.tenant_id,
            len(items),
            created,
        )
        return UploadImagesResponse(items=items), created

    @staticmethod
    def _build_item(asset: ImageAsset, *, duplicate: bool) -> UploadedImageItem:
        """把图片资产转换为响应项。"""
        return UploadedImageItem(
            image_id=asset.image_id,
            file_name=_asset_file_name(asset),
            mime_type=asset.mime_type,
            file_size=asset.file_size,
            sha256=asset.sha256,
            width=asset.width,
            height=asset.height,
            url=f"/api/v1/images/{asset.image_id}",
            duplicate=duplicate,
        )

    async def _delete_storage_safely(self, key: str) -> None:
        """清理失败批次已上传对象，删除失败只记录类型。"""
        try:
            await self._storage.delete(key)
        except StorageError as exc:
            logger.warning("图片资产回滚删除失败 error_type=%s", type(exc).__name__)
