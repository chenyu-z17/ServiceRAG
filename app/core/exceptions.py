"""核心层自定义异常。"""

from __future__ import annotations


class ApplicationError(Exception):
    """所有业务异常基类，统一携带 HTTP 状态码、业务码和提示信息。"""

    status_code: int = 500  # 对应的 HTTP 状态码
    code: str = "INTERNAL_ERROR"  # 业务状态码
    message: str = "服务器内部错误"  # 默认用户提示
    headers: dict[str, str] | None = None  # 可选响应头，例如 WWW-Authenticate

    def __init__(self, message: str | None = None) -> None:
        """初始化业务异常。

        参数:
            message: 可选的用户提示；None 时使用异常类定义的默认提示。

        返回值:
            无返回值。
        """
        # 1. 允许调用方覆盖默认提示，同时保留子类定义的状态码和业务码。
        if message is not None:
            self.message = message
        super().__init__(self.message)


class InvalidTokenError(ValueError):
    """访问令牌缺失有效载荷、签名错误或已过期。"""
