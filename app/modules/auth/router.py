"""认证相关 HTTP 接口。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse
from app.infra.database import get_session
from app.infra.storage import ObjectStorage
from app.modules.auth.avatar import (
    MAX_AVATAR_BYTES,
    AvatarService,
    load_avatar_content,
)
from app.modules.auth.dependencies import AuthContext, get_auth_context, get_current_user
from app.modules.auth.exceptions import AvatarStorageUnavailableError
from app.modules.auth.schemas import (
    ActivateRequest,
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserInfo,
)
from app.modules.auth.service import AuthService, CurrentUser

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def get_avatar_storage(request: Request) -> ObjectStorage:
    """从 FastAPI 全局 state 读取 lifespan 初始化的对象存储。

    参数:
        request: 当前 HTTP 请求，用于访问 app.state。

    返回值:
        对象存储实例。

    异常:
        AvatarStorageUnavailableError: 对象存储尚未初始化时抛出。
    """
    # 1. 对象存储由 lifespan 初始化，未就绪时返回 503。
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        raise AvatarStorageUnavailableError()
    return storage


@router.post(
    "/register",
    response_model=ApiResponse[AuthResponse],
    status_code=status.HTTP_201_CREATED,
    summary="公开注册",
)
async def register(
    request: RegisterRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[AuthResponse]:
    """在默认租户内创建固定 customer 角色用户并返回访问令牌。

    参数:
        request: 公开注册请求，不接受 role 和 tenant_id 字段。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的访问令牌、有效期和用户信息。
    """
    # 1. 调用认证服务完成事务内注册，并将结果包装为统一响应。
    auth_data = await AuthService(session).register(request)
    return ApiResponse[AuthResponse](data=auth_data)


@router.post("/login", response_model=ApiResponse[AuthResponse], summary="用户登录")
async def login(
    request: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[AuthResponse]:
    """使用用户名或邮箱和密码登录并返回 JWT 访问令牌。

    参数:
        request: 登录请求，用户名字段可填用户名或邮箱。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的访问令牌、有效期和用户信息。
    """
    # 1. 校验登录凭据并签发令牌；业务异常由全局处理器转换为统一错误响应。
    auth_data = await AuthService(session).login(request)
    return ApiResponse[AuthResponse](data=auth_data)


@router.post(
    "/activate",
    response_model=ApiResponse[AuthResponse],
    summary="激活账号并设置密码",
)
async def activate(
    request: ActivateRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[AuthResponse]:
    """使用一次性激活令牌设置密码、启用账号并直接返回认证信息。

    参数:
        request: 激活请求，仅允许激活令牌和新密码。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的访问令牌、有效期和用户信息。
    """
    # 1. 校验令牌并设置密码，成功后可携带返回的 JWT 直接访问受保护接口。
    auth_data = await AuthService(session).activate(request)
    return ApiResponse[AuthResponse](data=auth_data)


@router.get("/me", response_model=ApiResponse[UserInfo], summary="当前登录用户")
async def read_current_user(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> ApiResponse[UserInfo]:
    """返回当前 JWT 对应的用户、租户、角色和可用版本。

    参数:
        current_user: 认证依赖从数据库加载的当前用户上下文。

    返回值:
        统一响应包装的当前用户信息。
    """
    # 1. 直接返回服务端数据库身份，不读取客户端传入的 tenant_id 或 role。
    user_info = current_user.to_user_info()
    return ApiResponse[UserInfo](data=user_info)


@router.patch("/me", response_model=ApiResponse[UserInfo], summary="修改当前用户资料")
async def update_current_user(
    request: UpdateProfileRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[UserInfo]:
    """修改当前登录用户的展示名称或登录邮箱。

    参数:
        request: 个人资料修改请求，仅允许 display_name 和 email。
        current_user: 认证依赖从数据库加载的当前用户上下文。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的更新后用户信息。
    """
    # 1. 目标用户只取认证上下文的 user_id，禁止提交 role、tenant_id 等权限字段。
    # 2. 调用认证服务在事务内更新资料并返回最新 UserInfo。
    user_info = await AuthService(session).update_profile(current_user.user_id, request)
    return ApiResponse[UserInfo](data=user_info)


@router.post(
    "/change-password",
    response_model=ApiResponse[None],
    summary="修改密码",
)
async def change_password(
    request: ChangePasswordRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[None]:
    """修改当前登录用户密码，并使该用户此前签发的全部访问令牌失效。

    参数:
        request: 修改密码请求，仅允许当前密码和新密码。
        current_user: 认证依赖从数据库加载的当前用户上下文。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的成功结果，data 固定为 null。
    """
    # 1. 目标用户只取认证上下文的 user_id，禁止提交角色、租户等额外字段。
    # 2. 校验当前密码并更新密码哈希，同时递增 token_version 使旧 JWT 全部失效。
    await AuthService(session).change_password(current_user.user_id, request)
    # 3. 返回统一成功响应，不返回密码、哈希或令牌。
    return ApiResponse[None](data=None)


@router.post("/logout", response_model=ApiResponse[None], summary="退出登录")
async def logout(
    context: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[None]:
    """注销当前 Bearer 访问令牌，使其在剩余有效期内无法再访问受保护接口。

    参数:
        context: 已通过认证且未撤销的当前用户与访问令牌声明。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的成功结果，data 固定为 null。
    """
    # 1. 将当前令牌 jti 写入撤销表，并顺手清理已过期的撤销记录。
    await AuthService(session).logout(context.claims)
    # 2. 返回统一成功响应，不返回令牌或 jti 信息。
    return ApiResponse[None](data=None)


@router.post(
    "/me/avatar",
    response_model=ApiResponse[UserInfo],
    summary="上传或替换当前用户头像",
)
async def upload_avatar(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_avatar_storage)],
    file: Annotated[
        UploadFile,
        File(description="头像图片，支持 PNG / JPEG / WebP，单个文件最大 2 MB"),
    ],
) -> ApiResponse[UserInfo]:
    """上传或替换当前登录用户的头像。

    参数:
        current_user: 认证依赖从数据库加载的当前用户上下文。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。
        file: multipart 表单中的头像文件。

    返回值:
        统一响应包装的更新后用户信息。
    """
    # 1. 只读取上限加一字节，避免超大文件占满内存，并确保文件句柄关闭。
    try:
        content = await file.read(MAX_AVATAR_BYTES + 1)
    finally:
        await file.close()

    # 2. 目标用户只取认证上下文的 user_id，校验后保存头像并返回最新 UserInfo。
    user_info = await AvatarService(session, storage).upload_avatar(
        current_user.user_id,
        content,
    )
    return ApiResponse[UserInfo](data=user_info)


@router.delete(
    "/me/avatar",
    response_model=ApiResponse[UserInfo],
    summary="删除当前用户头像",
)
async def delete_avatar(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_avatar_storage)],
) -> ApiResponse[UserInfo]:
    """删除当前登录用户的头像，未设置头像时幂等返回成功。

    参数:
        current_user: 认证依赖从数据库加载的当前用户上下文。
        session: 请求级 PostgreSQL 异步会话。
        storage: 应用启动时初始化的对象存储。

    返回值:
        统一响应包装的更新后用户信息。
    """
    # 1. 目标用户只取认证上下文的 user_id，清空头像 key 后返回最新 UserInfo。
    user_info = await AvatarService(session, storage).delete_avatar(current_user.user_id)
    return ApiResponse[UserInfo](data=user_info)


@router.get("/me/avatar", summary="获取当前用户头像")
async def get_avatar(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    storage: Annotated[ObjectStorage, Depends(get_avatar_storage)],
) -> Response:
    """返回当前登录用户的头像二进制。

    参数:
        current_user: 认证依赖从数据库加载的当前用户上下文。
        storage: 应用启动时初始化的对象存储。

    返回值:
        头像二进制响应，包含实际 MIME 类型和私有禁止缓存响应头。
    """
    # 1. 按认证上下文中的头像 key 读取对象，未设置或对象缺失返回 404。
    avatar = await load_avatar_content(
        storage,
        current_user.avatar_key,
        user_id=current_user.user_id,
        tenant_id=current_user.tenant_id,
    )

    # 2. 返回原始图片二进制，禁止共享缓存并强制前端每次携带认证重新获取。
    return Response(
        content=avatar.content,
        media_type=avatar.mime_type,
        headers={
            "Content-Length": str(len(avatar.content)),
            "Cache-Control": "private, no-store",
        },
    )
