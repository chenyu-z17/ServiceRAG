"""回答反馈模块自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class FeedbackTargetNotFoundError(ApplicationError):
    """反馈对应的 trace_id 不存在或不属于当前用户。"""

    status_code = 404
    code = "NOT_FOUND"
    message = "反馈对应的回答不存在或无权访问"


class FeedbackSubmitError(ApplicationError):
    """反馈写入数据库时发生未处理异常。"""

    status_code = 500
    code = "INTERNAL_ERROR"
    message = "服务器内部错误"
