"""使用 uvicorn 运行 ServiceRAG：`uv run servicerag` 或 `uv run python -m app`。"""

from __future__ import annotations

import uvicorn

from app.core.config import get_settings


def main() -> None:
    """根据配置启动 uvicorn 服务。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 读取配置并启动 uvicorn 服务；指定 SelectorEventLoop 兼容 psycopg 异步连接。
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=settings.app.reload,
        loop="app.core.loop:selector_loop_factory",
    )


if __name__ == "__main__":
    main()
