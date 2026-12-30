"""在线 RAG 包：按应用生命周期创建 Milvus 向量库和检索器。"""

from __future__ import annotations

from langchain_milvus import Milvus

from app.rag.retriever import ParentChunkRetriever
from app.rag.vector_store import create_vector_store

# 模块级组件引用，由 init_rag() 在 FastAPI lifespan 启动阶段创建。
vector_store: Milvus | None = None
retriever: ParentChunkRetriever | None = None


def init_rag() -> ParentChunkRetriever | None:
    """初始化 Milvus VectorStore 和检索器。

    参数:
        无。

    返回值:
        已初始化完成的 ParentChunkRetriever 实例。
    """
    global vector_store, retriever

    # 1. 已初始化时直接复用，避免 lifespan 重复启动造成重复连接。
    if retriever is not None:
        return retriever

    # 2. 创建 Milvus hybrid VectorStore 和检索器，并保存到模块全局供请求复用。
    local_vector_store = create_vector_store()
    vector_store = local_vector_store
    retriever = ParentChunkRetriever(local_vector_store)
    return retriever


def close_rag() -> None:
    """关闭 Milvus 客户端连接并清空全局引用。

    参数:
        无。

    返回值:
        无返回值。
    """
    global vector_store, retriever
    # 1. 关闭 Milvus 客户端连接。
    if vector_store is not None:
        vector_store.client.close()

    # 2. 清空组件引用，允许后续重新初始化。
    vector_store = None
    retriever = None


__all__ = ["close_rag", "init_rag", "retriever", "vector_store"]
