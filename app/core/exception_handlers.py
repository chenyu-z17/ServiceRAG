"""FastAPI 全局异常处理：所有错误响应都使用统一的 ApiResponse 格式。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import ApplicationError
from app.core.schemas import ApiResponse

logger = logging.getLogger(__name__)

# 常见 HTTP 状态码到业务错误码的映射，用于非业务异常的统一转换。
HTTP_ERROR_CODES: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
    status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
    status.HTTP_403_FORBIDDEN: "FORBIDDEN",
    status.HTTP_404_NOT_FOUND: "NOT_FOUND",
    status.HTTP_405_METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
    status.HTTP_409_CONFLICT: "CONFLICT",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "VALIDATION_ERROR",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "INTERNAL_ERROR",
    status.HTTP_503_SERVICE_UNAVAILABLE: "SERVICE_UNAVAILABLE",
}
# 常见 HTTP 状态码的默认中文提示。
HTTP_ERROR_MESSAGES: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "请求参数错误",
    status.HTTP_401_UNAUTHORIZED: "未登录或访问令牌无效",
    status.HTTP_403_FORBIDDEN: "没有访问权限",
    status.HTTP_404_NOT_FOUND: "请求的资源不存在",
    status.HTTP_405_METHOD_NOT_ALLOWED: "请求方法不允许",
    status.HTTP_409_CONFLICT: "请求与当前资源状态冲突",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "请求参数校验失败",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "服务器内部错误",
    status.HTTP_503_SERVICE_UNAVAILABLE: "服务暂时不可用",
}


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
    data: Any = None,
) -> JSONResponse:
    """构造统一格式的错误 JSON 响应。

    参数:
        status_code: HTTP 状态码。
        code: 业务错误码。
        message: 用户提示信息。
        headers: 可选的响应头。
        data: 可选的错误详情，默认 None。

    返回值:
        使用 ApiResponse 结构的 JSONResponse。
    """
    # 1. 复用 ApiResponse 序列化，保证错误响应与成功响应字段一致。
    payload = ApiResponse[Any](code=code, message=message, data=data).model_dump(mode="json")

    # 2. 返回指定 HTTP 状态码和响应头。
    return JSONResponse(status_code=status_code, content=payload, headers=headers)


async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    """把业务异常转换为统一的错误响应。

    参数:
        request: 当前 HTTP 请求。
        exc: 捕获到的 ApplicationError 及其子类实例。

    返回值:
        包含业务错误码、提示和可选响应头的 JSONResponse。
    """
    # 1. 记录方法、路径和业务码，不记录请求体或凭据。
    logger.warning(
        "业务异常 method=%s path=%s code=%s message=%s",
        request.method,
        request.url.path,
        exc.code,
        exc.message,
    )

    # 2. 使用异常自带的状态码、业务码、提示和响应头返回。
    return _error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        headers=exc.headers,
    )


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """把请求参数校验错误转换为统一的 422 响应。

    参数:
        request: 当前 HTTP 请求。
        exc: FastAPI 请求参数校验异常。

    返回值:
        数据字段中只包含字段路径和错误提示的 422 JSONResponse。
    """
    # 1. 只提取字段位置和错误提示，避免把密码等原始输入回显给客户端。
    errors: list[dict[str, str]] = []
    for item in exc.errors():
        location = [str(part) for part in item.get("loc", [])]
        # 2. 只去掉第一个位置来源前缀，保留与来源同名的业务字段（例如 query）。
        if location and location[0] in ("body", "query", "path"):
            location = location[1:]
        errors.append(
            {
                "field": ".".join(location) or "request",
                "message": str(item.get("msg", "参数错误")),
            }
        )

    # 2. 记录校验失败路径并返回统一错误结构。
    logger.warning("参数校验失败 method=%s path=%s", request.method, request.url.path)
    return _error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="VALIDATION_ERROR",
        message="请求参数校验失败",
        data={"errors": errors},
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """把 Starlette/FastAPI HTTPException 转换为统一错误响应。

    参数:
        request: 当前 HTTP 请求。
        exc: HTTPException 实例，例如 404 路由不存在。

    返回值:
        统一格式的 JSONResponse。
    """
    # 1. 根据状态码选择业务错误码和默认中文提示。
    code = HTTP_ERROR_CODES.get(exc.status_code, f"HTTP_{exc.status_code}")
    default_message = HTTP_ERROR_MESSAGES.get(exc.status_code, "请求处理失败")
    message = exc.detail if isinstance(exc.detail, str) else default_message

    # 2. 标准英文 404/405 提示替换为中文默认提示，其余 HTTP 异常使用原始 detail。
    if exc.status_code in (status.HTTP_404_NOT_FOUND, status.HTTP_405_METHOD_NOT_ALLOWED):
        message = default_message

    # 3. 保留原始响应头并输出统一错误结构。
    logger.warning(
        "HTTP 异常 method=%s path=%s status=%s",
        request.method,
        request.url.path,
        exc.status_code,
    )
    return _error_response(
        status_code=exc.status_code,
        code=code,
        message=message,
        headers=dict(exc.headers) if exc.headers else None,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """记录未处理异常并返回不泄漏内部细节的 500 响应。

    参数:
        request: 当前 HTTP 请求。
        exc: 未被其他处理器捕获的异常。

    返回值:
        统一的 500 JSONResponse。
    """
    # 1. 记录完整堆栈供服务端排查，但不把异常细节返回给客户端。
    logger.exception("未处理异常 method=%s path=%s", request.method, request.url.path)

    # 2. 返回统一格式的 500 响应。
    return _error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="INTERNAL_ERROR",
        message="服务器内部错误",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """为 FastAPI 应用注册统一异常处理器。

    参数:
        app: 需要注册全局异常处理器的 FastAPI 应用实例。

    返回值:
        无返回值。
    """
    # 1. 业务异常使用异常类自带状态码、业务码、提示和响应头。
    app.add_exception_handler(ApplicationError, application_error_handler)

    # 2. 请求参数校验、HTTPException 和未知异常都转换为统一响应格式。
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
