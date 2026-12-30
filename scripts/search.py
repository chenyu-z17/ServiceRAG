"""检索测试脚本：登录获取权限后执行 ACL 过滤、hybrid search、重排和父块回查。

运行方式：
    uv run python scripts/search.py --username agent-tenant-a --password "演示密码" \
        --query "如何排查 429 错误"
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# 保证直接运行脚本时能导入项目根目录下的 app 包。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.rag as rag  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.core.security import decode_access_token_claims  # noqa: E402
from app.infra.database import (  # noqa: E402
    close_database,
    get_session_factory,
    init_database,
)
from app.modules.auth.schemas import LoginRequest  # noqa: E402
from app.modules.auth.service import AuthService, CurrentUser  # noqa: E402

logger = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    """构建检索脚本的命令行参数解析器。

    参数:
        无。

    返回值:
        构建完成的 argparse 解析器。
    """
    # 1. 注册登录账号、密码、查询文本和检索数量参数，不再接受租户和角色直传。
    parser = argparse.ArgumentParser(
        prog="servicerag-search",
        description="ServiceRAG 检索测试：登录认证 + hybrid search + SiliconFlow 重排 + 父块回查",
    )
    parser.add_argument("--username", required=True, help="登录用户名或邮箱")
    parser.add_argument("--password", required=True, help="登录密码，仅用于本地调试")
    parser.add_argument("--query", required=True, help="用户查询文本")
    parser.add_argument(
        "--k", type=int, default=None, help="返回父块数量，默认读取 MODEL__RERANK__TOP_N"
    )
    parser.add_argument("--fetch-k", type=int, default=30, help="hybrid 每路预召回数量")
    return parser


async def _authenticate(username: str, password: str) -> CurrentUser:
    """复用登录接口逻辑登录，再按 JWT 从数据库构造当前用户权限上下文。

    参数:
        username: 登录用户名或邮箱。
        password: 登录密码。

    返回值:
        包含租户、角色和可用版本的 CurrentUser。
    """
    # 1. 校验账号密码并签发访问令牌，模拟登录接口的完整行为。
    async with get_session_factory()() as session:
        service = AuthService(session)
        response = await service.login(LoginRequest(username=username, password=password))

    # 2. 校验 JWT 并用 sub 和 token_version 回查数据库，模拟后续请求的认证依赖。
    claims = decode_access_token_claims(response.access_token)
    async with get_session_factory()() as session:
        return await AuthService(session).authenticate(claims.user_id, claims.token_version)


async def run_search(
    query: str,
    username: str,
    password: str,
    k: int | None,
    fetch_k: int,
) -> int:
    """登录后执行一次带 ACL 的检索并打印父块结果。

    参数:
        query: 用户查询文本。
        username: 登录用户名或邮箱。
        password: 登录密码。
        k: 返回父块数量；None 表示使用配置默认值。
        fetch_k: hybrid 预召回数量。

    返回值:
        进程退出码：0 表示检索成功，1 表示没有检索结果或权限不足。
    """
    # 1. 初始化数据库和 RAG 组件。
    init_database()
    try:
        rag.init_rag()
        search_retriever = rag.retriever
        if search_retriever is None:
            raise RuntimeError("RAG 检索器尚未初始化")

        # 2. 通过登录态获取服务端权限范围，不再信任调用方直传的租户和角色。
        current_user = await _authenticate(username, password)
        results = await search_retriever.retrieve(
            query=query,
            scope=current_user.scope,
            k=k,
            fetch_k=fetch_k,
        )

        # 3. 输出登录身份和检索结果摘要。
        if not results:
            print("没有符合当前租户和角色权限的检索结果。")
            return 1
        editions = ", ".join(current_user.editions)
        print(
            f"查询：{query}\n租户：{current_user.tenant_id} 角色：{current_user.role} "
            f"版本：{editions} 返回父块：{len(results)}"
        )
        for index, item in enumerate(results, start=1):
            parent = item.parent
            heading = " > ".join(parent.heading_path) or "(root)"
            preview = " ".join(parent.content.split())[:120]
            print(
                f"[{index}] score={item.score:.4f} parent_id={parent.parent_id} "
                f"doc_id={parent.doc_id} heading={heading!r} images={len(parent.image_ids)}"
            )
            print(f"    child_id={item.child_id} | {preview}")
        return 0
    finally:
        # 4. 关闭 Milvus 客户端和数据库连接池。
        rag.close_rag()
        await close_database()


def main(argv: list[str] | None = None) -> int:
    """检索脚本入口。

    参数:
        argv: 命令行参数列表；None 表示使用 sys.argv。

    返回值:
        进程退出码：0 表示成功，1 表示失败。
    """
    # 1. 解析命令行参数并初始化日志。
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log)

    # 2. 运行异步登录和检索并统一处理异常。
    try:
        return asyncio.run(
            run_search(args.query, args.username, args.password, args.k, args.fetch_k)
        )
    except Exception:
        logger.exception("检索执行失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
