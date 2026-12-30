"""回答反馈 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import ChatTrace
from app.modules.feedback.models import Feedback


class FeedbackRepository:
    """封装 trace 归属查询和反馈写入。"""

    def __init__(self, session: AsyncSession) -> None:
        # 1. 保存请求级事务会话，供查询和写入复用。
        self._session = session

    async def get_trace_by_owner(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        user_id: int,
    ) -> ChatTrace | None:
        """按 trace_id、租户和用户查询问答 trace 归属记录。

        参数:
            trace_id: 客户端提交的问答 trace_id。
            tenant_id: 当前登录租户 ID。
            user_id: 当前登录用户主键。

        返回值:
            匹配当前用户的 ChatTrace；不存在或属于他人时返回 None。
        """
        # 1. 同时限制租户和用户，避免把其他用户或其他租户的 trace 当成有效目标。
        stmt = select(ChatTrace).where(
            ChatTrace.trace_id == trace_id,
            ChatTrace.tenant_id == tenant_id,
            ChatTrace.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        user_id: int,
        rating: str,
        reason: str | None,
        comment: str | None,
    ) -> Feedback:
        """创建一条反馈记录并刷新主键与服务端默认时间。

        参数:
            trace_id: 反馈对应的问答 trace_id。
            tenant_id: 提交反馈的租户 ID。
            user_id: 提交反馈的用户主键。
            rating: 评价 up / down。
            reason: 可选反馈原因。
            comment: 可选补充说明。

        返回值:
            已写入当前事务并完成 flush 的 Feedback 对象。
        """
        # 1. 写入反馈记录并通过 flush 获取自增主键和服务端创建时间。
        feedback = Feedback(
            trace_id=trace_id,
            tenant_id=tenant_id,
            user_id=user_id,
            rating=rating,
            reason=reason,
            comment=comment,
        )
        self._session.add(feedback)
        await self._session.flush()
        await self._session.refresh(feedback)
        return feedback
