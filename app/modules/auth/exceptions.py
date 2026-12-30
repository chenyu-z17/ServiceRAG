"""认证模块自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class UserAlreadyExistsError(ApplicationError):
    """用户名或邮箱已被注册。"""

    status_code = 409
    code = "USER_ALREADY_EXISTS"
    message = "用户名或邮箱已被注册"


class RegistrationUnavailableError(ApplicationError):
    """默认注册租户不存在或已停用。"""

    status_code = 503
    code = "REGISTRATION_UNAVAILABLE"
    message = "默认租户尚未就绪，暂不可注册"


class InvalidCredentialsError(ApplicationError):
    """登录凭据错误，或令牌对应的用户、租户不可用。"""

    status_code = 401
    code = "INVALID_CREDENTIALS"
    message = "用户名或密码错误"
    headers = {"WWW-Authenticate": "Bearer"}


class UnauthorizedError(ApplicationError):
    """未登录、访问令牌无效或登录状态已失效。"""

    status_code = 401
    code = "UNAUTHORIZED"
    message = "未登录或访问令牌无效"
    headers = {"WWW-Authenticate": "Bearer"}


class InvalidActivationTokenError(ApplicationError):
    """激活令牌不存在、已使用、已过期或对应用户不可激活。"""

    status_code = 401
    code = "INVALID_ACTIVATION_TOKEN"
    message = "激活令牌无效或已过期"


class ActivationForbiddenError(ApplicationError):
    """账号所属租户已停用，不能完成激活。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "所属租户已停用，无法激活账号"


class AvatarNotFoundError(ApplicationError):
    """当前用户未设置头像或头像对象不可用。"""

    status_code = 404
    code = "AVATAR_NOT_FOUND"
    message = "当前账号尚未设置头像"


class FileTooLargeError(ApplicationError):
    """上传的头像文件超过大小限制。"""

    status_code = 413
    code = "FILE_TOO_LARGE"
    message = "头像图片不能超过 2 MB"


class UnsupportedFileTypeError(ApplicationError):
    """上传的文件不是受支持的头像图片格式。"""

    status_code = 415
    code = "UNSUPPORTED_FILE_TYPE"
    message = "头像仅支持 PNG、JPEG 或 WebP 图片"


class AvatarStorageUnavailableError(ApplicationError):
    """头像对象存储暂时不可用。"""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    message = "头像服务暂不可用，请稍后重试"
