"""审计日志 PostgreSQL ORM 模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class AuditLog(Base):
    """审计日志表 audit_logs：只追加记录租户与成员管理变更。"""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_logs_tenant_created", "tenant_id", "created_at", "id"),
        Index("idx_audit_logs_created", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 被操作的目标租户
    actor_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # 操作人主键
    actor_username: Mapped[str] = mapped_column(String(80), nullable=False)  # 操作人用户名快照
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)  # 操作人角色快照
    action: Mapped[str] = mapped_column(String(64), nullable=False)  # 事件名，例如 tenant.created
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)  # 操作对象类型
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 操作对象 ID
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
