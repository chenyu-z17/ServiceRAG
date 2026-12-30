"""uvicorn 事件循环工厂：为 psycopg 异步连接提供 SelectorEventLoop。"""

from __future__ import annotations

import asyncio


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """创建 SelectorEventLoop，兼容 Windows 下的 psycopg 异步连接。

    参数:
        无。

    返回值:
        供 uvicorn 使用的事件循环实例。
    """
    # 1. psycopg 异步连接不支持 Windows 默认的 ProactorEventLoop，统一使用 SelectorEventLoop。
    return asyncio.SelectorEventLoop()
