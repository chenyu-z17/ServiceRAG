"""离线评测指标计算与 LLM-as-judge 判定。"""

from __future__ import annotations

import json
import logging
import math
import re
from dataclasses import dataclass
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import bind_session_llm
from app.modules.eval.dataset import EvalCase
from app.modules.eval.schemas import EvalMetrics

logger = logging.getLogger(__name__)

# 评测用例的答案与忠实度判定提示词。
JUDGE_SYSTEM_PROMPT = """你是 ServiceRAG 离线评测的评审员。
请根据问题、参考答案、模型回答、检索证据和引用列表，给出三个 0~1 之间的分数：
- answer_accuracy：模型回答与参考答案的事实一致程度；
- faithfulness：模型回答是否只由检索证据支撑，没有编造证据外信息；
- citation_accuracy：回答中的引用编号是否准确对应支撑该结论的证据。
只输出一个 JSON 对象，不要输出解释或 Markdown 代码块：
{"answer_accuracy": 0.0, "faithfulness": 0.0, "citation_accuracy": 0.0}"""


@dataclass(frozen=True, slots=True)
class JudgeScores:
    """LLM 评审返回的三项质量分数。"""

    answer_accuracy: float
    faithfulness: float
    citation_accuracy: float


@dataclass(slots=True)
class CaseEvalResult:
    """单条评测用例的执行结果。"""

    eval_id: str
    category: str
    question: str
    status: str
    answer: str | None
    refused: bool
    latency_ms: int | None
    token_count: int | None
    metrics: dict[str, Any]
    error_message: str | None = None


def compute_retrieval_metrics(
    retrieved_parent_ids: list[str],
    gold_parent_ids: set[str],
    k: int,
) -> dict[str, float]:
    """计算单条用例的 Recall@K、MRR 和 nDCG@K。

    参数:
        retrieved_parent_ids: 按相关性排序的检索父块 ID。
        gold_parent_ids: 当前分块下匹配到的 gold 父块 ID 集合。
        k: 评测返回条数。

    返回值:
        包含 recall_at_k、mrr、ndcg 的字典。
    """
    # 1. 没有 gold 证据或检索结果为空时三项指标均为 0。
    if not gold_parent_ids or not retrieved_parent_ids or k <= 0:
        return {"recall_at_k": 0.0, "mrr": 0.0, "ndcg": 0.0}

    # 2. 只看前 K 个结果，按是否命中 gold 计算召回、首个命中排名和 DCG。
    top_ids = retrieved_parent_ids[:k]
    hits = [1 if parent_id in gold_parent_ids else 0 for parent_id in top_ids]
    recall = sum(hits) / len(gold_parent_ids)
    mrr = 0.0
    for index, hit in enumerate(hits, start=1):
        if hit:
            mrr = 1.0 / index
            break

    dcg = sum(1.0 / math.log2(index + 1) for index, hit in enumerate(hits, start=1) if hit)
    ideal_hits = min(len(gold_parent_ids), k)
    idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    ndcg = dcg / idcg if idcg else 0.0
    return {
        "recall_at_k": round(recall, 4),
        "mrr": round(mrr, 4),
        "ndcg": round(ndcg, 4),
    }


def _clamp_score(value: object) -> float | None:
    """把评审分数限制到 0~1。"""
    # 1. 只接受数字，缺失或非法时返回 None。
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return max(0.0, min(1.0, float(value)))


def parse_judge_scores(text: str) -> JudgeScores | None:
    """从模型输出中解析三项评审分数。

    参数:
        text: 评审模型返回的文本。

    返回值:
        解析成功返回 JudgeScores；格式非法返回 None。
    """
    # 1. 提取文本中的 JSON 对象，兼容模型在 JSON 外附加少量说明。
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match is None:
        return None
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None

    # 2. 三个字段都必须存在且为数字，分数统一裁剪到 0~1。
    answer_accuracy = _clamp_score(payload.get("answer_accuracy"))
    faithfulness = _clamp_score(payload.get("faithfulness"))
    citation_accuracy = _clamp_score(payload.get("citation_accuracy"))
    if answer_accuracy is None or faithfulness is None or citation_accuracy is None:
        return None
    return JudgeScores(
        answer_accuracy=answer_accuracy,
        faithfulness=faithfulness,
        citation_accuracy=citation_accuracy,
    )


