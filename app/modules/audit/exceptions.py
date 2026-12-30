"""审计日志自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class AuditForbiddenError(ApplicationError):
    """当前账号无权查看审计日志。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "无权查看审计日志"
