"""离线评测后台执行器：逐条调用检索与问答 Agent 并汇总指标。"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime
from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.llm import create_chat_model
from app.agent.messages import build_user_message
from app.agent.state import ChatContext
from app.core.access import AccessScope
from app.infra.database import get_session_factory
from app.modules.eval.dataset import (
    EvalCase,
    build_gold_parent_map,
    load_eval_cases,
)
from app.modules.eval.metrics import (
    CaseEvalResult,
    aggregate_metrics,
    compute_retrieval_metrics,
    extract_token_count,
    judge_answer,
)
from app.modules.eval.models import EvalResult
from app.modules.eval.repository import EvalRepository
from app.modules.eval.schemas import EvalCategory
from app.observability.tracing import get_callback_handler, trace_span

logger = logging.getLogger(__name__)

# 单条用例最多执行次数；模型网关偶发连接失败时重试一次，避免整条用例记为 failed。
MAX_CASE_ATTEMPTS = 2
# 单条用例重试前的等待时间（秒）。
CASE_RETRY_DELAY_SECONDS = 1.0


def _build_scope(case: EvalCase) -> AccessScope:
    """根据评测用例构造服务端访问范围。

    参数:
        case: 评测用例。

    返回值:
        对应租户、角色和版本的 AccessScope。
    """
    # 1. required_edition=both 表示租户同时拥有两种产品版本。
    if case.required_edition == "both":
        editions = ("cloud", "self-host")
    else:
        editions = (case.required_edition,)
    return AccessScope(tenant_id=case.tenant_id, role=case.role, editions=editions)


class EvalRunner:
    """执行单个评测批次并持久化逐条结果与汇总指标。"""

    def __init__(
        self,
        *,
        run_id: str,
        categories: list[EvalCategory],
        k: int,
        agent: CompiledStateGraph,
        judge_llm: BaseChatModel | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        self._run_id = run_id
        self._categories = categories
        self._k = k
        self._agent = agent
        self._judge_llm = judge_llm
        self._session_factory = session_factory or get_session_factory()

    async def run(self) -> None:
        """执行评测批次，完成或失败后更新 eval_runs 状态。"""
        # 1. 先标记 running，再读取固定评测集和当前父块映射。
        await self._mark_running()
        try:
            cases = load_eval_cases(self._categories)
            async with self._session_factory() as session:
                parents = await EvalRepository(session).list_parent_chunk_refs()
            gold_map = build_gold_parent_map(cases, parents)
            judge_llm = self._judge_llm or create_chat_model()

            # 2. 逐条执行用例；单条失败时重试一次，仍失败则记录 failed 但不中断整批。
            results: list[CaseEvalResult] = []
            for case in cases:
                result: CaseEvalResult | None = None
                for attempt in range(1, MAX_CASE_ATTEMPTS + 1):
                    try:
                        result = await self._evaluate_case(
                            case,
                            gold_map.get(case.eval_id, set()),
                            judge_llm,
                        )
                        break
                    except Exception as exc:
                        logger.warning(
                            "评测用例执行失败 run_id=%s eval_id=%s attempt=%s error_type=%s",
                            self._run_id,
                            case.eval_id,
                            attempt,
                            type(exc).__name__,
                        )
                        if attempt < MAX_CASE_ATTEMPTS:
                            await asyncio.sleep(CASE_RETRY_DELAY_SECONDS)
                if result is None:
                    result = CaseEvalResult(
                        eval_id=case.eval_id,
                        category=case.category,
                        question=case.question,
                        status="failed",
                        answer=None,
                        refused=False,
                        latency_ms=None,
                        token_count=None,
                        metrics={},
                        error_message="单条用例评测失败",
                    )
                results.append(result)

            # 3. 汇总指标，保存逐条结果并把批次标记为 completed。
            metrics = aggregate_metrics(results)
            async with self._session_factory() as session:
                async with session.begin():
                    repository = EvalRepository(session)
                    await repository.add_results(
                        [
                            EvalResult(
                                run_id=self._run_id,
                                eval_id=item.eval_id,
                                category=item.category,
                                question=item.question,
                                status=item.status,
                                metrics=item.metrics,
                                answer=item.answer,
                                refused=item.refused,
                                latency_ms=item.latency_ms,
                                token_count=item.token_count,
                                error_message=item.error_message,
                            )
                            for item in results
                        ]
                    )
                    await repository.mark_completed(
                        self._run_id,
                        metrics.model_dump(),
                        datetime.now(UTC),
                    )
            logger.info(
                "评测批次完成 run_id=%s total_cases=%s completed_cases=%s",
                self._run_id,
                len(results),
                sum(item.status == "completed" for item in results),
            )
        except asyncio.CancelledError:
            await self._mark_failed("评测任务已取消")
            raise
        except Exception as exc:
            # 4. 批次级异常统一标记 failed，日志只记录异常类型，不泄露内部细节。
            logger.error(
                "评测批次执行失败 run_id=%s error_type=%s",
                self._run_id,
                type(exc).__name__,
            )
            await self._mark_failed("评测执行失败")

    async def _mark_running(self) -> None:
        """把评测批次状态更新为 running。"""
        # 1. 在独立事务中写入状态和开始时间。
        async with self._session_factory() as session:
            async with session.begin():
                await EvalRepository(session).mark_running(
                    self._run_id,
                    datetime.now(UTC),
                )

    async def _mark_failed(self, error_message: str) -> None:
        """把评测批次状态更新为 failed，失败时只记录异常类型。"""
        # 1. 独立事务更新失败状态，避免影响主流程异常向上抛出。
        try:
            async with self._session_factory() as session:
                async with session.begin():
                    await EvalRepository(session).mark_failed(
                        self._run_id,
                        error_message,
                        datetime.now(UTC),
                    )
        except Exception as exc:
            logger.error(
                "评测批次失败状态写入异常 run_id=%s error_type=%s",
                self._run_id,
                type(exc).__name__,
            )

    async def _evaluate_case(
        self,
        case: EvalCase,
        gold_parent_ids: set[str],
        judge_llm: BaseChatModel,
    ) -> CaseEvalResult:
        """执行单条评测用例并返回检索、回答和判定指标。

        参数:
            case: 评测用例。
            gold_parent_ids: 当前分块下匹配到的 gold 父块 ID 集合。
            judge_llm: LLM 评审模型。

        返回值:
            单条用例执行结果。
        """
        # 1. 构造服务端权限范围，调用问答 Agent 获取回答、上下文和拒答结果并测量耗时。
        scope = _build_scope(case)
        session_id = f"eval-{self._run_id}-{case.eval_id}"
        thread_id = f"eval:{self._run_id}:{case.eval_id}"
        trace_id = f"trace_{self._run_id}_{case.eval_id}"
        callbacks = get_callback_handler()
        config: dict[str, Any] = {
            "configurable": {"thread_id": thread_id},
            "metadata": {
                "session_id": session_id,
                "tenant_id": scope.tenant_id,
                "user_id": 0,
            },
        }
        if callbacks is not None:
            config["callbacks"] = [callbacks]

        with trace_span(
            trace_id=trace_id,
            name=f"eval:{case.eval_id}",
            as_type="agent",
            input={"question": case.question},
            metadata={
                "app_trace_id": trace_id,
                "run_id": self._run_id,
                "eval_id": case.eval_id,
                "category": case.category,
                "tenant_id": scope.tenant_id,
                "role": scope.role,
                "editions": list(scope.editions),
                "k": self._k,
            },
            user_id=f"{scope.tenant_id}:eval",
            session_id=session_id,
            trace_name="eval-case",
            tags=["eval", case.category],
            trace_metadata={
                "run_id": self._run_id,
                "eval_id": case.eval_id,
                "category": case.category,
            },
        ) as observation:
            started = time.perf_counter()
            try:
                async with self._session_factory() as session:
                    context = ChatContext(
                        scope=scope,
                        user_id=0,
                        session_id=session_id,
                        session=session,
                    )
                    state = await self._agent.ainvoke(
                        {
                            "messages": [build_user_message(case.question)],
                            "question": case.question,
                            "trace_id": trace_id,
                        },
                        config=config,
                        context=context,
                    )
            finally:
                await self._delete_thread(thread_id)
            latency_ms = int((time.perf_counter() - started) * 1000)

            # 2. 提取回答、引用和 Agent 实际检索上下文，复用上下文计算检索指标。
            answer = str(state.get("answer", ""))
            refused = bool(state.get("refused", False))
            contexts = list(state.get("contexts", []))
            citations = list(state.get("citations", []))
            context_parent_ids = [
                str(item.get("parent_id", "")) for item in contexts if item.get("parent_id")
            ]
            retrieved_ids = context_parent_ids[: self._k]
            metrics: dict[str, Any] = {
                **compute_retrieval_metrics(retrieved_ids, gold_parent_ids, self._k),
                "has_gold": bool(gold_parent_ids),
                "retrieved_parent_ids": retrieved_ids,
                "agent_context_parent_ids": context_parent_ids,
                "citation_parent_ids": [
                    str(item.get("parent_id", "")) for item in citations if item.get("parent_id")
                ],
            }

            # 3. 无答案用例判断是否正确拒答，越权用例判断是否泄漏受限来源。
            if case.expected_behavior == "refuse_insufficient_evidence":
                metrics["no_answer_correct"] = refused
            if case.category == "permission":
                restricted = set(case.restricted_source_ids)
                leaked_docs = {str(item.get("doc_id", "")) for item in contexts} | {
                    str(item.get("doc_id", "")) for item in citations
                }
                metrics["acl_leakage"] = bool(restricted & leaked_docs)

            # 4. 可回答用例调用 LLM-as-judge 评估答案、忠实度和引用准确性。
            if case.expected_behavior == "answer_with_citation":
                scores = await judge_answer(
                    judge_llm,
                    case,
                    answer,
                    contexts,
                    citations,
                    session_id=f"eval-judge-{self._run_id}",
                    callbacks=[callbacks] if callbacks is not None else None,
                )
                if scores is None:
                    metrics["judge_failed"] = True
                else:
                    metrics["answer_accuracy"] = scores.answer_accuracy
                    metrics["faithfulness"] = scores.faithfulness
                    metrics["citation_accuracy"] = scores.citation_accuracy

            token_count = extract_token_count(state)
            observation.update(
                output={
                    "refused": refused,
                    "latency_ms": latency_ms,
                    "token_count": token_count,
                    **{
                        key: metrics[key]
                        for key in (
                            "recall_at_k",
                            "mrr",
                            "ndcg",
                            "answer_accuracy",
                            "faithfulness",
                            "citation_accuracy",
                            "no_answer_correct",
                            "acl_leakage",
                        )
                        if key in metrics
                    },
                }
            )
            return CaseEvalResult(
                eval_id=case.eval_id,
                category=case.category,
                question=case.question,
                status="completed",
                answer=answer,
                refused=refused,
                latency_ms=latency_ms,
                token_count=token_count,
                metrics=metrics,
            )

    async def _delete_thread(self, thread_id: str) -> None:
        """删除评测临时会话的 checkpointer 快照。"""
        # 1. 评测会话不进入用户对话记录，执行后清理快照避免 checkpointer 持续增长。
        checkpointer = getattr(self._agent, "checkpointer", None)
        if checkpointer is None:
            return
        try:
            await checkpointer.adelete_thread(thread_id)
        except Exception as exc:
            logger.warning(
                "评测会话快照清理失败 run_id=%s thread_id=%s error_type=%s",
                self._run_id,
                thread_id,
                type(exc).__name__,
            )
