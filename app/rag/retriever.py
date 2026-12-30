"""多租户 hybrid 检索、SiliconFlow 重排和 PostgreSQL 父块回查。"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_milvus import Milvus
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.access import AccessScope
from app.core.config import get_settings
from app.infra.database import get_session_factory
from app.rag.acl import build_acl_expression, is_accessible
from app.rag.models import ParentChunk
from app.rag.ranker import build_siliconflow_ranker
from app.rag.repository import RetrievalRepository

logger = logging.getLogger(__name__)

# 归档文档不参与检索召回。
ARCHIVED_STATUS = "archived"
# 同一文档最多保留的父块数量，避免单篇长文档占满 TopK 造成跨文档召回缺失。
MAX_PARENTS_PER_DOC = 3


@dataclass(slots=True)
class RetrievedParent:
    """检索命中的父块及其最佳子块信息。"""

    parent: ParentChunk  # PostgreSQL 父块记录
    score: float  # 重排或 hybrid 原始得分
    child_id: str  # 命中的子块 ID
    child_text: str  # 命中的子块文本
    source_type: str = ""  # 所属文档来源类型 product_doc / sop / ticket


class ParentChunkRetriever:
    """按 ACL 过滤执行 hybrid 检索，重排后回查父块。"""

    def __init__(
        self,
        vector_store: Milvus,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        """注入向量库和数据库会话工厂。

        参数:
            vector_store: LangChain Milvus 向量库。
            session_factory: PostgreSQL 异步 Session 工厂；None 时从数据库模块获取。

        返回值:
            无返回值。
        """
        # 1. 保存向量库和数据库 Session 工厂。
        self._vector_store = vector_store
        self._session_factory = session_factory or get_session_factory()

    async def retrieve(
        self,
        query: str,
        *,
        scope: AccessScope,
        k: int | None = None,
        fetch_k: int = 30,
    ) -> list[RetrievedParent]:
        """执行带 ACL 过滤的 hybrid 检索，并返回按相关性排序的父块。

        参数:
            query: 用户查询文本。
            scope: 服务端根据登录用户和租户构造的访问范围。
            k: 最终返回的父块数量；None 时使用 MODEL__RERANK__TOP_N。
            fetch_k: hybrid 每路预召回数量。

        返回值:
            按相关性排序、经过 ACL 校验的父块列表。
        """
        # 1. 单查询直接复用多查询入口，保证候选扩展和文档多样性逻辑一致。
        return await self.retrieve_multi([query], scope=scope, k=k, fetch_k=fetch_k)

    async def retrieve_multi(
        self,
        queries: list[str],
        *,
        scope: AccessScope,
        k: int | None = None,
        fetch_k: int = 30,
    ) -> list[RetrievedParent]:
        """对多条查询分别召回并合并去重，返回按相关性排序的父块。

        参数:
            queries: 查询文本列表，可包含原始问题和拆分的子查询。
            scope: 服务端根据登录用户和租户构造的访问范围。
            k: 最终返回的父块数量；None 时使用 MODEL__RERANK__TOP_N。
            fetch_k: hybrid 每路预召回数量。

        返回值:
            按相关性排序、经过 ACL 校验的父块列表。
        """
        # 1. 清理并去重查询，空查询直接返回空结果。
        cleaned_queries = list(
            dict.fromkeys(query.strip() for query in queries if query and query.strip())
        )
        if not cleaned_queries:
            return []
        acl_expression = build_acl_expression(scope)
        top_k = k or get_settings().model.rerank.top_n
        # 2. 扩大子块候选池，避免同一父块的多个子块挤占 TopK 名额。
        candidate_k = max(top_k * 3, 15)
        prefetch_k = max(fetch_k, candidate_k)

        # 3. 逐条查询执行 hybrid 检索，按父块合并并保留最高分的最佳子块。
        hits: dict[str, tuple[float, str, str]] = {}
        for query in cleaned_queries:
            results = await self._hybrid_search(query, acl_expression, candidate_k, prefetch_k)
            for child, score in results:
                parent_id = str(child.metadata.get("parent_id", ""))
                if not parent_id:
                    continue
                current = hits.get(parent_id)
                if current is None or float(score) > current[0]:
                    hits[parent_id] = (
                        float(score),
                        str(child.metadata.get("chunk_id", "")),
                        child.page_content,
                    )
        if not hits:
            return []

        # 4. 按最高分排序候选父块，批量回查 PostgreSQL 元数据。
        ranked_parent_ids = sorted(hits, key=lambda parent_id: hits[parent_id][0], reverse=True)
        async with self._session_factory() as session:
            repository = RetrievalRepository(session)
            parents = await repository.get_parent_chunks_by_ids(ranked_parent_ids)
            documents = await repository.get_documents_by_ids(
                list({parent.doc_id for parent in parents})
            )
        parent_map = {parent.parent_id: parent for parent in parents}
        document_map = {document.doc_id: document for document in documents}

        # 5. 过滤归档文档并做父块二次 ACL 校验，同时限制单文档父块数量。
        retrieved: list[RetrievedParent] = []
        doc_counts: Counter[str] = Counter()
        for parent_id in ranked_parent_ids:
            parent = parent_map.get(parent_id)
            if parent is None:
                continue
            document = document_map.get(parent.doc_id)
            if document is None or document.status == ARCHIVED_STATUS:
                logger.debug("跳过归档或缺失文档的父块 parent_id=%s", parent_id)
                continue
            if not is_accessible(
                tenant_scope=parent.tenant_scope,
                acl_groups=list(parent.acl_groups),
                edition=parent.edition,
                scope=scope,
            ):
                logger.warning(
                    "父块 ACL 二次校验未通过 parent_id=%s tenant_id=%s role=%s",
                    parent_id,
                    scope.tenant_id,
                    scope.role,
                )
                continue
            if doc_counts[parent.doc_id] >= MAX_PARENTS_PER_DOC:
                continue
            doc_counts[parent.doc_id] += 1
            score, child_id, child_text = hits[parent_id]
            retrieved.append(
                RetrievedParent(
                    parent=parent,
                    score=score,
                    child_id=child_id,
                    child_text=child_text,
                    source_type=document.source_type,
                )
            )
            if len(retrieved) >= top_k:
                break
        return retrieved

    async def _hybrid_search(
        self,
        query: str,
        acl_expression: str,
        k: int,
        fetch_k: int,
    ) -> list[tuple[Document, float]]:
        """执行 hybrid 检索，并在 reranker 失败时降级为原始排序。

        参数:
            query: 用户查询文本。
            acl_expression: Milvus ACL 过滤表达式。
            k: 最终返回的子块数量。
            fetch_k: 每路预召回数量。

        返回值:
            (子块 Document, 得分) 列表。
        """
        # 1. 优先使用 Milvus 官方 SiliconFlow 模型重排 Function。
        try:
            return await self._vector_store.asimilarity_search_with_score(
                query=query,
                k=k,
                fetch_k=fetch_k,
                expr=acl_expression,
                reranker=build_siliconflow_ranker(query),
            )
        except Exception:
            logger.exception("SiliconFlow 重排失败，降级为 hybrid 原始排序")

        # 2. 重排失败时降级为不带 reranker 的 hybrid 检索。
        return await self._vector_store.asimilarity_search_with_score(
            query=query,
            k=k,
            fetch_k=fetch_k,
            expr=acl_expression,
        )
