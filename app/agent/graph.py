"""LangGraph 问答工作流：意图识别、闲聊、ACL 检索、带引用生成与拒答。"""

from __future__ import annotations

import logging
import re
import secrets
from typing import Any, Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime

from app.agent.llm import bind_session_llm
from app.agent.messages import attach_assistant_metadata, build_assistant_message
from app.agent.prompts import (
    INTENT_CLASSIFY_PROMPT,
    REFUSAL_ANSWER,
    build_answer_system_prompt,
    build_evidence_judge_prompt,
    is_pure_greeting,
)
from app.agent.social import build_chitchat_node, reply_greeting_node
from app.agent.state import ChatContext, ChatState
from app.core.markdown import replace_images_with_placeholders
from app.observability.tracing import child_span
from app.rag.images import load_images_by_parent_order
from app.rag.query_rewrite import rewrite_search_queries
from app.rag.retriever import ParentChunkRetriever

logger = logging.getLogger(__name__)

# 业务生成回答时最多带入的历史消息条数（含本轮问题）。
MAX_HISTORY_MESSAGES = 10
# 意图分类时带入的历史消息条数。
MAX_INTENT_HISTORY_MESSAGES = 4
# 意图分类模型的最大输出 token 数；推理模型会先消耗 reasoning_tokens，需预留足够预算。
INTENT_MAX_TOKENS = 512
# 证据判断模型的最大输出 token 数；推理模型在长证据下可能消耗较多 reasoning_tokens。
EVIDENCE_JUDGE_MAX_TOKENS = 2048
# 回答中的引用编号标记，例如 [1] 或 [1][2]。
CITATION_MARKER_PATTERN = re.compile(r"\[(\d+)\]")


def renumber_citations_by_answer(
    citations: list[dict[str, Any]],
    answer: str,
) -> tuple[str, list[dict[str, Any]]]:
    """只保留回答中 [n] 实际引用且编号存在的 citation，并重排为连续编号。

    参数:
        citations: 检索节点组装的全部引用列表。
        answer: 模型生成的回答文本。

    返回值:
        (重排引用编号后的回答文本, 按回答中首次出现顺序编号的 citation 列表)。
    """
    # 1. 建立原始编号到 citation 的映射，供后续按回答中的引用顺序查找。
    citation_by_index = {int(citation["index"]): citation for citation in citations}

    # 2. 按引用标记在回答中首次出现的顺序分配新编号，重复引用不重复登记。
    index_mapping: dict[int, int] = {}
    kept_citations: list[dict[str, Any]] = []
    for match in CITATION_MARKER_PATTERN.finditer(answer):
        old_index = int(match.group(1))
        if old_index not in citation_by_index or old_index in index_mapping:
            continue
        new_index = len(kept_citations) + 1
        index_mapping[old_index] = new_index
        kept_citations.append({**citation_by_index[old_index], "index": new_index})

    # 3. 没有合法引用时保留原文；否则单次替换有效标记，未知编号原样保留。
    if not index_mapping:
        return answer, []

    rewritten_answer = CITATION_MARKER_PATTERN.sub(
        lambda match: (
            f"[{index_mapping[int(match.group(1))]}]"
            if int(match.group(1)) in index_mapping
            else match.group(0)
        ),
        answer,
    )
    return rewritten_answer, kept_citations


def parse_intent(text: str) -> Literal["greeting", "chitchat", "business"]:
    """解析意图分类模型输出，无法识别时回退 business。

    参数:
        text: 分类模型返回的文本。

    返回值:
        规范化后的意图标签。
    """
    # 1. 只接受三个合法标签，未匹配到或输出异常时按业务问题处理。
    normalized = text.strip().lower()
    for label in ("greeting", "chitchat", "business"):
        if label in normalized:
            return label
    return "business"


# 证据判断标签匹配：否定标签排在肯定标签之前，避免“不充分”中的“充分”被优先匹配。
_EVIDENCE_LABEL_PATTERN = re.compile(
    r"insufficient|sufficient|不充分|不足|无法回答|无法确定|无关|充分|可以回答|有足够"
)
_NEGATIVE_EVIDENCE_LABELS = frozenset(
    {"insufficient", "不充分", "不足", "无法回答", "无法确定", "无关"}
)


