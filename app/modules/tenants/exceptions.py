"""平台租户管理自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class TenantAdminForbiddenError(ApplicationError):
    """当前账号不是平台管理员。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "仅平台管理员可以管理租户"


class TenantNotFoundError(ApplicationError):
    """目标租户不存在。"""

    status_code = 404
    code = "NOT_FOUND"
    message = "租户不存在"


class TenantAlreadyExistsError(ApplicationError):
    """租户 ID 已被占用。"""

    status_code = 409
    code = "TENANT_ALREADY_EXISTS"
    message = "租户 ID 已存在"


class PlatformTenantCannotDisableError(ApplicationError):
    """平台运营租户不允许停用。"""

    status_code = 400
    code = "BAD_REQUEST"
    message = "平台运营租户不能停用"
