"""问答会话元数据的 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import ChatSession, ChatTrace


class ChatSessionRepository:
    """封装会话摘要的写入和按用户分页查询。"""

    def __init__(self, session: AsyncSession) -> None:
        # 1. 保存会话，后续查询和写入复用同一个请求级事务。
        self._session = session

    async def upsert(
        self,
        *,
        session_id: str,
        tenant_id: str,
        user_id: int,
        title: str,
        message_count: int,
    ) -> None:
        """写入或更新会话摘要，冲突时保留原标题和创建时间。

        参数:
            session_id: 会话 ID。
            tenant_id: 所属租户 ID。
            user_id: 所属用户主键。
            title: 由首轮问题生成的标题。
            message_count: 当前会话的用户与助手消息总数。

        返回值:
            无返回值。
        """
        # 1. 使用 PostgreSQL ON CONFLICT 按 session_id 原子写入或更新元数据。
        stmt = insert(ChatSession).values(
            session_id=session_id,
            tenant_id=tenant_id,
            user_id=user_id,
            title=title,
            message_count=message_count,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[ChatSession.session_id],
            set_={
                "message_count": stmt.excluded.message_count,
                "updated_at": func.now(),
            },
        )
        await self._session.execute(stmt)

    async def upsert_trace(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        user_id: int,
        session_id: str,
    ) -> None:
        """写入问答 trace 归属记录，重复 trace_id 时保留原记录。

        参数:
            trace_id: 本轮问答追踪 ID。
            tenant_id: 所属租户 ID。
            user_id: 所属用户主键。
            session_id: 所属会话 ID。

        返回值:
            无返回值。
        """
        # 1. 使用 ON CONFLICT DO NOTHING 保证重复写入不报错。
        stmt = (
            insert(ChatTrace)
            .values(
                trace_id=trace_id,
                tenant_id=tenant_id,
                user_id=user_id,
                session_id=session_id,
            )
            .on_conflict_do_nothing(index_elements=[ChatTrace.trace_id])
        )
        await self._session.execute(stmt)

    async def get_by_owner(
        self,
        *,
        session_id: str,
        tenant_id: str,
        user_id: int,
    ) -> ChatSession | None:
        """按会话 ID 查询当前租户当前用户的会话摘要。

        参数:
            session_id: 会话 ID。
            tenant_id: 当前租户 ID。
            user_id: 当前用户主键。

        返回值:
            会话摘要 ORM 对象；不存在或不属于当前用户时返回 None。
        """
        # 1. 同时限制会话 ID、租户和用户，避免读取其他用户的会话摘要。
        stmt = select(ChatSession).where(
            ChatSession.session_id == session_id,
            ChatSession.tenant_id == tenant_id,
            ChatSession.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_by_owner(
        self,
        *,
        session_id: str,
        tenant_id: str,
        user_id: int,
    ) -> None:
        """按会话 ID 删除当前租户当前用户的会话摘要。

        参数:
            session_id: 会话 ID。
            tenant_id: 当前租户 ID。
            user_id: 当前用户主键。

        返回值:
            无返回值。
        """
        # 1. 删除条件同时限制会话 ID、租户和用户，避免误删其他用户的会话。
        stmt = delete(ChatSession).where(
            ChatSession.session_id == session_id,
            ChatSession.tenant_id == tenant_id,
            ChatSession.user_id == user_id,
        )
        await self._session.execute(stmt)

    async def list_by_owner(
        self,
        *,
        tenant_id: str,
        user_id: int,
        page: int,
        page_size: int,
    ) -> tuple[int, list[ChatSession]]:
        """按租户和用户分页查询会话摘要，按更新时间倒序排列。

        参数:
            tenant_id: 当前租户 ID。
            user_id: 当前用户主键。
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            (会话总数, 当前页会话列表) 二元组。
        """
        # 1. 只统计和查询当前租户当前用户自己的会话。
        owner_filter = (
            ChatSession.tenant_id == tenant_id,
            ChatSession.user_id == user_id,
        )
        count_stmt = select(func.count()).select_from(ChatSession).where(*owner_filter)
        count_result = await self._session.execute(count_stmt)
        total = int(count_result.scalar_one())

        # 2. 按更新时间和会话 ID 倒序分页，保证最新会话在前且顺序稳定。
        list_stmt = (
            select(ChatSession)
            .where(*owner_filter)
            .order_by(ChatSession.updated_at.desc(), ChatSession.session_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        list_result = await self._session.execute(list_stmt)
        return total, list(list_result.scalars().all())