def build_judge_prompt(
    case: EvalCase,
    answer: str,
    contexts: list[dict[str, Any]],
    citations: list[dict[str, Any]],
) -> str:
    """构造单条用例的 LLM 评审输入。

    参数:
        case: 评测用例。
        answer: 模型回答文本。
        contexts: 本轮检索上下文列表。
        citations: 本轮回答引用列表。

    返回值:
        供评审模型读取的完整提示文本。
    """
    # 1. 格式化检索证据，单条保留前 2000 字符，覆盖父块末尾的答案同时控制提示词长度。
    evidence_lines: list[str] = []
    for index, context in enumerate(contexts, start=1):
        content = str(context.get("content", ""))[:2000]
        evidence_lines.append(
            f"[{index}] doc_id={context.get('doc_id', '')} "
            f"parent_id={context.get('parent_id', '')} "
            f"title={context.get('title', '')}\n{content}"
        )
    evidence_text = "\n\n".join(evidence_lines) or "（无检索证据）"

    # 2. 格式化引用列表，并拼接问题、参考答案和模型回答。
    citation_lines = [
        f"[{item.get('index', index)}] doc_id={item.get('doc_id', '')} "
        f"parent_id={item.get('parent_id', '')} title={item.get('title', '')}"
        for index, item in enumerate(citations, start=1)
    ]
    citation_text = "\n".join(citation_lines) or "（无引用）"
    return (
        f"【问题】\n{case.question}\n\n"
        f"【参考答案】\n{case.reference_answer}\n\n"
        f"【模型回答】\n{answer}\n\n"
        f"【检索证据】\n{evidence_text}\n\n"
        f"【引用列表】\n{citation_text}"
    )


async def judge_answer(
    llm: BaseChatModel,
    case: EvalCase,
    answer: str,
    contexts: list[dict[str, Any]],
    citations: list[dict[str, Any]],
    *,
    session_id: str | None = None,
    callbacks: list[Any] | None = None,
) -> JudgeScores | None:
    """调用评审模型为一条可回答用例打分。

    参数:
        llm: 评审模型。
        case: 评测用例。
        answer: 模型回答。
        contexts: 检索上下文。
        citations: 回答引用。
        session_id: 可选会话 ID，配置了会话请求头时用于绑定该请求头。
        callbacks: 可选 LangChain 回调列表，用于 Langfuse 追踪评审模型调用。

    返回值:
        解析成功返回 JudgeScores；调用或解析失败返回 None。
    """
    # 1. 空回答直接判定失败，避免无意义调用模型。
    if not answer.strip():
        return None
    # 2. 按配置绑定会话请求头；未配置时直接调用评审模型。
    judge_llm = bind_session_llm(llm, session_id) if session_id else llm
    # 3. 调用模型并解析 JSON 分数，失败时记录异常类型并由上层跳过 LLM 指标。
    messages = [
        SystemMessage(content=JUDGE_SYSTEM_PROMPT),
        HumanMessage(content=build_judge_prompt(case, answer, contexts, citations)),
    ]
    try:
        if callbacks:
            response = await judge_llm.ainvoke(messages, config={"callbacks": callbacks})
        else:
            response = await judge_llm.ainvoke(messages)
    except Exception as exc:
        logger.warning(
            "评审模型调用失败 eval_id=%s error_type=%s",
            case.eval_id,
            type(exc).__name__,
        )
        return None
    text = getattr(response, "text", None) or str(getattr(response, "content", ""))
    scores = parse_judge_scores(str(text))
    if scores is None:
        logger.warning("评审结果解析失败 eval_id=%s", case.eval_id)
    return scores


