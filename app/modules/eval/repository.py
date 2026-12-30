"""离线评测 PostgreSQL 数据访问。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.eval.dataset import ParentChunkRef
from app.modules.eval.models import EvalResult, EvalRun
from app.rag.models import ParentChunk


class EvalRepository:
    """封装评测批次、逐条结果和 gold 父块查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def has_active_run(self) -> bool:
        """判断是否存在待执行或执行中的评测批次。

        参数:
            无。

        返回值:
            存在 pending/running 批次返回 True。
        """
        # 1. 只查主键列，存在任意活动批次即可阻止新任务。
        stmt = select(EvalRun.run_id).where(EvalRun.status.in_(("pending", "running"))).limit(1)
        return await self._session.scalar(stmt) is not None

    async def count_runs_for_prefix(self, prefix: str) -> int:
        """统计指定日期前缀的评测批次数量。

        参数:
            prefix: 批次 ID 前缀，例如 eval_20261229_。

        返回值:
            已有批次数量。
        """
        # 1. 使用 startswith 并转义通配符，避免前缀中的下划线被当成 LIKE 通配符。
        stmt = (
            select(func.count())
            .select_from(EvalRun)
            .where(EvalRun.run_id.startswith(prefix, autoescape=True))
        )
        return int(await self._session.scalar(stmt) or 0)

    async def create_run(self, run: EvalRun) -> EvalRun:
        """写入评测批次并刷新服务端默认时间。

        参数:
            run: 待写入的 EvalRun 对象。

        返回值:
            已 flush 并刷新后的 EvalRun。
        """
        # 1. 加入会话后 flush，由服务层统一提交事务。
        self._session.add(run)
        await self._session.flush()
        await self._session.refresh(run)
        return run

    async def list_runs(
        self,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[EvalRun], int]:
        """按创建时间倒序分页查询评测批次。

        参数:
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            (当前页批次列表, 总条数)。
        """
        # 1. 先查询总数，空结果不再执行分页查询。
        total = int(await self._session.scalar(select(func.count()).select_from(EvalRun)) or 0)
        if total == 0:
            return [], 0
        # 2. 按创建时间倒序、批次 ID 倒序稳定分页。
        stmt = (
            select(EvalRun)
            .order_by(EvalRun.created_at.desc(), EvalRun.run_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total

    async def get_run(self, run_id: str) -> EvalRun | None:
        """按批次 ID 查询评测批次。

        参数:
            run_id: 评测批次 ID。

        返回值:
            评测批次 ORM 对象；不存在时返回 None。
        """
        # 1. 直接按主键查询。
        return await self._session.get(EvalRun, run_id)

    async def mark_running(self, run_id: str, started_at: datetime) -> None:
        """把评测批次标记为 running。

        参数:
            run_id: 评测批次 ID。
            started_at: 开始执行时间。

        返回值:
            无返回值。
        """
        # 1. 更新状态和开始时间，由调用方提交事务。
        await self._session.execute(
            update(EvalRun)
            .where(EvalRun.run_id == run_id)
            .values(status="running", started_at=started_at, error_message=None)
        )

    async def mark_completed(
        self,
        run_id: str,
        metrics: dict[str, Any],
        finished_at: datetime,
    ) -> None:
        """把评测批次标记为 completed 并写入汇总指标。

        参数:
            run_id: 评测批次 ID。
            metrics: 11 项汇总指标字典。
            finished_at: 结束时间。

        返回值:
            无返回值。
        """
        # 1. 更新状态、指标和结束时间，由调用方提交事务。
        await self._session.execute(
            update(EvalRun)
            .where(EvalRun.run_id == run_id)
            .values(status="completed", metrics=metrics, finished_at=finished_at)
        )

    async def mark_failed(
        self,
        run_id: str,
        error_message: str,
        finished_at: datetime,
    ) -> None:
        """把评测批次标记为 failed 并记录脱敏错误摘要。

        参数:
            run_id: 评测批次 ID。
            error_message: 脱敏错误摘要。
            finished_at: 结束时间。

        返回值:
            无返回值。
        """
        # 1. 更新状态、错误摘要和结束时间，由调用方提交事务。
        await self._session.execute(
            update(EvalRun)
            .where(EvalRun.run_id == run_id)
            .values(status="failed", error_message=error_message, finished_at=finished_at)
        )

    async def add_results(self, results: list[EvalResult]) -> None:
        """批量写入逐条评测结果。

        参数:
            results: 待写入的 EvalResult 列表。

        返回值:
            无返回值。
        """
        # 1. 没有结果时直接返回，避免空批量操作。
        if not results:
            return
        self._session.add_all(results)
        await self._session.flush()

    async def list_parent_chunk_refs(self) -> list[ParentChunkRef]:
        """读取全部父块摘要，用于重建评测 gold 映射。

        参数:
            无。

        返回值:
            ParentChunkRef 列表。
        """
        # 1. 只查询映射需要的列，避免加载完整 ORM 对象。
        stmt = select(
            ParentChunk.parent_id,
            ParentChunk.doc_id,
            ParentChunk.heading_path,
            ParentChunk.title,
            ParentChunk.content,
        )
        result = await self._session.execute(stmt)
        return [
            ParentChunkRef(
                parent_id=str(row[0]),
                doc_id=str(row[1]),
                heading_path=tuple(str(part) for part in (row[2] or [])),
                title=str(row[3] or ""),
                content=str(row[4] or ""),
            )
            for row in result.all()
        ]

    async def recover_interrupted_runs(self, now: datetime) -> int:
        """把服务重启前遗留的 pending/running 批次标记为 failed。

        参数:
            now: 当前 UTC 时间。

        返回值:
            被标记失败的批次数。
        """
        # 1. 单进程服务启动时，遗留活动批次不可能仍在执行，统一标记失败避免阻塞新任务。
        result = await self._session.execute(
            update(EvalRun)
            .where(EvalRun.status.in_(("pending", "running")))
            .values(
                status="failed",
                error_message="服务重启导致评测中断",
                finished_at=now,
            )
        )
        return int(result.rowcount or 0)
