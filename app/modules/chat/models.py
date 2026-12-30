"""问答会话元数据 PostgreSQL ORM 模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class ChatSession(Base):
    """对话记录摘要表 chat_sessions：只保存会话侧边栏需要的元数据。"""

    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index("idx_chat_sessions_owner_updated", "tenant_id", "user_id", "updated_at"),
    )

    # 会话 ID，与 POST /api/v1/chat 返回的 session_id 一致
    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tenants.tenant_id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)  # 由首轮问题生成的会话标题
    # 会话内用户与助手消息总数
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ChatTrace(Base):
    """问答追踪归属表 chat_traces：记录每轮问答 trace_id 的租户和用户归属。"""

    __tablename__ = "chat_traces"
    __table_args__ = (Index("idx_chat_traces_owner_created", "tenant_id", "user_id", "created_at"),)

    # 问答响应返回的 trace_id
    trace_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tenants.tenant_id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # 所属会话 ID；不设外键，删除会话后仍保留供反馈审计使用
    session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