def parse_evidence_judgment(text: str) -> bool:
    """解析证据判断模型输出，无法识别时保留证据继续生成。

    参数:
        text: 证据判断模型返回的文本。

    返回值:
        证据充分返回 True；明确不足返回 False。
    """
    # 1. 推理模型可能先输出分析过程再给出最终结论，只取文本中最后一个判定标签。
    labels = _EVIDENCE_LABEL_PATTERN.findall(text.lower())
    if not labels:
        return True
    return labels[-1] not in _NEGATIVE_EVIDENCE_LABELS


def build_chat_agent(
    *,
    checkpointer: BaseCheckpointSaver,
    retriever: ParentChunkRetriever,
    llm: BaseChatModel,
) -> CompiledStateGraph:
    """构建并编译唯一的问答 Agent。

    参数:
        checkpointer: 应用生命周期内共享的 LangGraph PostgreSQL checkpointer。
        retriever: ACL 过滤的父块检索器。
        llm: 已初始化的对话模型。

    返回值:
        挂载 checkpointer 的编译后 LangGraph 图。
    """

    async def classify_node(
        state: ChatState,
        runtime: Runtime[ChatContext],
    ) -> dict[str, Any]:
        """识别本轮意图，并统一生成本轮 trace_id、重置响应字段。"""
        # 1. 优先复用调用方传入的追踪 ID，并清空上一轮可能遗留的引用、图片和拒答状态。
        trace_id = str(state.get("trace_id") or f"trace_{secrets.token_hex(8)}")
        base_update: dict[str, Any] = {
            "trace_id": trace_id,
            "contexts": [],
            "evidence_sufficient": False,
            "citations": [],
            "images": [],
            "refused": False,
            "refusal_reason": None,
        }

        # 2. 纯问候走本地规则，不额外调用分类模型。
        question = state["question"]
        if is_pure_greeting(question):
            logger.info(
                "意图识别结果 trace_id=%s session_id=%s intent=greeting source=rule",
                trace_id,
                runtime.context.session_id,
            )
            return {**base_update, "intent": "greeting"}

        # 3. 其余问题调用轻量分类模型，只允许输出 greeting / chitchat / business。
        classifier_llm = bind_session_llm(
            llm,
            runtime.context.session_id,
            max_tokens=INTENT_MAX_TOKENS,
        )
        history = state.get("messages", [])[-MAX_INTENT_HISTORY_MESSAGES:]
        try:
            response = await classifier_llm.ainvoke(
                [SystemMessage(content=INTENT_CLASSIFY_PROMPT), *history]
            )
            intent = parse_intent(response.text)
        except Exception as exc:
            # 分类失败回退业务链路，避免意图识别成为新的单点故障。
            logger.warning(
                "意图分类失败，回退业务链路 trace_id=%s session_id=%s intent=business "
                "source=fallback error_type=%s",
                trace_id,
                runtime.context.session_id,
                type(exc).__name__,
            )
            intent = "business"
        else:
            logger.info(
                "意图识别结果 trace_id=%s session_id=%s intent=%s source=classifier",
                trace_id,
                runtime.context.session_id,
                intent,
            )
        return {**base_update, "intent": intent}

    async def retrieve_node(
        state: ChatState,
        runtime: Runtime[ChatContext],
    ) -> dict[str, Any]:
        """检索本轮证据并整理上下文和引用。"""
        # 1. 从运行时上下文读取服务端权限范围，trace_id 由分类节点生成。
        scope = runtime.context.scope

        # 2. 先改写/拆分查询，再多路检索合并去重，提升多文档和多跳问题召回。
        queries = await rewrite_search_queries(
            llm,
            state["question"],
            session_id=runtime.context.session_id,
        )
        with child_span(
            name="retrieval",
            as_type="retriever",
            input={"queries": queries},
            metadata={
                "tenant_id": scope.tenant_id,
                "role": scope.role,
                "editions": list(scope.editions),
            },
        ) as span:
            retrieved = await retriever.retrieve_multi(queries, scope=scope)
            span.update(
                output={
                    "result_count": len(retrieved),
                    "results": [
                        {
                            "parent_id": item.parent.parent_id,
                            "doc_id": item.parent.doc_id,
                            "score": round(item.score, 4),
                            "source_type": item.source_type,
                        }
                        for item in retrieved
                    ],
                }
            )
        logger.info(
            "检索查询改写完成 trace_id=%s session_id=%s query_count=%s",
            state.get("trace_id", "-"),
            runtime.context.session_id,
            len(queries),
        )

        # 3. 组装上下文与引用，父块正文中的图片路径替换为占位文本。
        contexts: list[dict[str, Any]] = []
        citations: list[dict[str, Any]] = []
        for index, item in enumerate(retrieved, start=1):
            parent = item.parent
            content, _ = replace_images_with_placeholders(parent.content)
            contexts.append(
                {
                    "index": index,
                    "doc_id": parent.doc_id,
                    "parent_id": parent.parent_id,
                    "title": parent.title,
                    "source_type": item.source_type,
                    "edition": parent.edition,
                    "heading_path": list(parent.heading_path),
                    "source_url": parent.source_url,
                    "content": content,
                }
            )
            citations.append(
                {
                    "index": index,
                    "doc_id": parent.doc_id,
                    "parent_id": parent.parent_id,
                    "title": parent.title,
                    "source_type": item.source_type,
                    "edition": parent.edition,
                    "heading_path": list(parent.heading_path),
                    "source_url": parent.source_url,
                    "quote": item.child_text,
                }
            )

        # 3. 图片延后到生成节点按回答实际引用的父块加载，避免返回未引用图片。
        return {
            "contexts": contexts,
            "citations": citations,
            "images": [],
            "evidence_sufficient": bool(contexts),
            "refused": False,
            "refusal_reason": None,
        }

    def route_by_intent(
        state: ChatState,
    ) -> Literal["greeting", "chitchat", "business"]:
        """按意图把流程路由到问候、闲聊或业务检索分支。"""
        # 1. 未知或缺失意图统一走业务链路。
        intent = state.get("intent", "business")
        if intent == "greeting":
            return "greeting"
        if intent == "chitchat":
            return "chitchat"
        return "business"

    async def judge_evidence_node(
        state: ChatState,
        runtime: Runtime[ChatContext],
    ) -> dict[str, Any]:
        """判断本轮检索证据是否足以回答问题，避免无关证据触发编造回答。"""
        # 1. 没有检索结果时直接判定证据不足，不调用模型。
        contexts = state.get("contexts", [])
        if not contexts:
            return {"evidence_sufficient": False}

        # 2. 携带会话请求头调用证据判断模型；调用失败时保留证据进入生成，避免阻断业务。
        judge_llm = bind_session_llm(
            llm,
            runtime.context.session_id,
            max_tokens=EVIDENCE_JUDGE_MAX_TOKENS,
        )
        with child_span(
            name="judge_evidence",
            as_type="span",
            metadata={"context_count": len(contexts)},
        ) as span:
            try:
                response = await judge_llm.ainvoke(
                    [
                        SystemMessage(
                            content=build_evidence_judge_prompt(state["question"], contexts)
                        )
                    ]
                )
                sufficient = parse_evidence_judgment(response.text)
            except Exception as exc:
                logger.warning(
                    "证据判断失败，保留证据进入生成 trace_id=%s session_id=%s error_type=%s",
                    state.get("trace_id", "-"),
                    runtime.context.session_id,
                    type(exc).__name__,
                )
                sufficient = True
                span.update(level="WARNING", status_message=type(exc).__name__)
            span.update(output={"evidence_sufficient": sufficient})
        logger.info(
            "证据判断结果 trace_id=%s session_id=%s evidence_sufficient=%s",
            state.get("trace_id", "-"),
            runtime.context.session_id,
            sufficient,
        )
        return {"evidence_sufficient": sufficient}

    def route_after_retrieve(state: ChatState) -> Literal["generate", "refuse"]:
        """根据证据是否充分路由到回答生成或拒答节点。"""
        # 1. 证据充分进入生成，不足直接拒答。
        return "generate" if state.get("evidence_sufficient") else "refuse"

    async def generate_node(
        state: ChatState,
        runtime: Runtime[ChatContext],
    ) -> dict[str, Any]:
        """基于本轮证据和最近历史生成带引用的回答。"""
        # 1. 本轮证据放入 system prompt，历史消息只保留最近若干条（含本轮问题）。
        system_message = SystemMessage(
            content=build_answer_system_prompt(state.get("contexts", []))
        )
        history = state.get("messages", [])[-MAX_HISTORY_MESSAGES:]

        # 2. 按配置绑定会话请求头，满足模型服务的会话路由与缓存复用要求。
        session_llm = bind_session_llm(llm, runtime.context.session_id)

        # 3. 调用模型生成答案，只保留实际引用并按出现顺序重排为连续编号。
        with child_span(
            name="generate",
            as_type="span",
            metadata={"context_count": len(state.get("contexts", []))},
        ) as span:
            response = await session_llm.ainvoke([system_message, *history])
            answer, citations = renumber_citations_by_answer(
                state.get("citations", []),
                response.text,
            )
            span.update(output={"citation_count": len(citations)})
        if state.get("citations") and not citations:
            logger.warning(
                "回答未包含有效引用标记 trace_id=%s citation_count=%s",
                state.get("trace_id", "-"),
                len(state.get("citations", [])),
            )

        # 4. 按被引用 citation 的父块顺序加载图片，并把重写后的回答与引用写入消息元数据。
        response = response.model_copy(update={"content": answer})
        cited_parent_ids: list[str] = []
        seen_parent_ids: set[str] = set()
        for citation in citations:
            parent_id = str(citation.get("parent_id", ""))
            if parent_id and parent_id not in seen_parent_ids:
                seen_parent_ids.add(parent_id)
                cited_parent_ids.append(parent_id)
        images = await load_images_by_parent_order(runtime.context.session, cited_parent_ids)
        image_payloads = [image.model_dump() for image in images]
        metadata_state = {**state, "citations": citations, "images": image_payloads}
        response = attach_assistant_metadata(
            response,
            metadata_state,
            refused=False,
            refusal_reason=None,
        )
        return {
            "messages": [response],
            "answer": answer,
            "citations": citations,
            "images": image_payloads,
            "refused": False,
            "refusal_reason": None,
        }

    async def refuse_node(state: ChatState) -> dict[str, Any]:
        """证据不足时返回固定拒答文案并清空引用和图片。"""
        # 1. 固定拒答文案同时写入回答和消息历史，并记录拒答元数据便于多轮查询；
        #    构造消息前清空检索阶段留下的引用和图片，避免拒答消息元数据残留证据。
        message_state = {**state, "citations": [], "images": []}
        return {
            "messages": [
                build_assistant_message(
                    message_state,
                    REFUSAL_ANSWER,
                    refused=True,
                    refusal_reason="insufficient_evidence",
                )
            ],
            "answer": REFUSAL_ANSWER,
            "citations": [],
            "images": [],
            "refused": True,
            "refusal_reason": "insufficient_evidence",
        }

    # 1. 注册节点、条件边和工作流起止边。
    builder = StateGraph(ChatState, context_schema=ChatContext)
    builder.add_node("classify", classify_node)
    builder.add_node("reply_greeting", reply_greeting_node)
    builder.add_node("chitchat", build_chitchat_node(llm))
    builder.add_node("retrieve", retrieve_node)
    builder.add_node("judge_evidence", judge_evidence_node)
    builder.add_node("generate", generate_node)
    builder.add_node("refuse", refuse_node)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {
            "greeting": "reply_greeting",
            "chitchat": "chitchat",
            "business": "retrieve",
        },
    )
    builder.add_edge("reply_greeting", END)
    builder.add_edge("chitchat", END)
    builder.add_edge("retrieve", "judge_evidence")
    builder.add_conditional_edges(
        "judge_evidence",
        route_after_retrieve,
        {"generate": "generate", "refuse": "refuse"},
    )
    builder.add_edge("generate", END)
    builder.add_edge("refuse", END)

    # 2. 仅父图注入 checkpointer；闲聊子 agent 每次在节点内临时创建且不传 checkpointer。
    return builder.compile(checkpointer=checkpointer)
