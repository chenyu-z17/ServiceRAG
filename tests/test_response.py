from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import ApiResponse
from app.infra.database import get_session
from app.main import app


async def _unused_session() -> AsyncIterator[None]:
    """提供参数校验测试使用的空会话依赖，不连接数据库。

    参数:
        无。

    返回值:
        产出 None 的异步生成器。
    """
    # 1. 参数校验失败时不会执行路由业务，返回占位会话即可。
    yield None


def test_api_response_schema_defaults_and_data() -> None:
    """验证统一响应模型包含 code、message 和 data 字段。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 成功响应默认 code=OK、message=success，并携带业务数据。
    response = ApiResponse[dict[str, str]](data={"key": "value"})
    assert response.model_dump() == {
        "code": "OK",
        "message": "success",
        "data": {"key": "value"},
    }

    # 2. 失败响应可以省略 data，序列化为 null。
    error = ApiResponse[None](code="NOT_FOUND", message="请求的资源不存在")
    assert error.model_dump() == {
        "code": "NOT_FOUND",
        "message": "请求的资源不存在",
        "data": None,
    }


def test_health_returns_unified_response_format() -> None:
    """验证健康检查接口使用统一成功响应格式。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 健康检查不依赖数据库和 Milvus，可直接请求。
    response = TestClient(app).get("/health")

    # 2. HTTP 状态码和响应体均符合统一格式。
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "OK"
    assert body["message"] == "success"
    assert body["data"]["status"] == "ok"
    assert body["data"]["app"]
    assert body["data"]["env"]


def test_unknown_route_returns_unified_error_response() -> None:
    """验证 404 路由错误也使用统一错误响应格式。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 请求不存在的路径触发 HTTPException 统一处理器。
    response = TestClient(app).get("/not-exists")

    # 2. 错误码、提示、data 和 HTTP 状态码保持一致。
    assert response.status_code == 404
    assert response.json() == {
        "code": "NOT_FOUND",
        "message": "请求的资源不存在",
        "data": None,
    }


def test_validation_error_returns_field_errors_without_input_echo() -> None:
    """验证参数校验失败返回统一 422 结构且不回显提交的敏感输入。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 用空会话依赖避免测试触发数据库连接。
    app.dependency_overrides[get_session] = _unused_session
    try:
        response = TestClient(app).post(
            "/api/v1/auth/register",
            json={
                "username": "valid-name",
                "email": "valid@example.com",
                "password": "do-not-echo-password",
                "role": "admin",
            },
        )
    finally:
        # 2. 清理依赖覆盖，避免影响其他测试。
        app.dependency_overrides.pop(get_session, None)

    # 3. 校验失败返回 422 统一结构，只暴露字段路径和错误提示。
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "请求参数校验失败"
    assert isinstance(body["data"], dict)
    fields = [item["field"] for item in body["data"]["errors"]]
    assert "role" in fields
    assert "do-not-echo-password" not in response.text


def test_unhandled_exception_returns_unified_500_without_details() -> None:
    """验证未处理异常返回统一 500 响应且不泄漏异常细节。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 构造包含异常路由的测试应用并注册统一异常处理器。
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/boom")
    async def boom() -> None:
        """触发未处理异常用于测试全局 500 处理器。

        参数:
            无。

        返回值:
            不会正常返回，固定抛出 RuntimeError。
        """
        # 1. 抛出带内部细节的异常，验证响应不泄漏该文本。
        raise RuntimeError("internal secret detail")

    # 2. 关闭测试客户端重新抛出异常的行为，读取真实 HTTP 响应。
    response = TestClient(test_app, raise_server_exceptions=False).get("/boom")

    # 3. 状态码和响应体为统一格式，且不包含内部异常文本。
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "服务器内部错误",
        "data": None,
    }
    assert "internal secret detail" not in response.text
