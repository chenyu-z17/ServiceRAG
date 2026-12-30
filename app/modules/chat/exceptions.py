"""问答模块自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class SessionNotFoundError(ApplicationError):
    """传入的会话不存在或不属于当前用户。"""

    status_code = 404
    code = "SESSION_NOT_FOUND"
    message = "会话不存在或不属于当前用户"


class ChatGenerationError(ApplicationError):
    """问答生成流程发生未处理异常。"""

    status_code = 500
    code = "INTERNAL_ERROR"
    message = "服务器内部错误"


class ChatSessionDeleteError(ApplicationError):
    """删除会话快照或摘要时发生未处理异常。"""

    status_code = 500
    code = "INTERNAL_ERROR"
    message = "服务器内部错误"
