"""离线评测 HTTP 接口。"""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiResponse, PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.eval.dataset import ALL_EVAL_CATEGORIES
from app.modules.eval.exceptions import EvalUnavailableError
from app.modules.eval.runner import EvalRunner
from app.modules.eval.schemas import (
    EvalRunAccepted,
    EvalRunDetail,
    EvalRunRequest,
    EvalRunSummary,
)
from app.modules.eval.service import EvalService

router = APIRouter(prefix="/api/v1/eval", tags=["eval"])


@router.post(
    "/run",
    response_model=ApiResponse[EvalRunAccepted],
    status_code=status.HTTP_202_ACCEPTED,
    summary="触发离线评测",
)
async def trigger_eval(
    request: EvalRunRequest,
    http_request: Request,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[EvalRunAccepted]:
    """创建评测批次并在后台执行 80 条评测集。

    参数:
        request: 已校验的评测请求。
        http_request: 当前 HTTP 请求，用于读取应用级 Agent、检索器和任务集合。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的评测批次受理结果，HTTP 状态码 202。
    """
    # 1. 读取 lifespan 初始化的 Agent 和检索器，缺失时返回 503 且不创建批次。
    agent = getattr(http_request.app.state, "agent", None)
    retriever = getattr(http_request.app.state, "retriever", None)
    if agent is None or retriever is None:
        raise EvalUnavailableError()

    # 2. 权限校验、批次落库和用例数计算由服务层完成。
    result = await EvalService(session).create_run(current_user.scope, request)

    # 3. 创建后台任务执行评测，并把任务引用保存在 app.state 防止被垃圾回收。
    categories = request.categories or list(ALL_EVAL_CATEGORIES)
    runner = EvalRunner(
        run_id=result.run_id,
        categories=categories,
        k=request.k,
        agent=agent,
    )
    task = asyncio.create_task(runner.run())
    tasks: set[asyncio.Task[None]] | None = getattr(http_request.app.state, "eval_tasks", None)
    if tasks is None:
        tasks = set()
        http_request.app.state.eval_tasks = tasks
    tasks.add(task)
    task.add_done_callback(tasks.discard)

    return ApiResponse[EvalRunAccepted](data=result)


@router.get(
    "/runs",
    response_model=ApiResponse[PageResult[EvalRunSummary]],
    summary="评测记录列表",
)
async def list_eval_runs(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1, le=10_000, description="页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最多 100")] = 20,
) -> ApiResponse[PageResult[EvalRunSummary]]:
    """分页返回评测批次摘要列表。

    参数:
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。
        page: 页码，默认 1，最大 10000。
        page_size: 每页条数，默认 20，最大 100。

    返回值:
        统一响应包装的评测批次摘要分页结果。
    """
    # 1. 调用服务校验平台管理员身份并分页查询。
    result = await EvalService(session).list_runs(
        current_user.scope,
        page=page,
        page_size=page_size,
    )
    return ApiResponse[PageResult[EvalRunSummary]](data=result)


@router.get(
    "/runs/{run_id}",
    response_model=ApiResponse[EvalRunDetail],
    summary="查询评测结果",
)
async def get_eval_run(
    run_id: str,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ApiResponse[EvalRunDetail]:
    """查询单个评测批次的执行状态与汇总指标。

    参数:
        run_id: 评测批次 ID。
        current_user: 认证依赖加载的当前用户和服务端权限范围。
        session: 请求级 PostgreSQL 异步会话。

    返回值:
        统一响应包装的评测批次详情；不存在返回 404。
    """
    # 1. 调用服务校验平台管理员身份并查询批次详情。
    result = await EvalService(session).get_run(current_user.scope, run_id)
    return ApiResponse[EvalRunDetail](data=result)
