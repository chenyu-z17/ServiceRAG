"""离线评测自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class EvalAdminForbiddenError(ApplicationError):
    """当前账号不是平台管理员。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "仅平台管理员可以访问评测接口"


class EvalRunNotFoundError(ApplicationError):
    """评测批次不存在。"""

    status_code = 404
    code = "NOT_FOUND"
    message = "评测批次不存在"


class EvalRunConflictError(ApplicationError):
    """已有评测任务正在运行。"""

    status_code = 409
    code = "CONFLICT"
    message = "已有评测任务正在运行"


class EvalDatasetError(ApplicationError):
    """评测数据文件缺失或格式非法。"""

    status_code = 500
    code = "INTERNAL_ERROR"
    message = "评测数据不可用"


class EvalUnavailableError(ApplicationError):
    """评测所需检索器或问答 Agent 尚未初始化。"""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    message = "评测依赖尚未就绪"
