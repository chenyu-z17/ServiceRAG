"""回答反馈业务：校验 trace 归属并写入反馈记录。"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.modules.feedback.exceptions import FeedbackSubmitError, FeedbackTargetNotFoundError
from app.modules.feedback.repository import FeedbackRepository
from app.modules.feedback.schemas import FeedbackRequest, FeedbackResponse
from app.observability.tracing import record_feedback_score

logger = logging.getLogger(__name__)


class FeedbackService:
    """回答反馈业务服务。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: FeedbackRepository | None = None,
    ) -> None:
        # 1. 保存请求级事务会话并创建默认仓储。
        self._session = session
        self._repository = repository or FeedbackRepository(session)

    async def submit(
        self,
        scope: AccessScope,
        user_id: int,
        request: FeedbackRequest,
    ) -> FeedbackResponse:
        """校验 trace 归属并保存当前用户的回答反馈。

        参数:
            scope: 服务端登录态权限范围。
            user_id: 当前登录用户主键。
            request: 已校验的反馈请求。

        返回值:
            包含 feedback_id、trace_id 和创建时间的响应数据。

        异常:
            FeedbackTargetNotFoundError: trace_id 不存在或不属于当前用户。
            FeedbackSubmitError: 反馈写入数据库失败。
        """
        # 1. 只允许对当前租户当前用户产生的问答 trace 提交反馈。
        trace = await self._repository.get_trace_by_owner(
            trace_id=request.trace_id,
            tenant_id=scope.tenant_id,
            user_id=user_id,
        )
        if trace is None:
            logger.warning(
                "反馈目标不存在或无权访问 trace_id=%s tenant_id=%s user_id=%s",
                request.trace_id,
                scope.tenant_id,
                user_id,
            )
            raise FeedbackTargetNotFoundError()

        # 2. 写入反馈并提交事务，失败时回滚且不记录补充说明内容。
        try:
            feedback = await self._repository.create(
                trace_id=request.trace_id,
                tenant_id=scope.tenant_id,
                user_id=user_id,
                rating=request.rating,
                reason=request.reason,
                comment=request.comment,
            )
            await self._session.commit()
        except Exception as exc:
            await self._session.rollback()
            logger.error(
                "反馈写入失败 trace_id=%s tenant_id=%s user_id=%s error_type=%s",
                request.trace_id,
                scope.tenant_id,
                user_id,
                type(exc).__name__,
            )
            raise FeedbackSubmitError() from exc

        # 3. 只记录业务标识和评价，不记录 comment，避免补充说明进入日志。
        logger.info(
            "反馈已提交 feedback_id=%s trace_id=%s tenant_id=%s user_id=%s rating=%s",
            feedback.feedback_id,
            feedback.trace_id,
            scope.tenant_id,
            user_id,
            feedback.rating,
        )
        # 4. 反馈写入成功后同步写入 Langfuse trace 分数，失败不影响反馈接口返回。
        record_feedback_score(request.trace_id, request.rating, request.reason)
        return FeedbackResponse.model_validate(feedback)
