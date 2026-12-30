"""检索模块自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class SearchUnavailableError(ApplicationError):
    """Milvus、Embedding 等检索依赖暂不可用。"""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    message = "检索服务暂不可用，请稍后重试"
