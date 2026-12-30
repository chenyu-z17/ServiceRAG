"""创建或查询 Milvus hybrid VectorStore，供在线检索和离线入库复用。"""

from __future__ import annotations

import json

from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_openai import OpenAIEmbeddings
from pymilvus import DataType

from app.core.config import get_settings


def create_vector_store() -> Milvus:
    """按当前配置创建 Embeddings 和 Milvus hybrid VectorStore。

    参数:
        无。

    返回值:
        已配置双向量字段和 ACL 元数据 schema 的 Milvus 向量库。
    """
    settings = get_settings()
    local_embeddings = OpenAIEmbeddings(
        model=settings.model.embedding.model,
        api_key=settings.model.embedding.api_key,
        base_url=settings.model.embedding.base_url,
        check_embedding_ctx_length=False,
    )
    return Milvus(
        embedding_function=local_embeddings,
        collection_name=settings.milvus.collection_name,
        connection_args={
            "uri": settings.milvus.uri,
            "token": settings.milvus.token.get_secret_value(),
            "db_name": settings.milvus.db_name,
        },
        builtin_function=BM25BuiltInFunction(
            input_field_names="text",
            output_field_names="sparse_embedding",
            analyzer_params={"type": "chinese"},
        ),
        vector_field=["dense_embedding", "sparse_embedding"],
        primary_field="chunk_id",
        text_field="text",
        auto_id=False,
        metadata_schema={
            "heading_path": {"dtype": DataType.JSON},
            "acl_groups": {
                "dtype": DataType.ARRAY,
                "element_type": DataType.VARCHAR,
                "max_capacity": 20,
                "max_length": 64,
            },
            "image_ids": {
                "dtype": DataType.ARRAY,
                "element_type": DataType.VARCHAR,
                "max_capacity": 50,
                "max_length": 64,
            },
        },
    )


async def count_child_chunks(vector_store: Milvus, doc_id: str) -> int:
    """统计 Milvus 中指定文档的子块数量。

    参数:
        vector_store: 应用启动时初始化的 Milvus 向量库。
        doc_id: 文档唯一 ID。

    返回值:
        指定文档的子块数量；集合不存在时返回 0。
    """
    # 1. 集合尚未创建时没有子块，直接返回 0。
    client = vector_store.aclient
    collection_name = vector_store.collection_name
    if not await client.has_collection(collection_name):
        return 0

    # 2. 使用 JSON 转义文档 ID，避免特殊字符拼接出非法或注入式过滤表达式。
    filter_expr = f"doc_id == {json.dumps(doc_id, ensure_ascii=False)}"
    rows = await client.query(
        collection_name=collection_name,
        filter=filter_expr,
        output_fields=["count(*)"],
    )
    if not rows:
        return 0
    return int(rows[0].get("count(*)", 0))


async def delete_child_chunks(vector_store: Milvus, doc_id: str) -> None:
    """删除 Milvus 中指定文档的全部子块向量。

    参数:
        vector_store: 应用启动时初始化的 Milvus 向量库。
        doc_id: 文档唯一 ID。

    返回值:
        无返回值；集合不存在时视为无需删除。
    """
    # 1. 集合尚未创建时没有需要清理的向量。
    client = vector_store.aclient
    collection_name = vector_store.collection_name
    if not await client.has_collection(collection_name):
        return

    # 2. 使用 JSON 转义文档 ID 后按 doc_id 删除子块。
    filter_expr = f"doc_id == {json.dumps(doc_id, ensure_ascii=False)}"
    await vector_store.adelete(expr=filter_expr)
