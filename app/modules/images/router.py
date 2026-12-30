"""受保护图片 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse
from app.infra.database import get_session
from app.infra.storage import ObjectStorage
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.images.exceptions import ImageStorageUnavailableError
from app.modules.images.schemas import UploadImagesResponse
from app.modules.images.service import ImageService
from app.modules.images.upload import MAX_IMAGE_BYTES, ImageUploadService

router = APIRouter(prefix="/api/v1", tags=["images"])


def get_image_storage(request: Request) -> ObjectStorage:
    """从 FastAPI 全局 state 读取 lifespan 初始化的对象存储。

    参数:
        request: 当前 HTTP 请求，用于访问 app.state。

    返回值:
        对象存储实例。

    异常:
        ImageStorageUnavailableError: 对象存储尚未初始化时抛出。
    """
    # 1. 对象存储由 lifespan 初始化，未就绪时返回 503。
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        raise ImageStorageUnavailableError()
    return storage


@router.get("/images/{image_id}", summary="受保护的图片获取")
async def get_image(
    image_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_image_storage)],
) -> Response:
    """按服务端权限校验后返回图片二进制。

    参数:
        image_id: 路径中的图片稳定 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。

    返回值:
        图片二进制响应，包含实际 MIME 类型和私有缓存头。
    """
    # 1. 使用服务端权限范围校验 ACL 并读取图片内容。
    image = await ImageService(session, storage).get_image(image_id, current_user.scope)

    # 2. 返回原始二进制，响应头禁止共享缓存。
    return Response(
        content=image.content,
        media_type=image.mime_type,
        headers={
            "Content-Length": str(len(image.content)),
            "Cache-Control": "private, max-age=300",
        },
    )


@router.post(
    "/uploads/images",
    response_model=ApiResponse[UploadImagesResponse],
    summary="上传图片资产",
)
async def upload_images(
    response: Response,
    files: Annotated[list[UploadFile], File(description="1~10 张 PNG/JPEG/WebP 图片")],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_image_storage)],
) -> ApiResponse[UploadImagesResponse]:
    """上传知识库图片资产，按内容和文件名去重。

    参数:
        response: FastAPI 响应对象，用于按是否新建资产设置 201 或 200。
        files: multipart 重复字段 files 中的图片文件列表。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。

    返回值:
        统一响应包装的逐张图片上传结果。
    """
    # 1. 读取上限加一字节的文件内容，交由服务层校验角色、数量、大小、魔数和冲突。
    payload = [(file.filename, await file.read(MAX_IMAGE_BYTES + 1)) for file in files]
    result, created = await ImageUploadService(session, storage).upload_images(
        current_user.scope,
        payload,
    )
    # 2. 至少新建一张图片返回 201，全部复用已有资产返回 200。
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return ApiResponse[UploadImagesResponse](data=result)
