"""租户成员管理自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class MemberAlreadyExistsError(ApplicationError):
    """管理员用户名或邮箱已被其他账号占用。"""

    status_code = 409
    code = "MEMBER_ALREADY_EXISTS"
    message = "管理员用户名或邮箱已存在"


class MemberAdminForbiddenError(ApplicationError):
    """当前账号不是租户管理员。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "仅租户管理员可以管理成员"


class MemberNotFoundError(ApplicationError):
    """成员不存在或不属于当前租户。"""

    status_code = 404
    code = "NOT_FOUND"
    message = "成员不存在或不在当前租户"


class LastAdminProtectedError(ApplicationError):
    """不能停用或降级租户最后一个有效管理员。"""

    status_code = 409
    code = "LAST_ADMIN_PROTECTED"
    message = "不能停用或降级租户最后一个有效管理员"


class MemberNotPendingActivationError(ApplicationError):
    """只有待激活成员可以重发激活令牌。"""

    status_code = 409
    code = "MEMBER_NOT_PENDING_ACTIVATION"
    message = "只有待激活成员可以重发激活令牌"


class MemberOperationBadRequestError(ApplicationError):
    """成员操作违反业务前置条件。"""

    status_code = 400
    code = "BAD_REQUEST"
    message = "成员操作不合法"
