"""审计日志 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog
from app.modules.audit.schemas import AuditAction


class AuditRepository:
    """封装审计日志写入和分页查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, log: AuditLog) -> None:
        """把审计记录加入当前业务事务。

        参数:
            log: 待写入的 AuditLog 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由业务服务在现有事务提交时一起落库。
        self._session.add(log)

    async def list_logs(
        self,
        *,
        tenant_id: str | None,
        action: AuditAction | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]:
        """按租户和事件筛选分页查询审计日志。

        参数:
            tenant_id: 目标租户筛选；None 表示平台管理员查看全部租户。
            action: 可选的事件名筛选。
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            (当前页审计日志列表, 过滤后的总条数)。
        """
        # 1. 拼接租户和事件条件，总数与列表使用同一组条件。
        conditions = []
        if tenant_id is not None:
            conditions.append(AuditLog.tenant_id == tenant_id)
        if action is not None:
            conditions.append(AuditLog.action == action)

        # 2. 先查询过滤后的总数，空结果不再执行分页查询。
        total_result = await self._session.scalar(
            select(func.count()).select_from(AuditLog).where(*conditions)
        )
        total = int(total_result or 0)
        if total == 0:
            return [], 0

        # 3. 按事件时间和主键倒序稳定分页。
        stmt = (
            select(AuditLog)
            .where(*conditions)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total
