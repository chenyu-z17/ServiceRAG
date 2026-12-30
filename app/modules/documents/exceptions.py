"""文档管理模块自定义异常。"""

from __future__ import annotations

from app.core.exceptions import ApplicationError


class DocumentViewForbiddenError(ApplicationError):
    """当前角色无权查看文档列表或详情。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "当前账号无权查看文档列表"


class DocumentNotFoundError(ApplicationError):
    """文档不存在或不在当前用户权限范围内。"""

    status_code = 404
    code = "DOCUMENT_NOT_FOUND"
    message = "文档不存在或不在当前权限范围内"


class DocumentManageForbiddenError(ApplicationError):
    """当前账号无权管理该文档。"""

    status_code = 403
    code = "FORBIDDEN"
    message = "当前账号无权管理该文档"


class DocumentConflictError(ApplicationError):
    """文档正在入库，不能修改归档状态。"""

    status_code = 409
    code = "DOCUMENT_CONFLICT"
    message = "文档正在入库，暂不能修改归档状态"


class DocumentServiceUnavailableError(ApplicationError):
    """Milvus 等文档依赖暂时不可用。"""

    status_code = 503
    code = "SERVICE_UNAVAILABLE"
    message = "文档服务暂不可用，请稍后重试"


class DocumentFileTooLargeError(ApplicationError):
    """上传的 Markdown 文件超过大小限制。"""

    status_code = 413
    code = "FILE_TOO_LARGE"
    message = "Markdown 文件不能超过 5 MB"


class UnsupportedDocumentFileError(ApplicationError):
    """上传的文件不是 UTF-8 Markdown。"""

    status_code = 415
    code = "UNSUPPORTED_FILE_TYPE"
    message = "仅支持 UTF-8 编码的 Markdown 文件（.md）"


class IngestionDataInvalidError(ApplicationError):
    """上传文档的内容、frontmatter 或图片引用不合法。"""

    status_code = 422
    code = "INGESTION_DATA_INVALID"
    message = "文档内容或 frontmatter 不合法"


class IngestionFailedError(ApplicationError):
    """文档入库流水线执行失败。"""

    status_code = 502
    code = "INGESTION_FAILED"
    message = "文档入库失败，请稍后重试"
