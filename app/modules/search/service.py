"""搜索业务：调用 ACL 检索器，组装结果、图片引用和追踪 ID。"""

from __future__ import annotations

import logging
import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AccessScope
from app.core.config import get_settings
from app.core.markdown import replace_images_with_placeholders
from app.modules.search.exceptions import SearchUnavailableError
from app.modules.search.schemas import SearchRequest, SearchResponse, SearchResultItem
from app.observability.tracing import trace_span
from app.rag.images import load_images_by_parent_order
from app.rag.retriever import ParentChunkRetriever

logger = logging.getLogger(__name__)


class SearchService:
    """按服务端权限范围执行带 ACL 过滤的混合检索。"""

    def __init__(self, session: AsyncSession, retriever: ParentChunkRetriever) -> None:
        # 1. 保存请求级数据库会话与 lifespan 初始化的检索器。
        self._session = session
        self._retriever = retriever

    async def search(self, request: SearchRequest, scope: AccessScope) -> SearchResponse:
        """执行一次检索并返回父块结果、图片引用和追踪 ID。

        参数:
            request: 已校验的检索请求，包含查询文本和可选返回数量。
            scope: 服务端根据登录用户和租户构造的访问范围。

        返回值:
            包含查询文本、追踪 ID、父块结果和图片引用的检索响应。

        异常:
            SearchUnavailableError: Milvus、Embedding 等检索依赖不可用时抛出。
        """
        # 1. 生成请求级追踪 ID，用于关联日志、Langfuse Trace 和反馈接口。
        trace_id = f"trace_{secrets.token_hex(8)}"
        k = request.k if request.k is not None else get_settings().model.rerank.top_n

        # 2. 在 Langfuse trace 中记录检索输入、权限范围、结果和图片数量。
        with trace_span(
            trace_id=trace_id,
            name="search",
            as_type="retriever",
            input={"query": request.query, "k": k},
            metadata={
                "app_trace_id": trace_id,
                "tenant_id": scope.tenant_id,
                "role": scope.role,
                "editions": list(scope.editions),
                "k": k,
            },
            trace_name="search",
            tags=["search"],
            trace_metadata={
                "app_trace_id": trace_id,
                "tenant_id": scope.tenant_id,
                "role": scope.role,
            },
        ) as observation:
            # 3. 调用检索器完成 ACL 过滤、hybrid 召回、重排、父块回查和归档过滤。
            try:
                retrieved = await self._retriever.retrieve(request.query, scope=scope, k=k)
            except Exception as exc:
                # 只记录异常类型，避免底层依赖的凭据、地址或本地路径进入日志。
                logger.error(
                    "检索依赖不可用 trace_id=%s tenant_id=%s role=%s error_type=%s",
                    trace_id,
                    scope.tenant_id,
                    scope.role,
                    type(exc).__name__,
                )
                raise SearchUnavailableError() from exc

            # 4. 截断到请求的 k 条，并把内容中的图片语法替换为占位文本，避免暴露图片存储路径。
            results = [
                SearchResultItem(
                    parent_id=item.parent.parent_id,
                    doc_id=item.parent.doc_id,
                    source_type=item.source_type,
                    title=item.parent.title,
                    heading_path=list(item.parent.heading_path),
                    content=replace_images_with_placeholders(item.parent.content)[0],
                    score=item.score,
                    child_id=item.child_id,
                    child_text=item.child_text,
                    edition=item.parent.edition,
                    topic=item.parent.topic,
                    source_url=item.parent.source_url,
                )
                for item in retrieved[:k]
            ]

            # 5. 查询通过 ACL 父块的图片绑定，按父块结果顺序和 order_index 去重排序。
            images = await load_images_by_parent_order(
                self._session, [item.parent_id for item in results]
            )

            # 6. 记录脱敏摘要日志并返回检索响应。
            logger.info(
                "检索完成 trace_id=%s tenant_id=%s role=%s k=%s result_count=%s image_count=%s",
                trace_id,
                scope.tenant_id,
                scope.role,
                k,
                len(results),
                len(images),
            )
            observation.update(
                output={
                    "result_count": len(results),
                    "image_count": len(images),
                    "results": [
                        {
                            "parent_id": item.parent_id,
                            "doc_id": item.doc_id,
                            "score": round(item.score, 4),
                        }
                        for item in results
                    ],
                }
            )
            return SearchResponse(
                query=request.query,
                trace_id=trace_id,
                results=results,
                images=images,
            )
