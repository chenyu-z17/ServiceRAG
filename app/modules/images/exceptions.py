"""受保护图片接口自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class ImageNotFoundError(ApplicationError):
    """图片不存在、不可用或当前用户无权访问。"""

    status_code = 404
    code = "IMAGE_NOT_FOUND"
    message = "图片不存在或无权访问"


class ImageStorageUnavailableError(ApplicationError):
    """图片对象存储暂时不可用。"""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    message = "图片服务暂不可用，请稍后重试"


class ImageUploadForbiddenError(ApplicationError):
    """当前账号无权上传图片资产。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "当前账号无权上传图片资产"


class ImageNameConflictError(ApplicationError):
    """图片文件名已对应不同内容。"""

    status_code = 409
    code = "IMAGE_NAME_CONFLICT"
    message = "图片文件名已对应不同内容"


class ImageFileTooLargeError(ApplicationError):
    """上传图片超过大小限制。"""

    status_code = 413
    code = "FILE_TOO_LARGE"
    message = "图片文件不能超过 10 MB"


class ImageUnsupportedFileTypeError(ApplicationError):
    """上传图片不是支持的 PNG / JPEG / WebP。"""

    status_code = 415
    code = "UNSUPPORTED_FILE_TYPE"
    message = "图片仅支持 PNG、JPEG 或 WebP"


class ImageUploadValidationError(ApplicationError):
    """上传图片请求参数不合法。"""

    status_code = 422
    code = "VALIDATION_ERROR"
    message = "每次上传需要 1~10 张图片"
