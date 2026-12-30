"""FastAPI 认证依赖：从 Bearer JWT 获取当前登录用户和权限范围。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import InvalidTokenError
from app.core.security import AccessTokenClaims, decode_access_token_claims
from app.infra.database import get_session_factory
from app.modules.auth.exceptions import InvalidCredentialsError, UnauthorizedError
from app.modules.auth.service import AuthService, CurrentUser

# auto_error=False 让缺失或非法 Authorization 头统一抛出 UnauthorizedError。
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class AuthContext:
    """已认证请求上下文：当前用户与访问令牌声明。"""

    user: CurrentUser  # 当前登录用户与权限上下文
    claims: AccessTokenClaims  # 访问令牌用户主键、jti、token_version 和过期时间


async def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> AuthContext:
    """校验 Bearer JWT、检查撤销状态并从数据库加载当前用户及权限。

    参数:
        credentials: 由 HTTPBearer 解析的 Authorization 头凭据。

    返回值:
        包含当前用户和访问令牌声明的认证上下文。

    异常:
        UnauthorizedError: Authorization 头缺失、令牌无效、已注销、版本失效或用户/租户不可用。
    """
    # 1. 校验 Authorization 头存在、使用 Bearer 方案且令牌文本非空。
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise UnauthorizedError("未登录或访问令牌缺失")

    # 2. 验证 JWT 签名、签发方、受众、有效期、撤销标识和令牌版本，解析令牌声明。
    try:
        claims = decode_access_token_claims(credentials.credentials.strip())
    except InvalidTokenError as exc:
        raise UnauthorizedError("访问令牌无效或已过期") from exc

    # 3. 每次请求回查数据库：先检查 jti 是否已撤销，再校验令牌版本和用户状态。
    try:
        async with get_session_factory()() as session:
            service = AuthService(session)
            if await service.is_token_revoked(claims.jti):
                raise UnauthorizedError("访问令牌已注销，请重新登录")
            return AuthContext(
                user=await service.authenticate(claims.user_id, claims.token_version),
                claims=claims,
            )
    except InvalidCredentialsError as exc:
        raise UnauthorizedError("登录状态已失效，请重新登录") from exc


async def get_current_user(
    context: Annotated[AuthContext, Depends(get_auth_context)],
) -> CurrentUser:
    """从已认证上下文返回当前用户与权限信息。

    参数:
        context: 认证依赖解析出的当前用户和访问令牌声明。

    返回值:
        包含租户、角色和可用版本的 CurrentUser。
    """
    # 1. 普通业务接口只需要用户权限上下文，不暴露令牌声明。
    return context.user
