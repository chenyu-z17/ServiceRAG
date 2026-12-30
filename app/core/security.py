"""密码哈希与 JWT 访问令牌工具。"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app.core.config import get_settings
from app.core.exceptions import InvalidTokenError

# JWT 签发方与受众，校验时同时限制，避免令牌被其他服务复用。
JWT_ISSUER = "servicerag"
JWT_AUDIENCE = "servicerag"


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """已校验访问令牌中的身份与撤销所需声明。"""

    user_id: int  # JWT sub 对应的用户主键
    jti: str  # 令牌唯一标识，用于退出登录后的撤销黑名单
    token_version: int  # 用户级令牌版本，修改密码后旧版本令牌失效
    expires_at: datetime  # 令牌过期时间（UTC）


# 进程级 Argon2 密码哈希器，使用 pwdlib 推荐参数。
_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """使用 Argon2 生成带随机盐的密码哈希。

    参数:
        password: 待哈希的明文密码。

    返回值:
        可写入 users.password_hash 的密码哈希字符串。
    """
    # 1. 对明文密码执行推荐算法哈希，每次调用都会生成独立随机盐。
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """校验明文密码与数据库中的密码哈希是否匹配。

    参数:
        password: 用户提交的明文密码。
        password_hash: 数据库中保存的 Argon2 密码哈希。

    返回值:
        匹配返回 True，不匹配或哈希损坏返回 False。
    """
    # 1. 哈希损坏或格式不合法时按校验失败处理，避免接口返回 500。
    try:
        return _password_hash.verify(password, password_hash)
    except (PwdlibError, ValueError):
        return False


def generate_activation_token() -> str:
    """生成一次性账号激活令牌明文。

    参数:
        无。

    返回值:
        带固定前缀的高熵随机令牌字符串，仅在创建响应中返回一次。
    """
    # 1. 使用安全随机数生成足够熵的令牌，避免可被猜测。
    return f"act_{secrets.token_urlsafe(32)}"


def hash_activation_token(token: str) -> str:
    """计算激活令牌的 SHA-256 十六进制哈希。

    参数:
        token: 激活令牌明文。

    返回值:
        64 位小写十六进制哈希，供数据库保存和查询。
    """
    # 1. 高熵随机令牌直接做 SHA-256，数据库不保存明文令牌。
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user_id: int, token_version: int) -> str:
    """为用户主键和令牌版本签发只包含身份标识的 JWT 访问令牌。

    参数:
        user_id: users.id 用户主键。
        token_version: 用户当前 token_version，修改密码后旧版本令牌失效。

    返回值:
        使用认证配置密钥签名的紧凑 JWT 字符串。
    """
    # 1. 读取认证配置中的密钥、算法和过期时间。
    settings = get_settings().auth
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)

    # 2. 令牌保存用户 ID、撤销标识和令牌版本，租户和角色每次请求从数据库读取。
    payload = {
        "sub": str(user_id),
        "jti": uuid4().hex,
        "token_version": token_version,
        "iat": now,
        "exp": expires_at,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
    }

    # 3. 使用配置的允许算法签名并返回 JWT。
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token_claims(token: str) -> AccessTokenClaims:
    """校验 JWT 并解析用户主键、撤销标识、令牌版本和过期时间。

    参数:
        token: Authorization 请求头中的 JWT 字符串。

    返回值:
        包含用户主键、jti、token_version 和过期时间的令牌声明。

    异常:
        InvalidTokenError: 令牌签名、有效期、签发方、受众或声明不合法。
    """
    # 1. 严格校验签名、算法、有效期、签发方和受众，并强制要求关键声明。
    settings = get_settings().auth
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "jti", "token_version", "iat", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("访问令牌无效或已过期") from exc

    # 2. sub 必须是 ASCII 数字字符串，防止伪造异常用户标识。
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isascii() or not subject.isdigit():
        raise InvalidTokenError("访问令牌缺少有效用户标识")

    # 3. 用户主键必须为正整数。
    user_id = int(subject)
    if user_id <= 0:
        raise InvalidTokenError("访问令牌缺少有效用户标识")

    # 4. jti 必须是可写入撤销表的非空字符串，exp 必须是有效时间戳。
    jti = payload.get("jti")
    if not isinstance(jti, str) or not jti or len(jti) > 64:
        raise InvalidTokenError("访问令牌缺少有效标识")
    expires = payload.get("exp")
    if not isinstance(expires, (int, float)) or isinstance(expires, bool):
        raise InvalidTokenError("访问令牌缺少有效过期时间")
    # 5. token_version 必须是非负整数，用于与用户当前版本比对。
    token_version = payload.get("token_version")
    if not isinstance(token_version, int) or isinstance(token_version, bool) or token_version < 0:
        raise InvalidTokenError("访问令牌缺少有效版本")
    return AccessTokenClaims(
        user_id=user_id,
        jti=jti,
        token_version=token_version,
        expires_at=datetime.fromtimestamp(expires, tz=UTC),
    )


def decode_access_token(token: str) -> int:
    """校验 JWT 并解析用户主键。

    参数:
        token: Authorization 请求头中的 JWT 字符串。

    返回值:
        JWT sub 中保存的正整数用户 ID。

    异常:
        InvalidTokenError: 令牌签名、有效期、签发方、受众或声明不合法。
    """
    # 1. 复用完整声明解析，保持旧调用方只读取用户主键的接口不变。
    return decode_access_token_claims(token).user_id
