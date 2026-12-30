"""用户头像业务：文件校验、对象存储读写和当前用户头像维护。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.media import detect_image_type
from app.infra.storage import (
    ObjectStorage,
    StorageError,
    StorageNotFoundError,
)
from app.modules.auth.exceptions import (
    AvatarNotFoundError,
    AvatarStorageUnavailableError,
    FileTooLargeError,
    UnauthorizedError,
    UnsupportedFileTypeError,
)
from app.modules.auth.models import Tenant, User
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import UserInfo
from app.modules.auth.service import ACTIVE_STATUS, CurrentUser

logger = logging.getLogger(__name__)

# 头像文件大小上限。
MAX_AVATAR_BYTES = 2 * 1024 * 1024
# 头像对象在统一对象存储中的逻辑前缀。
AVATAR_OBJECT_PREFIX = "avatars"
# 扩展名与 MIME 类型映射，句柄由服务端按魔数校验结果生成。
AVATAR_MIME_BY_SUFFIX: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
}


@dataclass(frozen=True, slots=True)
class AvatarContent:
    """读取到的头像二进制和 MIME 类型。"""

    content: bytes  # 头像文件字节
    mime_type: str  # 头像 MIME 类型


def detect_avatar_type(content: bytes) -> tuple[str, str] | None:
    """按文件魔数识别头像格式。

    参数:
        content: 上传文件的字节内容。

    返回值:
        (MIME 类型, 扩展名) 元组；不支持或内容为空时返回 None。
    """
    # 1. 头像与知识库图片共用同一套 PNG / JPEG / WebP 魔数识别。
    return detect_image_type(content)


def _avatar_object_key(avatar_key: str) -> str:
    """把数据库中的头像 key 转换为对象存储 key。"""
    return f"{AVATAR_OBJECT_PREFIX}/{avatar_key}"


def _avatar_mime_type(avatar_key: str, content: bytes) -> str:
    """按头像 key 后缀获取 MIME 类型，后缀异常时回退到魔数识别。"""
    # 1. 正常路径直接使用服务端生成后缀对应的 MIME，避免每次读取都重复解析。
    mime_type = AVATAR_MIME_BY_SUFFIX.get(Path(avatar_key).suffix.lower())
    if mime_type is not None:
        return mime_type

    # 2. 历史或异常 key 没有受支持后缀时，再按文件魔数识别兜底。
    detected = detect_avatar_type(content)
    return detected[0] if detected is not None else "application/octet-stream"


def _build_user_info(user: User, tenant: Tenant) -> UserInfo:
    """复用 CurrentUser 的用户信息组装逻辑。"""
    return CurrentUser(
        user_id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        avatar_key=user.avatar_key,
        tenant_id=tenant.tenant_id,
        role=user.role,
        editions=tuple(tenant.editions),
    ).to_user_info()


class AvatarService:
    """当前登录用户头像的上传、替换和删除服务。"""

    def __init__(
        self,
        session: AsyncSession,
        storage: ObjectStorage,
        repository: AuthRepository | None = None,
    ) -> None:
        self._session = session
        self._storage = storage
        self._repository = repository or AuthRepository(session)

    async def upload_avatar(self, user_id: int, content: bytes) -> UserInfo:
        """校验并保存新头像，更新用户头像 key 后删除旧头像。

        参数:
            user_id: 当前登录用户主键，只来自服务端认证上下文。
            content: 已读取的上限加一字节文件内容。

        返回值:
            更新后的用户信息。

        异常:
            FileTooLargeError: 文件超过 2 MB。
            UnsupportedFileTypeError: 文件魔数不是 PNG / JPEG / WebP。
            UnauthorizedError: 用户或租户记录不存在或已停用。
            AvatarStorageUnavailableError: 对象存储写入失败。
        """
        # 1. 校验文件大小和真实图片类型，并生成随机不透明的头像 key。
        if len(content) > MAX_AVATAR_BYTES:
            raise FileTooLargeError()
        detected = detect_avatar_type(content)
        if detected is None:
            raise UnsupportedFileTypeError()
        mime_type, extension = detected
        avatar_key = f"{uuid4().hex}{extension}"

        # 2. 先上传新对象，保证数据库中的头像引用总能找到文件。
        try:
            await self._storage.upload_bytes(_avatar_object_key(avatar_key), content, mime_type)
        except StorageError as exc:
            logger.error(
                "头像上传失败 user_id=%s error_type=%s",
                user_id,
                type(exc).__name__,
            )
            raise AvatarStorageUnavailableError() from exc

        old_avatar_key: str | None = None
        try:
            # 3. 在同一事务内校验用户/租户状态并更新头像 key。
            async with self._session.begin():
                record = await self._repository.get_user_with_tenant(user_id)
                if record is None:
                    raise UnauthorizedError("登录状态已失效，请重新登录")
                user, tenant = record
                if user.status != ACTIVE_STATUS or tenant.status != ACTIVE_STATUS:
                    raise UnauthorizedError("登录状态已失效，请重新登录")

                old_avatar_key = user.avatar_key
                user.avatar_key = avatar_key
                await self._session.flush()
                user_info = _build_user_info(user, tenant)
                tenant_id = tenant.tenant_id
        except Exception:
            # 4. 数据库更新失败时清理刚上传的新对象，避免留下孤儿文件。
            await self._delete_object_safely(avatar_key, user_id)
            raise

        # 5. 事务提交成功后尽力删除旧对象，删除失败不影响本次上传结果。
        if old_avatar_key and old_avatar_key != avatar_key:
            await self._delete_object_safely(old_avatar_key, user_id)
        logger.info(
            "用户头像已更新 user_id=%s tenant_id=%s",
            user_id,
            tenant_id,
        )
        return user_info

    async def delete_avatar(self, user_id: int) -> UserInfo:
        """删除当前用户头像并清空 avatar_key，未设置头像时幂等成功。

        参数:
            user_id: 当前登录用户主键，只来自服务端认证上下文。

        返回值:
            更新后的用户信息。

        异常:
            UnauthorizedError: 用户或租户记录不存在或已停用。
        """
        old_avatar_key: str | None = None

        # 1. 在同一事务内校验用户/租户状态并清空头像 key。
        async with self._session.begin():
            record = await self._repository.get_user_with_tenant(user_id)
            if record is None:
                raise UnauthorizedError("登录状态已失效，请重新登录")
            user, tenant = record
            if user.status != ACTIVE_STATUS or tenant.status != ACTIVE_STATUS:
                raise UnauthorizedError("登录状态已失效，请重新登录")

            old_avatar_key = user.avatar_key
            if old_avatar_key is not None:
                user.avatar_key = None
                await self._session.flush()
            user_info = _build_user_info(user, tenant)
            tenant_id = tenant.tenant_id

        # 2. 事务提交成功后尽力删除旧对象，未设置头像时直接返回成功。
        if old_avatar_key:
            await self._delete_object_safely(old_avatar_key, user_id)
            logger.info(
                "用户头像已删除 user_id=%s tenant_id=%s",
                user_id,
                tenant_id,
            )
        return user_info

    async def _delete_object_safely(self, avatar_key: str, user_id: int) -> None:
        """删除头像对象，失败只记录脱敏告警。"""
        try:
            await self._storage.delete(_avatar_object_key(avatar_key))
        except StorageError as exc:
            # 只记录用户主键和异常类型，避免对象 key、路径或存储地址进入日志。
            logger.warning(
                "头像对象删除失败 user_id=%s error_type=%s",
                user_id,
                type(exc).__name__,
            )


async def load_avatar_content(
    storage: ObjectStorage,
    avatar_key: str | None,
    *,
    user_id: int,
    tenant_id: str,
) -> AvatarContent:
    """按当前用户头像 key 从对象存储读取头像二进制。

    参数:
        storage: 对象存储实例。
        avatar_key: 当前用户的头像 key，未设置时为 None。
        user_id: 当前登录用户主键，用于脱敏日志。
        tenant_id: 当前用户租户 ID，用于脱敏日志。

    返回值:
        头像二进制与 MIME 类型。

    异常:
        AvatarNotFoundError: 未设置头像或对象文件缺失。
        AvatarStorageUnavailableError: 对象存储读取失败。
    """
    # 1. 未设置头像直接返回 404。
    if not avatar_key:
        raise AvatarNotFoundError()

    # 2. 从对象存储读取头像，区分对象缺失和存储依赖异常。
    try:
        content = await storage.download_bytes(_avatar_object_key(avatar_key))
    except StorageNotFoundError as exc:
        logger.warning(
            "头像对象缺失 user_id=%s tenant_id=%s",
            user_id,
            tenant_id,
        )
        raise AvatarNotFoundError() from exc
    except StorageError as exc:
        logger.error(
            "头像存储读取失败 user_id=%s tenant_id=%s error_type=%s",
            user_id,
            tenant_id,
            type(exc).__name__,
        )
        raise AvatarStorageUnavailableError() from exc

    return AvatarContent(
        content=content,
        mime_type=_avatar_mime_type(avatar_key, content),
    )
