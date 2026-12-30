"""问答业务：会话隔离、调用 Agent、组装响应和 SSE 事件。"""

from __future__ import annotations

import json
import logging
import secrets
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.messages import MESSAGE_METADATA_KEY, build_user_message
from app.agent.state import ChatContext
from app.core.access import AccessScope
from app.core.schemas import ApiResponse, PageResult
from app.modules.chat.exceptions import (
    ChatGenerationError,
    ChatSessionDeleteError,
    SessionNotFoundError,
)
from app.modules.chat.repository import ChatSessionRepository
from app.modules.chat.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionMessage,
    ChatSessionSummary,
    Citation,
)
from app.modules.search.schemas import ImageRef
from app.observability.tracing import get_callback_handler, trace_span

logger = logging.getLogger(__name__)

# 流式生成失败时发送给前端的固定错误响应。
STREAM_ERROR_PAYLOAD = {
    "code": "INTERNAL_ERROR",
    "message": "服务器内部错误",
    "data": None,
}


def _build_trace_output(state: dict[str, Any]) -> dict[str, Any]:
    """构造写入 Langfuse trace 的结果摘要。

    参数:
        state: 问答 Agent 最终状态。

    返回值:
        包含回答、拒答、引用和图片标识的字典。
    """
    # 1. 只提取结果状态和引用/图片 ID，避免在 trace 中重复保存大段上下文。
    return {
        "intent": state.get("intent"),
        "answer": str(state.get("answer", "")),
        "refused": bool(state.get("refused", False)),
        "refusal_reason": state.get("refusal_reason"),
        "citation_parent_ids": [
            str(item.get("parent_id", ""))
            for item in state.get("citations", [])
            if item.get("parent_id")
        ],
        "image_ids": [
            str(item.get("image_id", ""))
            for item in state.get("images", [])
            if item.get("image_id")
        ],
    }


def _parse_message_created_at(raw_value: Any, fallback: datetime) -> datetime:
    """解析消息元数据中的创建时间，缺失或非法时回退会话时间。

    参数:
        raw_value: 消息元数据中的 created_at 原始值。
        fallback: 旧消息缺少元数据时使用的兜底时间。

    返回值:
        用于接口响应的消息创建时间。
    """
    # 1. 支持 datetime 和 ISO 字符串，无法解析时使用会话时间兜底。
    if isinstance(raw_value, datetime):
        return raw_value
    if isinstance(raw_value, str):
        try:
            return datetime.fromisoformat(raw_value)
        except ValueError:
            pass
    return fallback


def derive_session_title(question: str) -> str:
    """按前端 Mock 规则从首轮问题生成会话标题。

    参数:
        question: 会话首轮用户问题。

    返回值:
        合并空白并限制为最多 30 个字符的标题。
    """
    # 1. 合并连续空白，空问题使用默认标题，超长问题截断并追加省略号。
    single_line = " ".join(question.split())
    if not single_line:
        return "新对话"
    return f"{single_line[:30]}…" if len(single_line) > 30 else single_line


