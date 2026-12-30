"""检索查询改写：把复杂问题拆分为多条检索查询，提升多文档和多跳召回。"""

from __future__ import annotations

import logging
import re

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from app.agent.llm import bind_session_llm

logger = logging.getLogger(__name__)

# 查询改写模型的最大输出 token 数。
QUERY_REWRITE_MAX_TOKENS = 512
# 默认最多保留的检索查询数量（包含原始问题）。
DEFAULT_MAX_QUERIES = 3

QUERY_REWRITE_PROMPT = """你是 ServiceRAG 的检索查询改写器。
请把用户问题改写为 1~3 条简短的中文检索查询，覆盖问题中的所有子问题和关键实体。

规则：
1. 第一行保留原始问题。
2. 如果问题包含多个子问题、多个对比对象或多个方面，拆分为多条查询。
3. 其余查询只保留核心关键词和意图，去掉“如何、什么、哪些、请问”等口语词。
4. 保留问题中的专有名词、环境变量名、命令、报错原文和版本名称，不要替换或猜测新的名称。
5. 每行一条查询，不要编号，不要解释，最多 3 行。"""

# 行首编号和列表符号，用于清理模型输出的查询行。
_LINE_PREFIX_PATTERN = re.compile(r"^\s*(?:[-*•]|\d+[.、)）])\s*")


async def rewrite_search_queries(
    llm: BaseChatModel,
    question: str,
    *,
    session_id: str,
    max_queries: int = DEFAULT_MAX_QUERIES,
) -> list[str]:
    """把用户问题改写为原始问题和若干拆分查询。

    参数:
        llm: 已初始化的对话模型。
        question: 用户原始问题。
        session_id: 当前会话 ID，配置了会话请求头时用于绑定该请求头。
        max_queries: 最多返回的查询数量，包含原始问题。

    返回值:
        去重后的查询列表，第一项始终是原始问题；改写失败时只返回原始问题。
    """
    # 1. 原始问题始终作为第一条查询，保证改写异常时检索行为可降级。
    original = question.strip()
    if not original or max_queries <= 1:
        return [original] if original else []

    # 2. 调用改写模型，按行解析查询并清理编号、列表符号和引号。
    rewrite_llm = bind_session_llm(llm, session_id, max_tokens=QUERY_REWRITE_MAX_TOKENS)
    try:
        response = await rewrite_llm.ainvoke(
            [SystemMessage(content=QUERY_REWRITE_PROMPT), HumanMessage(content=original)]
        )
    except Exception as exc:
        logger.warning(
            "查询改写失败，使用原始问题 session_id=%s error_type=%s",
            session_id,
            type(exc).__name__,
        )
        return [original]

    # 3. 逐行提取改写结果，去重并限制数量，避免生成过多检索调用。
    queries = [original]
    for line in str(response.text).splitlines():
        candidate = _LINE_PREFIX_PATTERN.sub("", line).strip().strip("\"'“”")
        if not candidate or candidate in queries:
            continue
        queries.append(candidate)
        if len(queries) >= max_queries:
            break
    return queries
