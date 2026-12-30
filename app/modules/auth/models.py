"""租户与用户 PostgreSQL ORM 模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class Tenant(Base):
    """租户表 tenants：保存租户可用产品形态和启用状态。"""

    __tablename__ = "tenants"

    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户唯一标识
    display_name: Mapped[str] = mapped_column(Text, nullable=False)  # 租户展示名称
    editions: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")  # 租户状态
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(Base):
    """用户表 users：保存登录凭据、所属租户和租户内角色。"""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="users_username_key"),
        UniqueConstraint("email", name="users_email_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)  # 用户主键
    tenant_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tenants.tenant_id", ondelete="RESTRICT"), nullable=False
    )
    username: Mapped[str] = mapped_column(String(80), nullable=False)  # 登录用户名（小写）
    email: Mapped[str] = mapped_column(String(254), nullable=False)  # 登录邮箱（小写）
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)  # Argon2 密码哈希
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )  # JWT 令牌版本，修改密码后递增使旧令牌失效
    display_name: Mapped[str | None] = mapped_column(String(100))  # 展示名称
    avatar_key: Mapped[str | None] = mapped_column(String(255))  # 自定义头像存储 key，未设置为 None
    role: Mapped[str] = mapped_column(
        Text, nullable=False, default="customer"
    )  # 用户角色：customer / agent / admin / platform_admin
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active")  # 用户状态
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ActivationToken(Base):
    """一次性激活令牌表 activation_tokens：只保存令牌哈希、过期时间和使用时间。"""

    __tablename__ = "activation_tokens"
    __table_args__ = (
        Index("idx_activation_tokens_user_id", "user_id"),
        Index("idx_activation_tokens_expires_at", "expires_at"),
    )

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)  # 激活令牌的 SHA-256 哈希
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RevokedToken(Base):
    """已撤销访问令牌表 revoked_tokens：按 jti 记录黑名单直到令牌过期。"""

    __tablename__ = "revoked_tokens"
    __table_args__ = (Index("idx_revoked_tokens_expires_at", "expires_at"),)

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)  # 令牌唯一标识
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