class ChatSessionService:
    """负责对话记录摘要的分页查询和问答成功后的元数据同步。"""

    def __init__(
        self,
        session: AsyncSession,
        repository: ChatSessionRepository | None = None,
    ) -> None:
        # 1. 保存请求级会话并创建默认仓储。
        self._session = session
        self._repository = repository or ChatSessionRepository(session)

    async def list_sessions(
        self,
        scope: AccessScope,
        user_id: int,
        page: int,
        page_size: int,
    ) -> PageResult[ChatSessionSummary]:
        """分页查询当前用户的对话记录摘要。

        参数:
            scope: 服务端登录态权限范围。
            user_id: 当前登录用户主键。
            page: 页码，从 1 开始。
            page_size: 每页条数。

        返回值:
            统一分页结构的会话摘要列表。
        """
        # 1. 只按当前租户和用户查询，按更新时间倒序分页并转换响应模型。
        total, sessions = await self._repository.list_by_owner(
            tenant_id=scope.tenant_id,
            user_id=user_id,
            page=page,
            page_size=page_size,
        )
        return PageResult[ChatSessionSummary](
            items=[ChatSessionSummary.model_validate(item) for item in sessions],
            page=page,
            page_size=page_size,
            total=total,
        )

    async def get_session_detail(
        self,
        agent: CompiledStateGraph,
        scope: AccessScope,
        user_id: int,
        session_id: str,
    ) -> ChatSessionDetail:
        """查询当前用户会话摘要并从 checkpointer 读取完整消息历史。

        参数:
            agent: 挂载 checkpointer 的编译后问答 Agent。
            scope: 服务端登录态权限范围。
            user_id: 当前登录用户主键。
            session_id: 待查询的会话 ID。

        返回值:
            包含摘要和按时间正序消息的会话详情。

        异常:
            SessionNotFoundError: 会话不存在、不属于当前用户或快照缺失。
        """
        # 1. 先通过摘要表校验会话归属，避免读取其他用户的 checkpointer 状态。
        session_row = await self._repository.get_by_owner(
            session_id=session_id,
            tenant_id=scope.tenant_id,
            user_id=user_id,
        )
        if session_row is None:
            raise SessionNotFoundError()

        # 2. 使用与问答一致的 thread_id 读取 checkpointer 最终状态。
        snapshot = await agent.aget_state(
            {"configurable": {"thread_id": f"{scope.tenant_id}:{user_id}:{session_id}"}}
        )
        values = snapshot.values if isinstance(snapshot.values, dict) else {}
        raw_messages = values.get("messages", [])
        if not raw_messages:
            logger.warning(
                "会话快照缺失 session_id=%s tenant_id=%s user_id=%s",
                session_id,
                scope.tenant_id,
                user_id,
            )
            raise SessionNotFoundError()

        # 3. 将状态消息转换为详情响应，助手消息优先读取随消息保存的本轮元数据。
        messages: list[ChatSessionMessage] = []
        for index, message in enumerate(raw_messages):
            if isinstance(message, HumanMessage):
                role = "user"
            elif isinstance(message, AIMessage):
                role = "assistant"
            else:
                continue
            metadata = message.additional_kwargs.get(MESSAGE_METADATA_KEY, {})
            if not isinstance(metadata, dict):
                metadata = {}
            fallback_time = session_row.created_at if role == "user" else session_row.updated_at
            created_at = _parse_message_created_at(metadata.get("created_at"), fallback_time)
            content = message.content if isinstance(message.content, str) else str(message.content)
            messages.append(
                ChatSessionMessage(
                    id=str(message.id or f"msg_{index}"),
                    role=role,
                    content=content,
                    created_at=created_at,
                    citations=(
                        [Citation.model_validate(item) for item in metadata.get("citations", [])]
                        if role == "assistant"
                        else []
                    ),
                    images=(
                        [ImageRef.model_validate(item) for item in metadata.get("images", [])]
                        if role == "assistant"
                        else []
                    ),
                    refused=bool(metadata.get("refused", False)) if role == "assistant" else False,
                    refusal_reason=metadata.get("refusal_reason") if role == "assistant" else None,
                    trace_id=metadata.get("trace_id") if role == "assistant" else None,
                )
            )

        # 4. 复用摘要字段并附加消息列表。
        summary = ChatSessionSummary.model_validate(session_row)
        return ChatSessionDetail(**summary.model_dump(), messages=messages)

    async def delete_session(
        self,
        agent: CompiledStateGraph,
        scope: AccessScope,
        user_id: int,
        session_id: str,
    ) -> None:
        """删除当前用户的会话摘要和 checkpointer 线程快照。

        参数:
            agent: 挂载 checkpointer 的编译后问答 Agent。
            scope: 服务端登录态权限范围。
            user_id: 当前登录用户主键。
            session_id: 待删除的会话 ID。

        返回值:
            无返回值；会话不存在或不属于当前用户时按幂等成功处理。
        """
        # 1. 先按当前租户和用户查询摘要，不存在或不属于当前用户时直接幂等返回。
        session_row = await self._repository.get_by_owner(
            session_id=session_id,
            tenant_id=scope.tenant_id,
            user_id=user_id,
        )
        if session_row is None:
            return

        # 2. 先删除 checkpointer 线程快照，失败时摘要仍然保留，便于重试。
        thread_id = f"{scope.tenant_id}:{user_id}:{session_id}"
        try:
            await agent.checkpointer.adelete_thread(thread_id)
        except Exception as exc:
            await self._session.rollback()
            logger.error(
                "会话快照删除失败 session_id=%s tenant_id=%s user_id=%s error_type=%s",
                session_id,
                scope.tenant_id,
                user_id,
                type(exc).__name__,
            )
            raise ChatSessionDeleteError() from exc

        # 3. 再删除摘要行并提交事务；失败时回滚并返回统一脱敏错误。
        try:
            await self._repository.delete_by_owner(
                session_id=session_id,
                tenant_id=scope.tenant_id,
                user_id=user_id,
            )
            await self._session.commit()
        except Exception as exc:
            await self._session.rollback()
            logger.error(
                "会话摘要删除失败 session_id=%s tenant_id=%s user_id=%s error_type=%s",
                session_id,
                scope.tenant_id,
                user_id,
                type(exc).__name__,
            )
            raise ChatSessionDeleteError() from exc

        # 4. 删除成功后只记录标识，不记录会话内容。
        logger.info(
            "会话已删除 session_id=%s tenant_id=%s user_id=%s",
            session_id,
            scope.tenant_id,
            user_id,
        )

    async def sync_after_answer(
        self,
        scope: AccessScope,
        user_id: int,
        session_id: str,
        state: dict[str, Any],
    ) -> None:
        """在问答成功后同步会话摘要和 trace 归属。

        参数:
            scope: 服务端登录态权限范围。
            user_id: 当前登录用户主键。
            session_id: 已完成本轮问答的会话 ID。
            state: Agent 最终状态，包含完整 messages 历史。

        返回值:
            无返回值。
        """
        # 1. 从完整历史消息中提取首轮问题和用户/助手消息总数。
        messages = state.get("messages", [])
        message_count = sum(isinstance(message, (HumanMessage, AIMessage)) for message in messages)
        if message_count == 0:
            return
        first_question = next(
            (
                message.content
                for message in messages
                if isinstance(message, HumanMessage) and isinstance(message.content, str)
            ),
            str(state.get("question", "")),
        )
        title = derive_session_title(first_question)
        trace_id = str(state.get("trace_id") or "").strip()

        # 2. 原子写入或更新元数据，并登记本轮 trace_id 归属供反馈接口校验。
        try:
            await self._repository.upsert(
                session_id=session_id,
                tenant_id=scope.tenant_id,
                user_id=user_id,
                title=title,
                message_count=message_count,
            )
            if trace_id:
                await self._repository.upsert_trace(
                    trace_id=trace_id,
                    tenant_id=scope.tenant_id,
                    user_id=user_id,
                    session_id=session_id,
                )
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise


