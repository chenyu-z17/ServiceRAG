"""回答反馈 PostgreSQL ORM 模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.database import Base


class Feedback(Base):
    """回答反馈表 feedback：按 trace_id 关联问答轮次。"""

    __tablename__ = "feedback"
    __table_args__ = (
        Index("idx_feedback_trace_id", "trace_id"),
        Index("idx_feedback_owner_created", "tenant_id", "user_id", "created_at"),
    )

    feedback_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    trace_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("chat_traces.trace_id", ondelete="RESTRICT"), nullable=False
    )
    tenant_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tenants.tenant_id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[str] = mapped_column(String(8), nullable=False)  # up / down
    reason: Mapped[str | None] = mapped_column(String(32))  # 反馈原因枚举，可选
    comment: Mapped[str | None] = mapped_column(Text)  # 补充说明，可选
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
