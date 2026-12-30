"""受保护图片读取：ACL 校验后从对象存储读取二进制。"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.infra.storage import ObjectStorage, StorageError, StorageNotFoundError
from app.modules.images.exceptions import ImageNotFoundError, ImageStorageUnavailableError
from app.rag.acl import is_accessible
from app.rag.repository import RetrievalRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ImageContent:
    """读取到的图片二进制和 MIME 类型。"""

    content: bytes  # 图片文件字节
    mime_type: str  # 图片 MIME 类型


class ImageService:
    """按服务端权限范围读取受保护图片。"""

    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._storage = storage

    async def get_image(self, image_id: str, scope: AccessScope) -> ImageContent:
        """校验图片访问权限并从对象存储读取图片。

        参数:
            image_id: 图片稳定 ID。
            scope: 服务端根据登录用户和租户构造的访问范围。

        返回值:
            包含图片字节和 MIME 类型的 ImageContent。

        异常:
            ImageNotFoundError: 图片不存在、状态不可用、无权访问或对象文件缺失。
            ImageStorageUnavailableError: 对象存储读取失败。
        """
        # 1. 查询图片绑定的父块与文档，找到归属范围匹配且 ACL 可通过的记录。
        candidates = await RetrievalRepository(self._session).get_image_access_candidates(image_id)
        asset = next(
            (
                candidate
                for candidate, parent, _document in candidates
                if (
                    candidate.tenant_scope in ("*", scope.tenant_id)
                    or scope.role == "platform_admin"
                )
                and is_accessible(
                    tenant_scope=parent.tenant_scope,
                    acl_groups=parent.acl_groups,
                    edition=parent.edition,
                    scope=scope,
                )
            ),
            None,
        )
        if asset is None:
            raise ImageNotFoundError()

        # 2. 从对象存储读取图片，区分对象缺失和存储依赖异常。
        try:
            content = await self._storage.download_bytes(asset.storage_key)
        except StorageNotFoundError as exc:
            logger.warning(
                "图片对象缺失 image_id=%s tenant_id=%s",
                image_id,
                scope.tenant_id,
            )
            raise ImageNotFoundError() from exc
        except StorageError as exc:
            # 只记录异常类型，避免对象存储地址、凭据或本地路径进入日志。
            logger.error(
                "图片存储读取失败 image_id=%s tenant_id=%s error_type=%s",
                image_id,
                scope.tenant_id,
                type(exc).__name__,
            )
            raise ImageStorageUnavailableError() from exc

        return ImageContent(content=content, mime_type=asset.mime_type)
