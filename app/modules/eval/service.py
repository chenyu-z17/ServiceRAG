"""离线评测业务：批次创建、查询与启动恢复。"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.schemas import PageResult
from app.modules.eval.dataset import ALL_EVAL_CATEGORIES, load_eval_cases
from app.modules.eval.exceptions import (
    EvalAdminForbiddenError,
    EvalRunConflictError,
    EvalRunNotFoundError,
)
from app.modules.eval.models import EvalRun
from app.modules.eval.repository import EvalRepository
from app.modules.eval.schemas import (
    EvalMetrics,
    EvalRunAccepted,
    EvalRunDetail,
    EvalRunRequest,
    EvalRunSummary,
)

logger = logging.getLogger(__name__)

# 仅平台管理员可以访问评测接口。
PLATFORM_ADMIN_ROLE = "platform_admin"


class EvalService:
    """评测批次 API 业务服务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: EvalRepository | None = None,
    ) -> None:
        self._session = session
        self._repository = repository or EvalRepository(session)

    def _require_platform_admin(self, scope: AccessScope) -> None:
        """校验当前服务端身份是平台管理员。

        参数:
            scope: 服务端构造的当前请求权限范围。

        返回值:
            无返回值。

        异常:
            EvalAdminForbiddenError: 当前角色不是 platform_admin。
        """
        # 1. 角色只取服务端 AccessScope，不接受客户端提交。
        if scope.role != PLATFORM_ADMIN_ROLE:
            raise EvalAdminForbiddenError()

    async def create_run(
        self,
        scope: AccessScope,
        request: EvalRunRequest,
    ) -> EvalRunAccepted:
        """创建 pending 评测批次，等待后台任务执行。

        参数:
            scope: 服务端构造的当前请求权限范围。
            request: 已校验的评测请求。

        返回值:
            评测批次 ID、pending 状态和用例总数。

        异常:
            EvalAdminForbiddenError: 非平台管理员调用。
            EvalRunConflictError: 已有 pending/running 批次。
            EvalDatasetError: 评测数据不可用。
        """
        # 1. 仅平台管理员可发起评测。
        self._require_platform_admin(scope)

        # 2. 读取固定评测集计算实际用例数，空类别按全部 6 类处理。
        cases = load_eval_cases(request.categories)
        effective_categories = request.categories or list(ALL_EVAL_CATEGORIES)
        now = datetime.now(UTC)
        prefix = f"eval_{now.strftime('%Y%m%d')}_"

        # 3. 在事务内检查并发批次并生成当天递增批次号。
        async with self._session.begin():
            if await self._repository.has_active_run():
                raise EvalRunConflictError()
            sequence = await self._repository.count_runs_for_prefix(prefix) + 1
            run = EvalRun(
                run_id=f"{prefix}{sequence:03d}",
                status="pending",
                total_cases=len(cases),
                categories=list(effective_categories),
                k=request.k,
            )
            await self._repository.create_run(run)

        # 4. 记录批次创建事件，不记录评测内容或模型凭据。
        logger.info(
            "评测批次已创建 run_id=%s total_cases=%s categories=%s k=%s operator_tenant_id=%s",
            run.run_id,
            run.total_cases,
            ",".join(run.categories),
            run.k,
            scope.tenant_id,
        )
        return EvalRunAccepted(
            run_id=run.run_id,
            status="pending",
            total_cases=run.total_cases,
        )

    async def list_runs(
        self,
        scope: AccessScope,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[EvalRunSummary]:
        """分页返回评测批次摘要列表。

        参数:
            scope: 服务端构造的当前请求权限范围。
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            统一分页结构的评测批次摘要。

        异常:
            EvalAdminForbiddenError: 非平台管理员调用。
        """
        # 1. 仅平台管理员可查看评测记录。
        self._require_platform_admin(scope)

        # 2. 按创建时间倒序分页查询并转换为响应模型。
        runs, total = await self._repository.list_runs(page=page, page_size=page_size)
        items = [EvalRunSummary.model_validate(run) for run in runs]
        return PageResult[EvalRunSummary](
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )

    async def get_run(self, scope: AccessScope, run_id: str) -> EvalRunDetail:
        """查询单个评测批次详情与汇总指标。

        参数:
            scope: 服务端构造的当前请求权限范围。
            run_id: 评测批次 ID。

        返回值:
            包含状态、时间与指标的批次详情。

        异常:
            EvalAdminForbiddenError: 非平台管理员调用。
            EvalRunNotFoundError: 评测批次不存在。
        """
        # 1. 仅平台管理员可查看评测详情。
        self._require_platform_admin(scope)

        # 2. 查询批次，不存在统一返回 404。
        run = await self._repository.get_run(run_id)
        if run is None:
            raise EvalRunNotFoundError()

        # 3. 未完成批次的 metrics 为空，完成批次按 11 项指标模型校验。
        metrics = EvalMetrics.model_validate(run.metrics) if run.metrics else None
        return EvalRunDetail(
            run_id=run.run_id,
            status=run.status,
            total_cases=run.total_cases,
            metrics=metrics,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )

    async def recover_interrupted_runs(self) -> int:
        """服务启动时把遗留 pending/running 批次标记为 failed。

        参数:
            无。

        返回值:
            被标记失败的批次数。
        """
        # 1. 单进程服务启动时遗留活动批次已不可能执行，统一标记失败避免阻塞新任务。
        async with self._session.begin():
            count = await self._repository.recover_interrupted_runs(datetime.now(UTC))
        if count:
            logger.warning("已恢复中断评测批次 count=%s", count)
        return count
