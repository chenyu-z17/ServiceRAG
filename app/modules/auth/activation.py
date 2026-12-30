"""一次性激活令牌构造辅助。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.security import generate_activation_token, hash_activation_token
from app.modules.auth.models import ActivationToken
from app.modules.auth.schemas import ActivationInfo

# 成员激活令牌默认有效期 24 小时。
ACTIVATION_TOKEN_TTL_MINUTES = 1440


def build_activation_token(
    user_id: int,
    ttl_minutes: int = ACTIVATION_TOKEN_TTL_MINUTES,
) -> tuple[ActivationToken, ActivationInfo]:
    """生成一次性激活令牌记录和响应信息。

    参数:
        user_id: 激活令牌所属用户主键。
        ttl_minutes: 令牌有效期（分钟）。

    返回值:
        (待写入数据库的 ActivationToken, 返回给客户端的一次性 ActivationInfo)。
    """
    # 1. 明文令牌只放在响应中，数据库记录只保存 SHA-256 哈希和过期时间。
    token = generate_activation_token()
    expires_at = datetime.now(UTC) + timedelta(minutes=ttl_minutes)
    record = ActivationToken(
        token_hash=hash_activation_token(token),
        user_id=user_id,
        expires_at=expires_at,
    )
    return record, ActivationInfo(activation_token=token, expires_at=expires_at)