def extract_token_count(state: dict[str, Any]) -> int:
    """从 Agent 最终状态提取本轮 token 消耗。

    参数:
        state: 问答 Agent 最终状态。

    返回值:
        本轮 token 数；模型未返回 usage 时按字符数粗略估算。
    """
    # 1. 优先累加消息上的 usage_metadata，包含 input/output/total tokens。
    total = 0
    for message in state.get("messages", []):
        usage = getattr(message, "usage_metadata", None)
        if not isinstance(usage, dict):
            continue
        value = usage.get("total_tokens")
        if value is None:
            value = int(usage.get("input_tokens", 0) or 0) + int(usage.get("output_tokens", 0) or 0)
        total += int(value or 0)
    if total > 0:
        return total

    # 2. 模型未返回 usage 时，按问题与回答字符数 / 4 估算。
    text = f"{state.get('question', '')}{state.get('answer', '')}"
    return max(1, len(text) // 4)


def _mean(values: list[float]) -> float:
    """计算平均值并保留 4 位小数。"""
    # 1. 空列表按 0 处理，避免除零。
    return round(sum(values) / len(values), 4) if values else 0.0


def _percentile(values: list[int], percentile: float) -> int:
    """按线性插值计算分位数并四舍五入为整数。"""
    # 1. 空列表返回 0；单值直接返回。
    if not values:
        return 0
    ordered = sorted(values)
    if len(ordered) == 1:
        return int(ordered[0])
    # 2. 线性插值计算目标位置。
    position = (len(ordered) - 1) * percentile / 100.0
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return int(round(ordered[lower]))
    value = ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
    return int(round(value))


def aggregate_metrics(results: list[CaseEvalResult]) -> EvalMetrics:
    """把逐条评测结果汇总为批次指标。

    参数:
        results: 全部用例执行结果。

    返回值:
        包含 11 项指标的 EvalMetrics。
    """
    # 1. 只统计执行成功的用例。
    completed = [result for result in results if result.status == "completed"]

    # 2. 检索指标只在存在 gold 父块的用例上平均。
    retrieval_cases = [result for result in completed if result.metrics.get("has_gold")]
    recall_values = [float(result.metrics.get("recall_at_k", 0.0)) for result in retrieval_cases]
    mrr_values = [float(result.metrics.get("mrr", 0.0)) for result in retrieval_cases]
    ndcg_values = [float(result.metrics.get("ndcg", 0.0)) for result in retrieval_cases]

    # 3. LLM 评审指标只统计有评分的用例。
    answer_values = [
        float(value)
        for result in completed
        if (value := result.metrics.get("answer_accuracy")) is not None
    ]
    faithfulness_values = [
        float(value)
        for result in completed
        if (value := result.metrics.get("faithfulness")) is not None
    ]
    citation_values = [
        float(value)
        for result in completed
        if (value := result.metrics.get("citation_accuracy")) is not None
    ]

    # 4. 拒答准确率与 ACL 泄漏率分别只统计对应用例。
    no_answer_values = [
        1.0 if result.metrics.get("no_answer_correct") else 0.0
        for result in completed
        if result.metrics.get("no_answer_correct") is not None
    ]
    acl_values = [
        1.0 if result.metrics.get("acl_leakage") else 0.0
        for result in completed
        if result.metrics.get("acl_leakage") is not None
    ]

    # 5. 延迟取全部成功用例，token_cost 为平均每条用例千 token 数。
    latencies = [int(result.latency_ms) for result in completed if result.latency_ms is not None]
    token_counts = [
        int(result.token_count) for result in completed if result.token_count is not None
    ]
    token_cost = round((sum(token_counts) / len(token_counts)) / 1000, 4) if token_counts else 0.0

    return EvalMetrics(
        recall_at_k=_mean(recall_values),
        mrr=_mean(mrr_values),
        ndcg=_mean(ndcg_values),
        answer_accuracy=_mean(answer_values),
        faithfulness=_mean(faithfulness_values),
        citation_accuracy=_mean(citation_values),
        no_answer_accuracy=_mean(no_answer_values),
        acl_leakage_rate=_mean(acl_values),
        latency_p50_ms=_percentile(latencies, 50),
        latency_p95_ms=_percentile(latencies, 95),
        token_cost=token_cost,
    )
