"""Milvus 官方 SiliconFlow 模型重排 Function。"""

from __future__ import annotations

from pymilvus import Function, FunctionType

from app.core.config import get_settings

# 重排 Function 的固定名称，Milvus 要求名称唯一。
RANKER_FUNCTION_NAME = "siliconflow_semantic_ranker"


def build_siliconflow_ranker(query: str) -> Function:
    """为当前查询构造 SiliconFlow 模型重排 Function。

    参数:
        query: 当前用户查询文本。

    返回值:
        可直接传给 Milvus hybrid search 的 RERANK Function。
    """
    settings = get_settings()
    # 1. 绑定查询文本和配置中的重排模型，认证由 Milvus user.yaml 的 credential 提供。
    return Function(
        name=RANKER_FUNCTION_NAME,
        input_field_names=["text"],
        function_type=FunctionType.RERANK,
        params={
            "reranker": "model",
            "provider": "siliconflow",
            "model_name": settings.model.rerank.model,
            "queries": [query],
            "max_client_batch_size": 32,
        },
    )