class ChatService:
    """负责会话归属校验、调用唯一 Agent 并输出同步或流式问答结果。"""

    def __init__(
        self,
        agent: CompiledStateGraph,
        session: AsyncSession,
        session_service: ChatSessionService | None = None,
    ) -> None:
        # 1. 保存 lifespan 初始化的 Agent 和请求级数据库会话。
        self._agent = agent
        self._checkpointer = agent.checkpointer
        self._session = session
        self._session_service = session_service or ChatSessionService(session)

    async def prepare_session(
        self,
        request: ChatRequest,
        scope: AccessScope,
        user_id: int,
    ) -> str:
        """确定本轮会话 ID，并校验传入会话是否属于当前用户。

        参数:
            request: 已校验的问答请求。
            scope: 服务端根据登录用户构造的访问范围。
            user_id: 当前登录用户主键。

        返回值:
            本轮使用的会话 ID；未传时生成 UUID。

        异常:
            SessionNotFoundError: 传入的会话属于其他用户或租户。
        """
        # 1. 未传 session_id 时生成 UUID 作为新会话 ID。
        if request.session_id is None:
            return str(uuid4())

        # 2. 传入 session_id 时通过 checkpoint metadata 检查归属，未使用过时允许新建。
        async for item in self._checkpointer.alist(
            None, filter={"session_id": request.session_id}, limit=1
        ):
            metadata = item.metadata or {}
            if metadata.get("tenant_id") != scope.tenant_id or metadata.get("user_id") != user_id:
                raise SessionNotFoundError()
            return request.session_id
        return request.session_id

    async def answer(
        self,
        request: ChatRequest,
        scope: AccessScope,
        user_id: int,
        session_id: str,
    ) -> ChatResponse:
        """执行一次非流式问答。

        参数:
            request: 已校验的问答请求。
            scope: 服务端权限范围。
            user_id: 当前登录用户主键。
            session_id: 已完成归属校验的会话 ID。

        返回值:
            完整问答响应。

        异常:
            ChatGenerationError: 检索或模型调用失败时抛出。
        """
        # 1. 调用编译后的 Agent，checkpointer 自动加载并保存该 thread 的会话快照。
        trace_id = f"trace_{secrets.token_hex(8)}"
        callbacks = get_callback_handler()
        config = self._build_config(scope, user_id, session_id)
        if callbacks is not None:
            config["callbacks"] = [callbacks]
        try:
            with trace_span(
                trace_id=trace_id,
                name="chat",
                as_type="agent",
                input={"question": request.question},
                metadata={
                    "app_trace_id": trace_id,
                    "tenant_id": scope.tenant_id,
                    "role": scope.role,
                    "user_id": user_id,
                    "session_id": session_id,
                },
                user_id=f"{scope.tenant_id}:{user_id}",
                session_id=session_id,
                trace_name="chat",
                tags=["chat"],
                trace_metadata={
                    "app_trace_id": trace_id,
                    "tenant_id": scope.tenant_id,
                    "role": scope.role,
                },
            ) as observation:
                state = await self._agent.ainvoke(
                    await self._build_input(request, trace_id, config),
                    config=config,
                    context=self._build_context(scope, user_id, session_id),
                )
                observation.update(output=_build_trace_output(state))
        except Exception as exc:
            # 只记录异常类型和请求标识，不记录模型密钥、连接串或异常详情。
            logger.error(
                "问答生成失败 tenant_id=%s user_id=%s session_id=%s error_type=%s",
                scope.tenant_id,
                user_id,
                session_id,
                type(exc).__name__,
            )
            raise ChatGenerationError() from exc

        # 2. 同步会话摘要，记录脱敏摘要日志并把最终状态转换为接口响应。
        await self._sync_session_metadata(scope, user_id, session_id, state)
        self._log_completion(scope, user_id, session_id, state)
        return self._to_response(session_id, state)

    async def stream_answer(
        self,
        request: ChatRequest,
        scope: AccessScope,
        user_id: int,
        session_id: str,
    ) -> AsyncIterator[str]:
        """执行流式问答并产出 SSE 文本帧。

        参数:
            request: 已校验的问答请求。
            scope: 服务端权限范围。
            user_id: 当前登录用户主键。
            session_id: 已完成归属校验的会话 ID。

        返回值:
            依次产出 token、result 或 error 事件的异步生成器。
        """
        # 1. 逐事件消费 Agent 流：messages 提供业务生成增量，custom 提供闲聊增量，
        #    values 提供包含最终回答和会话状态的结果。
        final_state: dict[str, Any] = {}
        trace_id = f"trace_{secrets.token_hex(8)}"
        callbacks = get_callback_handler()
        config = self._build_config(scope, user_id, session_id)
        if callbacks is not None:
            config["callbacks"] = [callbacks]
        with trace_span(
            trace_id=trace_id,
            name="chat",
            as_type="agent",
            input={"question": request.question},
            metadata={
                "app_trace_id": trace_id,
                "tenant_id": scope.tenant_id,
                "role": scope.role,
                "user_id": user_id,
                "session_id": session_id,
            },
            user_id=f"{scope.tenant_id}:{user_id}",
            session_id=session_id,
            trace_name="chat",
            tags=["chat"],
            trace_metadata={
                "app_trace_id": trace_id,
                "tenant_id": scope.tenant_id,
                "role": scope.role,
            },
        ) as observation:
            try:
                async for mode, chunk in self._agent.astream(
                    await self._build_input(request, trace_id, config),
                    config=config,
                    context=self._build_context(scope, user_id, session_id),
                    stream_mode=["messages", "custom", "values"],
                ):
                    if mode == "messages":
                        message, metadata = chunk
                        if metadata.get("langgraph_node") != "generate":
                            continue
                        delta = message.content if isinstance(message.content, str) else ""
                        if delta:
                            payload = ApiResponse[dict[str, str]](data={"delta": delta})
                            yield _format_sse("token", payload.model_dump(mode="json"))
                    elif mode == "custom":
                        delta = (
                            chunk.get("delta", "")
                            if isinstance(chunk, dict) and chunk.get("type") == "chitchat_delta"
                            else ""
                        )
                        if isinstance(delta, str) and delta:
                            payload = ApiResponse[dict[str, str]](data={"delta": delta})
                            yield _format_sse("token", payload.model_dump(mode="json"))
                    elif mode == "values":
                        final_state = chunk
                        trace_id = str(chunk.get("trace_id", trace_id))
            except Exception as exc:
                # 2. 流开始后的异常只能通过 error 事件通知，不泄露内部异常信息；
                #    trace 由当前 span 记录错误类型，流内部已捕获不会向外抛出。
                observation.update(level="ERROR", status_message=type(exc).__name__)
                logger.error(
                    "问答流生成失败 trace_id=%s tenant_id=%s user_id=%s session_id=%s "
                    "error_type=%s",
                    trace_id or "-",
                    scope.tenant_id,
                    user_id,
                    session_id,
                    type(exc).__name__,
                )
                yield _format_sse("error", STREAM_ERROR_PAYLOAD)
                return

            # 3. 同步会话摘要，记录脱敏摘要日志并发送包含完整 ChatResponse 的 result 事件。
            await self._sync_session_metadata(scope, user_id, session_id, final_state)
            self._log_completion(scope, user_id, session_id, final_state)
            result = self._to_response(session_id, final_state)
            observation.update(output=_build_trace_output(final_state))
            payload = ApiResponse[ChatResponse](data=result)
            yield _format_sse("result", payload.model_dump(mode="json"))

    async def _build_input(
        self,
        request: ChatRequest,
        trace_id: str,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """构造 Agent 输入，并在失败或停止后重试时复用尚未回答的用户消息。"""
        # 1. 默认构造新的用户消息。
        message = build_user_message(request.question)

        # 2. 读取当前会话快照；最后一条恰为同一问题的未回答用户消息时复用原消息，
        #    避免 add_messages 追加重复的 HumanMessage 并导致会话消息数多算。
        snapshot = await self._agent.aget_state(config)
        existing = snapshot.values.get("messages", []) if isinstance(snapshot.values, dict) else []
        if existing:
            last_message = existing[-1]
            if isinstance(last_message, HumanMessage) and last_message.content == request.question:
                message = last_message

        return {
            "messages": [message],
            "question": request.question,
            "trace_id": trace_id,
        }

    def _build_context(self, scope: AccessScope, user_id: int, session_id: str) -> ChatContext:
        """构造请求级运行时上下文，由服务端注入权限范围、用户、会话 ID 和请求会话。"""
        # 1. 权限范围只来自服务端登录态，会话 ID 用于可选的模型会话请求头。
        return ChatContext(
            scope=scope,
            user_id=user_id,
            session_id=session_id,
            session=self._session,
        )

    @staticmethod
    def _build_config(scope: AccessScope, user_id: int, session_id: str) -> dict[str, Any]:
        """构造 Agent 调用配置：按租户和用户隔离 thread，并记录会话 metadata。"""
        # 1. thread_id 按租户和用户命名空间隔离，避免跨租户复用同一会话快照。
        return {
            "configurable": {
                "thread_id": f"{scope.tenant_id}:{user_id}:{session_id}",
            },
            "metadata": {
                "session_id": session_id,
                "tenant_id": scope.tenant_id,
                "user_id": user_id,
            },
        }

    async def _sync_session_metadata(
        self,
        scope: AccessScope,
        user_id: int,
        session_id: str,
        state: dict[str, Any],
    ) -> None:
        """同步会话摘要，写入失败只记录告警，不影响已经生成的回答。"""
        # 1. 摘要属于列表展示的辅助数据，失败时不泄露内部异常信息。
        try:
            await self._session_service.sync_after_answer(scope, user_id, session_id, state)
        except Exception as exc:
            logger.warning(
                "会话元数据同步失败 trace_id=%s session_id=%s tenant_id=%s user_id=%s "
                "error_type=%s",
                state.get("trace_id", "-"),
                session_id,
                scope.tenant_id,
                user_id,
                type(exc).__name__,
            )

    @staticmethod
    def _log_completion(
        scope: AccessScope,
        user_id: int,
        session_id: str,
        state: dict[str, Any],
    ) -> None:
        """记录不包含敏感信息的问答完成摘要日志。"""
        # 1. 只记录追踪标识、意图和结果计数，不记录问题原文或模型凭据。
        logger.info(
            "问答完成 trace_id=%s session_id=%s tenant_id=%s user_id=%s intent=%s "
            "refused=%s chitchat_count=%s citation_count=%s image_count=%s",
            state.get("trace_id", "-"),
            session_id,
            scope.tenant_id,
            user_id,
            state.get("intent", "unknown"),
            bool(state.get("refused", False)),
            int(state.get("chitchat_count", 0)),
            len(state.get("citations", [])),
            len(state.get("images", [])),
        )

    @staticmethod
    def _to_response(session_id: str, state: dict[str, Any]) -> ChatResponse:
        """把 Agent 最终状态转换为接口响应结构。"""
        # 1. 校验并组装引用、图片和拒答字段。
        return ChatResponse(
            session_id=session_id,
            answer=str(state.get("answer", "")),
            citations=[Citation.model_validate(item) for item in state.get("citations", [])],
            images=[ImageRef.model_validate(item) for item in state.get("images", [])],
            refused=bool(state.get("refused", False)),
            refusal_reason=state.get("refusal_reason"),
            trace_id=str(state.get("trace_id", "")),
        )


def _format_sse(event: str, payload: dict[str, Any]) -> str:
    """把事件名和统一响应数据编码为一条 SSE 文本帧。

    参数:
        event: 事件名 token / result / error。
        payload: 事件 data 对应的 JSON 字典。

    返回值:
        以空行结尾的 SSE 文本帧。
    """
    # 1. 使用 ensure_ascii=False 保留中文，事件与 data 各占一行并以空行分隔。
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
