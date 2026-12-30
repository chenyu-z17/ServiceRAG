from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain.chat_models import init_chat_model
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langfuse import Langfuse
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import Field, ValidationError

import app.observability.tracing as tracing_module
from app.agent import build_chat_agent
from app.agent.graph import parse_evidence_judgment
from app.agent.llm import bind_session_llm
from app.agent.messages import MESSAGE_METADATA_KEY
from app.agent.prompts import (
    CHITCHAT_LIMIT_ANSWER,
    GREETING_ANSWER,
    REFUSAL_ANSWER,
)
from app.core.access import AccessScope
from app.core.config import clear_settings_cache
from app.core.exception_handlers import register_exception_handlers
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.chat.exceptions import (
    ChatGenerationError,
    SessionNotFoundError,
)
from app.modules.chat.models import ChatSession
from app.modules.chat.router import router as chat_router
from app.modules.chat.schemas import ChatRequest
from app.modules.chat.service import ChatService, ChatSessionService, derive_session_title
from app.rag.models import DocumentImage, ImageAsset, ParentChunk
from app.rag.retriever import RetrievedParent

# 测试用 JWT 密钥，长度满足配置校验要求。
TEST_JWT_SECRET = "unit-chat-secret-vkxq-pmwk-dzur-ayqx-fjdc-76-bwqtn"

# 测试使用固定的服务端权限范围。
TEST_SCOPE = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))


@pytest.fixture(autouse=True)
def chat_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """为问答测试注入确定性的配置并清理配置缓存。

    参数:
        monkeypatch: pytest 环境变量修改工具。

    返回值:
        无（yield 后清理配置缓存）。
    """
    # 1. 覆盖 JWT 密钥与重排 TOP_N，避免测试依赖本机 .env。
    monkeypatch.setenv("AUTH__JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setenv("MODEL__RERANK__TOP_N", "8")
    clear_settings_cache()
    yield
    # 2. 测试结束后清理配置缓存，避免影响其他测试。
    clear_settings_cache()


def _make_parent(
    parent_id: str = "sop-a#p000",
    doc_id: str = "sop-a",
    *,
    content: str = "正文内容 ![截图](../images/secret.png)",
    title: str = "429 排查",
) -> ParentChunk:
    """构造不依赖数据库的父块测试对象。

    参数:
        parent_id: 父块 ID。
        doc_id: 所属文档 ID。
        content: 父块 Markdown 正文。
        title: 父块标题。

    返回值:
        未持久化的 ParentChunk ORM 对象。
    """
    # 1. 填充检索和响应所需的全部字段。
    return ParentChunk(
        parent_id=parent_id,
        doc_id=doc_id,
        parent_index=0,
        heading_path=["运行限制", "429"],
        title=title,
        content=content,
        char_count=len(content),
        content_hash="parent-hash",
        source_url="https://docs.example.com/429",
        edition="cloud",
        topic="运行限制",
        tenant_scope="tenant-a",
        acl_groups=["agent", "admin"],
        image_ids=[],
    )


def _make_retrieved(
    parent: ParentChunk | None = None,
    *,
    child_text: str = "区分月度运行次数与每分钟请求数",
    source_type: str = "sop",
) -> RetrievedParent:
    """构造检索器返回的父块命中结果。

    参数:
        parent: 父块对象；None 时使用默认父块。
        child_text: 命中子块文本。
        source_type: 所属文档来源类型。

    返回值:
        RetrievedParent 测试对象。
    """
    # 1. 组装父块、得分、最佳子块和来源类型。
    chunk = parent or _make_parent()
    return RetrievedParent(
        parent=chunk,
        score=0.95,
        child_id=f"{chunk.parent_id}#c01",
        child_text=child_text,
        source_type=source_type,
    )


def _make_asset(image_id: str) -> ImageAsset:
    """构造图片资产测试对象。

    参数:
        image_id: 图片资产 ID。

    返回值:
        未持久化的 ImageAsset ORM 对象。
    """
    # 1. 存储 key 使用内部相对路径，用于验证不会出现在响应和提示词中。
    return ImageAsset(
        image_id=image_id,
        storage_key=f"internal-folder/{image_id}.png",
        mime_type="image/png",
        file_size=128,
        sha256="a" * 64,
        width=10,
        height=10,
        status="active",
        asset_metadata={},
    )


def _make_binding(
    parent_id: str,
    order_index: int,
    asset: ImageAsset,
) -> tuple[DocumentImage, ImageAsset]:
    """构造父块图片绑定与资产的联表结果行。

    参数:
        parent_id: 父块 ID。
        order_index: 图片顺序。
        asset: 图片资产对象。

    返回值:
        (DocumentImage, ImageAsset) 元组。
    """
    # 1. 组装绑定记录并保留图片资产引用。
    binding = DocumentImage(
        doc_id="sop-a",
        parent_id=parent_id,
        image_id=asset.image_id,
        order_index=order_index,
        alt_text="429 截图",
        caption="错误提示示例",
        heading_path=[],
        binding_metadata={},
    )
    return binding, asset


class _FakeScalars:
    """模拟 SQLAlchemy ScalarResult 的最小方法集。"""

    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        """返回预设的标量结果行。"""
        # 1. 返回浅拷贝，避免调用方修改测试数据。
        return list(self._rows)


class _FakeResult:
    """模拟 SQLAlchemy Result 的最小方法集。"""

    def __init__(
        self,
        rows: list[Any] | None = None,
        *,
        scalar: Any = None,
    ) -> None:
        self._rows = list(rows or [])
        self._scalar = scalar

    def all(self) -> list[Any]:
        """返回预设的结果行。"""
        # 1. 返回浅拷贝，避免调用方修改测试数据。
        return list(self._rows)

    def scalars(self) -> _FakeScalars:
        """返回预设行的标量包装。"""
        # 1. 列表查询直接使用行对象作为标量结果。
        return _FakeScalars(self._rows)

    def scalar_one(self) -> Any:
        """返回预设统计值或第一行。"""
        # 1. 统计查询优先返回显式 scalar，否则返回第一行。
        return self._scalar if self._scalar is not None else self._rows[0]

    def scalar_one_or_none(self) -> Any:
        """返回预设标量或第一行，空结果返回 None。"""
        # 1. 单条查询没有结果时返回 None，供详情接口判断 404。
        if self._scalar is not None:
            return self._scalar
        return self._rows[0] if self._rows else None


class _FakeSession:
    """提供图片查询和会话元数据写入所需最小能力的数据库会话替身。"""

    def __init__(
        self,
        rows: list[tuple[DocumentImage, ImageAsset]] | None = None,
        *,
        results: list[_FakeResult] | None = None,
    ) -> None:
        self.rows = list(rows or [])
        self.results = list(results or [])
        self.statements: list[Any] = []
        self.committed = 0
        self.rolled_back = 0

    async def execute(self, statement: Any) -> _FakeResult:
        """记录 SQL 语句并按队列或默认行返回结果。"""
        # 1. 列表查询等场景使用预设结果队列，其余场景返回图片绑定查询结果。
        self.statements.append(statement)
        if self.results:
            return self.results.pop(0)
        return _FakeResult(self.rows)

    async def commit(self) -> None:
        """模拟事务提交。"""
        # 1. 记录提交次数，不做真实数据库操作。
        self.committed += 1

    async def rollback(self) -> None:
        """模拟事务回滚。"""
        # 1. 记录回滚次数，不做真实数据库操作。
        self.rolled_back += 1


class _FakeChatSessionRepository:
    """记录会话摘要和 trace 归属写入调用的仓储替身。"""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.upsert_calls: list[dict[str, Any]] = []
        self.trace_calls: list[dict[str, Any]] = []

    async def upsert(self, **kwargs: Any) -> None:
        """记录元数据写入参数；按需抛出预设异常。"""
        # 1. 模拟写入失败或保存调用参数。
        if self.error is not None:
            raise self.error
        self.upsert_calls.append(kwargs)

    async def upsert_trace(self, **kwargs: Any) -> None:
        """记录 trace 归属写入参数；按需抛出预设异常。"""
        # 1. 与摘要写入共享失败开关并保存调用参数。
        if self.error is not None:
            raise self.error
        self.trace_calls.append(kwargs)


class _FakeRetriever:
    """记录调用参数并可注入异常的检索器替身。"""

    def __init__(
        self,
        results: list[RetrievedParent] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.results = list(results or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def retrieve(
        self,
        query: str,
        *,
        scope: AccessScope,
        k: int | None = None,
        fetch_k: int = 30,
    ) -> list[RetrievedParent]:
        """记录单查询检索参数并返回预设结果或抛出预设异常。"""
        # 1. 单查询复用多查询替身，保持测试断言字段兼容。
        return await self.retrieve_multi([query], scope=scope, k=k, fetch_k=fetch_k)

    async def retrieve_multi(
        self,
        queries: list[str],
        *,
        scope: AccessScope,
        k: int | None = None,
        fetch_k: int = 30,
    ) -> list[RetrievedParent]:
        """记录多查询检索参数并返回预设结果或抛出预设异常。"""
        # 1. 保存原始查询、拆分查询和服务端权限范围，按需抛出异常。
        self.calls.append(
            {
                "query": queries[0] if queries else "",
                "queries": list(queries),
                "scope": scope,
                "k": k,
                "fetch_k": fetch_k,
            }
        )
        if self.error is not None:
            raise self.error
        return list(self.results)


class _RoutingChatModel(GenericFakeChatModel):
    """按系统提示词区分意图分类、闲聊和业务生成的假模型。"""

    intent: str = "business"
    classify_error: bool = False
    evidence_result: str = "sufficient"
    evidence_error: bool = False
    rewrite_result: str | None = None
    rewrite_error: bool = False
    business_fail_times: int = 0
    business_answers: list[str] = Field(default_factory=list)
    chitchat_answers: list[str] = Field(default_factory=list)
    classify_calls: list[list[BaseMessage]] = Field(default_factory=list)
    rewrite_calls: list[list[BaseMessage]] = Field(default_factory=list)
    evidence_calls: list[list[BaseMessage]] = Field(default_factory=list)
    chitchat_calls: list[list[BaseMessage]] = Field(default_factory=list)
    business_calls: list[list[BaseMessage]] = Field(default_factory=list)
    business_index: int = 0
    chitchat_index: int = 0

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> Any:
        """按系统提示词识别调用类型，记录输入消息并返回对应回答。"""
        # 1. 通过 system prompt 区分意图分类、闲聊子 agent 和业务生成。
        system_text = str(messages[0].content) if messages and messages[0].type == "system" else ""
        if "意图分类器" in system_text:
            self.classify_calls.append(list(messages))
            if self.classify_error:
                raise RuntimeError("classifier unavailable")
            content = self.intent
        elif "检索查询改写器" in system_text:
            self.rewrite_calls.append(list(messages))
            if self.rewrite_error:
                raise RuntimeError("rewrite unavailable")
            content = self.rewrite_result or str(messages[-1].content)
        elif "证据判断器" in system_text:
            self.evidence_calls.append(list(messages))
            if self.evidence_error:
                raise RuntimeError("evidence judge unavailable")
            content = self.evidence_result
        elif "闲聊模式" in system_text:
            self.chitchat_calls.append(list(messages))
            if self.chitchat_index < len(self.chitchat_answers):
                content = self.chitchat_answers[self.chitchat_index]
            else:
                content = f"闲聊回复{self.chitchat_index + 1}"
            self.chitchat_index += 1
        else:
            self.business_calls.append(list(messages))
            if self.business_fail_times > 0:
                self.business_fail_times -= 1
                raise RuntimeError("business model unavailable")
            if self.business_index < len(self.business_answers):
                content = self.business_answers[self.business_index]
            else:
                content = "默认回答 [1]"
            self.business_index += 1

        # 2. 返回单条 AIMessage，由父类流式逻辑按空白拆分 token。
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])


def _make_llm(
    *answers: str,
    intent: str = "business",
    chitchat_answers: list[str] | None = None,
    classify_error: bool = False,
    evidence_result: str = "sufficient",
    evidence_error: bool = False,
    rewrite_result: str | None = None,
    rewrite_error: bool = False,
    business_fail_times: int = 0,
) -> _RoutingChatModel:
    """构造按意图路由返回预设回答的假对话模型。

    参数:
        answers: 业务生成每次调用的回答文本。
        intent: 意图分类模型返回的标签。
        chitchat_answers: 闲聊 agent 每次调用的回答文本。
        classify_error: 是否模拟意图分类调用异常。
        evidence_result: 证据判断模型返回的标签。
        evidence_error: 是否模拟证据判断调用异常。
        rewrite_result: 查询改写模型返回的多行查询；None 时回显原始问题。
        rewrite_error: 是否模拟查询改写调用异常。

    返回值:
        可直接注入 LangGraph 节点的假模型。
    """
    # 1. 使用空迭代器满足父类字段要求，回答逻辑由 _generate 路由决定。
    return _RoutingChatModel(
        messages=iter([]),
        intent=intent,
        classify_error=classify_error,
        evidence_result=evidence_result,
        evidence_error=evidence_error,
        rewrite_result=rewrite_result,
        rewrite_error=rewrite_error,
        business_fail_times=business_fail_times,
        business_answers=list(answers),
        chitchat_answers=list(chitchat_answers or []),
    )


def _make_agent(
    *,
    retriever: _FakeRetriever | None = None,
    llm: GenericFakeChatModel | None = None,
    saver: InMemorySaver | None = None,
    session: _FakeSession | None = None,
) -> tuple[Any, ChatService, InMemorySaver]:
    """构造带内存 checkpointer 的 Agent 与问答服务。

    参数:
        retriever: 检索器替身；None 时使用无结果替身。
        llm: 对话模型替身；None 时使用单条回答替身。
        saver: 会话 checkpointer；None 时创建新的 InMemorySaver。
        session: 数据库会话替身；None 时使用空结果替身。

    返回值:
        (编译后的 Agent, ChatService, checkpointer) 三元组。
    """
    # 1. 组装假依赖并编译挂载内存 checkpointer 的 Agent。
    fake_retriever = retriever or _FakeRetriever([])
    fake_llm = llm or _make_llm("默认回答 [1]")
    checkpointer = saver or InMemorySaver()
    agent = build_chat_agent(
        checkpointer=checkpointer,
        retriever=fake_retriever,
        llm=fake_llm,
    )
    # 2. 创建使用同一数据库会话替身的问答服务。
    service = ChatService(agent, session if session is not None else _FakeSession())
    return agent, service, checkpointer


def _make_current_user(user_id: int = 2) -> CurrentUser:
    """构造当前登录用户测试对象。

    参数:
        user_id: 用户主键。

    返回值:
        当前用户上下文。
    """
    # 1. 权限范围仅来自服务端当前用户上下文。
    return CurrentUser(
        user_id=user_id,
        username=f"agent-{user_id}",
        email=f"agent-{user_id}@example.com",
        display_name=f"Agent {user_id}",
        avatar_key=None,
        tenant_id="tenant-a",
        role="agent",
        editions=("cloud",),
    )


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    """解析 SSE 响应文本为 (事件名, data) 列表。

    参数:
        body: 完整 SSE 响应文本。

    返回值:
        按顺序排列的事件列表。
    """
    # 1. 每个事件块由 event 行、data 行和空行组成。
    events: list[tuple[str, dict[str, Any]]] = []
    for block in body.strip().split("\n\n"):
        lines = block.splitlines()
        event = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))
        events.append((event, data))
    return events


def _build_client(
    agent: Any | None = None,
    *,
    user_id: int = 2,
    session: _FakeSession | None = None,
    override_auth: bool = True,
) -> TestClient:
    """构造只挂载问答路由的轻量 FastAPI 测试客户端。

    参数:
        agent: 存入 test_app.state.agent 的问答 Agent；None 时不设置。
        user_id: 覆盖认证依赖时返回的当前用户主键。
        session: 请求使用的数据库会话替身。
        override_auth: 是否覆盖当前用户依赖。

    返回值:
        问答接口测试客户端。
    """
    # 1. 创建独立应用并注册统一异常处理器和问答路由。
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(chat_router)
    if agent is not None:
        test_app.state.agent = agent

    async def fake_current_user() -> CurrentUser:
        """返回预设的当前登录用户。"""
        return _make_current_user(user_id)

    async def fake_session() -> AsyncIterator[Any]:
        """产出预设的数据库会话替身。"""
        # 1. 避免测试连接真实 PostgreSQL。
        yield session if session is not None else _FakeSession()

    # 2. 覆盖请求级数据库会话，按需覆盖当前用户依赖。
    test_app.dependency_overrides[get_session] = fake_session
    if override_auth:
        test_app.dependency_overrides[get_current_user] = fake_current_user
    return TestClient(test_app)


def test_chat_request_validates_question_session_id_and_extra_fields() -> None:
    """验证问答请求的去空白、长度约束和额外字段拒绝规则。"""
    # 1. 问题去空白，空字符串 session_id 视为未传，stream 默认 False。
    request = ChatRequest(question="  如何排查 429？  ", session_id="")
    assert request.question == "如何排查 429？"
    assert request.session_id is None
    assert request.stream is False

    # 2. session_id 去除首尾空白。
    assert ChatRequest(question="问题", session_id="  chat-1  ").session_id == "chat-1"

    # 3. 空问题、纯空白问题、纯空白 session_id、超长或非 ASCII 字符 session_id 均校验失败。
    for payload in (
        {"question": ""},
        {"question": "   "},
        {"question": "问题", "session_id": "   "},
        {"question": "问题", "session_id": "x" * 65},
        {"question": "问题", "session_id": "会话-1"},
        {"question": "问题", "session_id": "bad:id"},
    ):
        with pytest.raises(ValidationError):
            ChatRequest.model_validate(payload)

    # 4. 不允许客户端提交 tenant_id 等权限字段。
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"question": "问题", "tenant_id": "tenant-b"})


async def test_chat_service_generates_uuid_and_persists_history() -> None:
    """验证自动生成 UUID、引用与图片组装、多轮历史和提示词脱敏。"""
    # 1. 准备两条回答、父块图片绑定和记录调用的模型。
    asset = _make_asset("img_429")
    session = _FakeSession([_make_binding("sop-a#p000", 0, asset)])
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("第一轮回答 [1]", "第二轮回答 [1]")
    agent, service, checkpointer = _make_agent(
        retriever=retriever,
        llm=llm,
        session=session,
    )

    # 2. 第一轮不传 session_id，服务端生成 UUID 并返回完整结果。
    generated = await service.prepare_session(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2)
    assert str(UUID(generated)) == generated

    first = await service.answer(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, generated)
    assert first.answer == "第一轮回答 [1]"
    assert first.refused is False
    assert first.refusal_reason is None
    assert first.trace_id.startswith("trace_")
    assert len(first.citations) == 1
    assert first.citations[0].index == 1
    assert first.citations[0].parent_id == "sop-a#p000"
    assert first.citations[0].quote == "区分月度运行次数与每分钟请求数"
    assert first.citations[0].heading_path == ["运行限制", "429"]
    assert [image.image_id for image in first.images] == ["img_429"]
    assert first.images[0].url == "/api/v1/images/img_429"
    assert first.images[0].parent_id == "sop-a#p000"

    # 3. 检索只使用服务端权限范围，提示词包含编号证据和占位图片，不泄露本地路径。
    assert retriever.calls[0]["query"] == "如何排查 429？"
    assert retriever.calls[0]["scope"] == TEST_SCOPE
    system_prompt = str(llm.business_calls[0][0].content)
    assert "[1] 429 排查" in system_prompt
    assert "[图片：截图]" in system_prompt
    assert "../images/secret.png" not in system_prompt
    assert len(llm.classify_calls) == 1

    # 4. 第二轮复用同一 session_id，模型输入包含上一轮历史，checkpointer 保存 4 条消息。
    second = await service.answer(ChatRequest(question="继续说明"), TEST_SCOPE, 2, generated)
    assert second.answer == "第二轮回答 [1]"
    second_call_contents = [str(message.content) for message in llm.business_calls[1][1:]]
    assert len(llm.classify_calls) == 2
    assert "如何排查 429？" in second_call_contents
    assert "第一轮回答 [1]" in second_call_contents
    assert "继续说明" in second_call_contents

    config = {"configurable": {"thread_id": f"tenant-a:2:{generated}"}}
    snapshot = await agent.aget_state(config)
    assert [message.type for message in snapshot.values["messages"]] == [
        "human",
        "ai",
        "human",
        "ai",
    ]
    stored = []
    async for item in checkpointer.alist(None, filter={"session_id": generated}, limit=10):
        stored.append(item)
    assert stored
    assert stored[0].metadata["tenant_id"] == "tenant-a"
    assert stored[0].metadata["user_id"] == 2


async def test_chat_filters_citations_and_images_by_answer_markers() -> None:
    """验证只保留回答实际引用的引用、图片，并把引用重排为连续编号。"""
    # 1. 准备两个检索父块和各自图片，模型只引用第二条并夹带一个不存在的编号。
    first_asset = _make_asset("img_first")
    second_asset = _make_asset("img_second")
    second_parent = _make_parent(
        parent_id="sop-a#p001",
        content="限流说明正文 ![截图](../images/second.png)",
        title="限流说明",
    )
    session = _FakeSession(
        [
            _make_binding("sop-a#p000", 0, first_asset),
            _make_binding("sop-a#p001", 0, second_asset),
        ]
    )
    retriever = _FakeRetriever(
        [
            _make_retrieved(),
            _make_retrieved(second_parent, child_text="每分钟请求数超过限制会返回 429"),
        ]
    )
    llm = _make_llm("只依据第二条说明 [2][99]")
    agent, service, _ = _make_agent(retriever=retriever, llm=llm, session=session)

    # 2. 原编号 2 重排为 1，未知编号 99 保留；只返回第二条 citation 及其图片。
    result = await service.answer(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "filter-1")
    assert result.answer == "只依据第二条说明 [1][99]"
    assert [citation.index for citation in result.citations] == [1]
    assert result.citations[0].parent_id == "sop-a#p001"
    assert [image.image_id for image in result.images] == ["img_second"]
    assert result.images[0].parent_id == "sop-a#p001"

    # 3. checkpointer 中助手消息正文和元数据与接口结果保持一致，供会话详情读取。
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:filter-1"}})
    message = snapshot.values["messages"][-1]
    assert message.content == "只依据第二条说明 [1][99]"
    metadata = message.additional_kwargs[MESSAGE_METADATA_KEY]
    assert [item["index"] for item in metadata["citations"]] == [1]
    assert [item["image_id"] for item in metadata["images"]] == ["img_second"]


async def test_chat_renumbers_citations_by_first_appearance() -> None:
    """验证按引用标记首次出现顺序编号，重复引用复用同一新编号。"""
    # 1. 准备三个检索父块，模型先引用旧 3 再引用旧 1，旧 2 未被引用。
    parents = [
        _make_parent(parent_id="sop-a#p000", title="第一条"),
        _make_parent(parent_id="sop-a#p001", title="第二条"),
        _make_parent(parent_id="sop-a#p002", title="第三条"),
    ]
    retriever = _FakeRetriever([_make_retrieved(parent) for parent in parents])
    llm = _make_llm("先看第三条 [3]，再看第一条 [1]，最后重复第三条 [3]")
    agent, service, _ = _make_agent(retriever=retriever, llm=llm)

    # 2. 旧编号 3 变为 1、旧编号 1 变为 2，回答和会话快照同步改写。
    result = await service.answer(ChatRequest(question="整理步骤"), TEST_SCOPE, 2, "renumber-1")
    assert result.answer == "先看第三条 [1]，再看第一条 [2]，最后重复第三条 [1]"
    assert [citation.index for citation in result.citations] == [1, 2]
    assert [citation.parent_id for citation in result.citations] == [
        "sop-a#p002",
        "sop-a#p000",
    ]
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:renumber-1"}})
    stored_message = snapshot.values["messages"][-1]
    assert stored_message.content == result.answer
    metadata = stored_message.additional_kwargs[MESSAGE_METADATA_KEY]
    assert [item["index"] for item in metadata["citations"]] == [1, 2]


async def test_chat_stream_filters_result_citations_and_images_by_markers() -> None:
    """验证流式最终 result 事件同样过滤引用、重排编号并返回对应图片。"""
    # 1. 准备两个父块图片，模型只引用第二条。
    first_asset = _make_asset("img_first")
    second_asset = _make_asset("img_second")
    second_parent = _make_parent(parent_id="sop-a#p001", title="限流说明")
    session = _FakeSession(
        [
            _make_binding("sop-a#p000", 0, first_asset),
            _make_binding("sop-a#p001", 0, second_asset),
        ]
    )
    retriever = _FakeRetriever([_make_retrieved(), _make_retrieved(second_parent)])
    _, service, _ = _make_agent(
        retriever=retriever,
        llm=_make_llm("流式只引用第二条 [2]"),
        session=session,
    )
    request = ChatRequest(question="如何排查 429？", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)

    # 2. 最终 result 事件把旧 2 重排为 1，并只返回第二张图片。
    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]
    events = _parse_sse("".join(frames))
    assert events[-1][0] == "result"
    data = events[-1][1]["data"]
    assert data["answer"] == "流式只引用第二条 [1]"
    assert [item["index"] for item in data["citations"]] == [1]
    assert [item["image_id"] for item in data["images"]] == ["img_second"]


async def test_chat_without_citation_marker_keeps_answer_and_clears_references(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证回答没有合法 [n] 时保留回答文本，但引用和图片为空并记录告警。"""
    # 1. 准备带图片的检索结果，模型输出不含任何引用编号。
    asset = _make_asset("img_unused")
    session = _FakeSession([_make_binding("sop-a#p000", 0, asset)])
    agent, service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=_make_llm("没有标注引用的回答"),
        session=session,
    )
    caplog.set_level("WARNING", logger="app.agent.graph")

    # 2. 回答没有任何引用编号，结果保留回答文本但引用和图片为空。
    result = await service.answer(
        ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "no-marker-1"
    )
    assert result.answer == "没有标注引用的回答"
    assert result.citations == []
    assert result.images == []
    assert "回答未包含有效引用标记" in caplog.text

    # 3. 会话快照中的元数据同样不保留未引用引用和图片。
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:no-marker-1"}})
    metadata = snapshot.values["messages"][-1].additional_kwargs[MESSAGE_METADATA_KEY]
    assert metadata["citations"] == []
    assert metadata["images"] == []


async def test_chat_service_refuses_when_no_evidence() -> None:
    """验证检索无结果时返回固定拒答文案并记录拒答消息。"""
    # 1. 检索器返回空列表，模型不会被调用。
    retriever = _FakeRetriever([])
    llm = _make_llm()
    agent, service, _ = _make_agent(retriever=retriever, llm=llm)

    # 2. 执行问答，返回固定拒答且引用和图片为空。
    result = await service.answer(ChatRequest(question="无法回答的问题"), TEST_SCOPE, 2, "refuse-1")
    assert result.answer == REFUSAL_ANSWER
    assert result.refused is True
    assert result.refusal_reason == "insufficient_evidence"
    assert result.citations == []
    assert result.images == []
    assert result.trace_id.startswith("trace_")
    assert llm.business_calls == []
    assert len(llm.classify_calls) == 1

    # 3. 拒答回答同样写入 checkpointer 会话快照。
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:refuse-1"}})
    assert [message.type for message in snapshot.values["messages"]] == ["human", "ai"]
    assert snapshot.values["messages"][-1].content == REFUSAL_ANSWER


async def test_chat_rewrites_queries_and_merges_retrieval() -> None:
    """验证复杂问题会被改写为多条查询并交给检索器合并召回。"""
    # 1. 改写模型返回两条拆分查询，检索器按原始问题加拆分查询执行多路检索。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm(
        "回答 [1]", rewrite_result="1. 如何排查 429？\n2. 429 限流排查\n3. 每分钟请求数"
    )
    _, service, _ = _make_agent(retriever=retriever, llm=llm)

    result = await service.answer(
        ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "rewrite-1"
    )
    assert result.answer == "回答 [1]"
    assert len(llm.rewrite_calls) == 1
    assert retriever.calls[0]["queries"] == ["如何排查 429？", "429 限流排查", "每分钟请求数"]
    assert retriever.calls[0]["scope"] == TEST_SCOPE


async def test_chat_query_rewrite_failure_falls_back_to_original_question(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证查询改写失败时回退原始问题并继续检索问答。"""
    # 1. 查询改写模型抛异常，检索器只收到原始问题。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("回答 [1]", rewrite_error=True)
    _, service, _ = _make_agent(retriever=retriever, llm=llm)
    caplog.set_level("WARNING", logger="app.rag.query_rewrite")

    result = await service.answer(
        ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "rewrite-fallback-1"
    )
    assert result.answer == "回答 [1]"
    assert len(llm.rewrite_calls) == 1
    assert retriever.calls[0]["queries"] == ["如何排查 429？"]
    assert "查询改写失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text


def test_parse_evidence_judgment_handles_english_and_chinese_labels() -> None:
    """验证证据判断解析取最终结论并兼容中英文输出。"""
    assert parse_evidence_judgment("sufficient") is True
    assert parse_evidence_judgment("insufficient") is False
    assert parse_evidence_judgment("证据充分") is True
    assert parse_evidence_judgment("证据不充分") is False
    assert parse_evidence_judgment("") is True
    # 推理过程包含否定词但最终结论充分时，应按最后的结论判定。
    assert parse_evidence_judgment("虽然其他证据不足，但证据[1]已给出答案，所以 sufficient") is True
    assert parse_evidence_judgment("证据看起来充分，但缺少关键步骤，最终 insufficient") is False


async def test_chat_refuses_when_evidence_judged_insufficient() -> None:
    """验证证据判断为不足时返回固定拒答，不调用业务生成。"""
    # 1. 检索返回父块，但证据判断模型明确输出 insufficient。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("不应出现的业务回答 [1]", evidence_result="insufficient")
    agent, service, _ = _make_agent(retriever=retriever, llm=llm)

    # 2. 执行问答，返回固定拒答且引用、图片为空。
    result = await service.answer(
        ChatRequest(question="知识库没有的问题"), TEST_SCOPE, 2, "judge-refuse-1"
    )
    assert result.answer == REFUSAL_ANSWER
    assert result.refused is True
    assert result.refusal_reason == "insufficient_evidence"
    assert result.citations == []
    assert result.images == []
    assert len(llm.evidence_calls) == 1
    assert llm.business_calls == []

    # 3. 拒答消息写入 checkpointer 会话快照，且元数据不残留检索阶段的引用和图片。
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:judge-refuse-1"}})
    assert snapshot.values["messages"][-1].content == REFUSAL_ANSWER
    metadata = snapshot.values["messages"][-1].additional_kwargs[MESSAGE_METADATA_KEY]
    assert metadata["citations"] == []
    assert metadata["images"] == []


async def test_chat_retry_reuses_unanswered_human_message() -> None:
    """验证生成失败后原问题重试不会追加重复的 HumanMessage。"""
    # 1. 第一次业务生成抛异常，仅保留本轮用户消息。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("重试成功 [1]", business_fail_times=1)
    agent, service, _ = _make_agent(retriever=retriever, llm=llm)
    request = ChatRequest(question="如何排查 429？")
    with pytest.raises(ChatGenerationError):
        await service.answer(request, TEST_SCOPE, 2, "retry-1")
    config = {"configurable": {"thread_id": "tenant-a:2:retry-1"}}
    failed_snapshot = await agent.aget_state(config)
    assert [message.type for message in failed_snapshot.values["messages"]] == ["human"]

    # 2. 同一问题重试成功后，快照只有一条用户消息和一条助手消息。
    result = await service.answer(request, TEST_SCOPE, 2, "retry-1")
    assert result.answer == "重试成功 [1]"
    snapshot = await agent.aget_state(config)
    assert [message.type for message in snapshot.values["messages"]] == ["human", "ai"]
    assert snapshot.values["messages"][0].content == "如何排查 429？"


async def test_chat_evidence_judge_failure_falls_back_to_generation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证证据判断调用失败时保留证据继续生成并记录告警。"""
    # 1. 证据判断模型抛出异常，业务生成模型返回正常回答。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("兜底业务回答 [1]", evidence_error=True)
    _, service, _ = _make_agent(retriever=retriever, llm=llm)
    caplog.set_level("WARNING", logger="app.agent.graph")

    # 2. 问答成功返回业务回答并记录异常类型，不泄露内部错误详情。
    result = await service.answer(
        ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "judge-fallback-1"
    )
    assert result.answer == "兜底业务回答 [1]"
    assert result.refused is False
    assert len(llm.evidence_calls) == 1
    assert len(llm.business_calls) == 1
    assert "证据判断失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text


async def test_chat_session_rejects_other_user_or_tenant_and_allows_new_id() -> None:
    """验证跨用户或跨租户复用 session_id 返回 404，未使用过的 ID 按新会话创建。"""
    # 1. 当前用户创建一个会话并完成一轮问答。
    _, service, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    await service.answer(ChatRequest(question="问题"), TEST_SCOPE, 2, "shared-session")

    # 2. 同一用户继续使用该会话成功。
    assert (
        await service.prepare_session(
            ChatRequest(question="问题", session_id="shared-session"), TEST_SCOPE, 2
        )
        == "shared-session"
    )

    # 3. 其他用户复用同一 session_id 返回 404。
    with pytest.raises(SessionNotFoundError):
        await service.prepare_session(
            ChatRequest(question="问题", session_id="shared-session"), TEST_SCOPE, 3
        )

    # 4. 其他租户复用同一 session_id 同样返回 404。
    other_tenant_scope = AccessScope(tenant_id="tenant-b", role="admin", editions=("cloud",))
    with pytest.raises(SessionNotFoundError):
        await service.prepare_session(
            ChatRequest(question="问题", session_id="shared-session"), other_tenant_scope, 2
        )

    # 5. 未使用过的合法 session_id 允许作为新会话创建。
    assert (
        await service.prepare_session(
            ChatRequest(question="问题", session_id="brand-new-session"), TEST_SCOPE, 2
        )
        == "brand-new-session"
    )


async def test_chat_agent_sends_opencode_session_header() -> None:
    """验证调用对话模型时携带 OpenCode Go 要求的 x-opencode-session 请求头。"""
    # 1. 用 MockTransport 拦截 OpenAI 兼容 Chat Completions 请求并记录请求头。
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        """记录请求路径、会话头和模型参数，返回分类或业务回答。"""
        # 1. 按请求体中的 system prompt 区分意图分类和业务生成。
        body = json.loads(request.content or b"{}")
        messages = body.get("messages", [])
        system_text = str(messages[0].get("content", "")) if messages else ""
        if "意图分类器" in system_text:
            content = "business"
        elif "检索查询改写器" in system_text:
            content = "如何排查 429？"
        elif "证据判断器" in system_text:
            content = "sufficient"
        else:
            content = "回答 [1]"
        # 2. 保存网关需要的会话头、请求路径和输出 token 上限。
        captured.append(
            {
                "path": request.url.path,
                "session": request.headers.get("x-opencode-session", ""),
                "max_tokens": body.get("max_completion_tokens"),
            }
        )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 1,
                "model": "deepseek-v4.1-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    # 2. 使用真实 ChatOpenAI 与 mock 传输层执行问答，断言同会话 ID 被写入请求头。
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        llm = init_chat_model(
            "deepseek-v4.1-flash",
            model_provider="openai",
            base_url="https://opencode.ai/inference/go/openai/v1",
            api_key="unit-chat-test",
            http_async_client=client,
        )
        _, service, _ = _make_agent(
            retriever=_FakeRetriever([_make_retrieved()]),
            llm=llm,
        )
        result = await service.answer(
            ChatRequest(question="如何排查 429？"),
            TEST_SCOPE,
            2,
            "session-header-test",
        )

    assert result.answer == "回答 [1]"
    assert len(captured) == 4
    assert all(item["path"] == "/inference/go/openai/v1/chat/completions" for item in captured)
    assert all(item["session"] == "session-header-test" for item in captured)
    assert captured[0]["max_tokens"] == 512
    assert captured[1]["max_tokens"] == 512
    assert captured[2]["max_tokens"] == 2048


@pytest.mark.parametrize("header_name", ["", "x-provider-session"])
async def test_bind_session_llm_respects_session_header_config(
    monkeypatch: pytest.MonkeyPatch,
    header_name: str,
) -> None:
    """验证会话请求头可通过配置关闭或替换为其他服务要求的名称。"""
    # 1. 覆盖请求头配置并清空缓存，确保绑定逻辑读取测试配置。
    monkeypatch.setenv("MODEL__LLM__SESSION_HEADER", header_name)
    clear_settings_cache()
    captured: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        """记录请求中的 OpenCode 与自定义会话头，返回普通 Chat Completions 响应。"""
        # 1. 记录两个候选请求头，便于统一断言关闭和自定义名称两种场景。
        captured["opencode"] = request.headers.get("x-opencode-session")
        captured["custom"] = request.headers.get("x-provider-session")
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 1,
                "model": "deepseek-v4.1-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    # 2. 通过真实 ChatOpenAI 与 mock 传输层发起请求，验证请求头按配置出现或省略。
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        llm = init_chat_model(
            "deepseek-v4.1-flash",
            model_provider="openai",
            base_url="https://example.com/v1",
            api_key="unit-chat-test",
            http_async_client=client,
        )
        await bind_session_llm(llm, "session-config-test").ainvoke([HumanMessage(content="hi")])

    assert captured == {
        "opencode": "session-config-test" if header_name == "x-opencode-session" else None,
        "custom": "session-config-test" if header_name == "x-provider-session" else None,
    }


async def test_chat_greeting_returns_fixed_answer_without_retrieval_or_model(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证纯问候直接返回固定文案，不调用检索和模型。"""
    # 1. 构造带结果的检索器和带业务回答的模型，确认两者都不会被调用。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("不应出现的业务回答 [1]", intent="business")
    agent, service, _ = _make_agent(retriever=retriever, llm=llm)
    caplog.set_level("INFO", logger="app.agent.graph")

    # 2. 纯问候返回固定文案、无引用图片，并写入会话历史。
    result = await service.answer(ChatRequest(question="  你好！ "), TEST_SCOPE, 2, "greeting-1")
    assert result.answer == GREETING_ANSWER
    assert result.citations == []
    assert result.images == []
    assert result.refused is False
    assert result.refusal_reason is None
    assert result.trace_id.startswith("trace_")
    assert retriever.calls == []
    assert llm.classify_calls == []
    assert llm.business_calls == []
    assert "意图识别结果" in caplog.text
    assert "session_id=greeting-1 intent=greeting source=rule" in caplog.text

    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:greeting-1"}})
    assert snapshot.values["intent"] == "greeting"
    assert snapshot.values["messages"][-1].content == GREETING_ANSWER


async def test_greeting_with_business_question_routes_to_business() -> None:
    """验证“你好 + 业务问题”不会被误判为纯问候。"""
    # 1. 带业务疑问的问候必须经过分类模型并走原业务链路。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("先核对月度运行次数 [1]", intent="business")
    _, service, _ = _make_agent(retriever=retriever, llm=llm)

    result = await service.answer(
        ChatRequest(question="你好，如何排查 429 错误？"), TEST_SCOPE, 2, "mixed-1"
    )
    assert result.answer == "先核对月度运行次数 [1]"
    assert len(result.citations) == 1
    assert len(retriever.calls) == 1
    assert len(llm.classify_calls) == 1


async def test_greeting_clears_previous_business_citations_and_images() -> None:
    """验证业务轮次后的问候会清空上一轮 checkpointer 中的引用和图片。"""
    # 1. 第一轮业务问答返回引用和图片。
    asset = _make_asset("img_429")
    session = _FakeSession([_make_binding("sop-a#p000", 0, asset)])
    llm = _make_llm("业务回答 [1]")
    agent, service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=llm,
        session=session,
    )
    first = await service.answer(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "switch-1")
    assert first.citations
    assert first.images

    # 2. 第二轮为纯问候，响应和会话快照都不应残留上一轮的引用与图片。
    second = await service.answer(ChatRequest(question="你好"), TEST_SCOPE, 2, "switch-1")
    assert second.answer == GREETING_ANSWER
    assert second.citations == []
    assert second.images == []

    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:switch-1"}})
    assert snapshot.values["citations"] == []
    assert snapshot.values["images"] == []
    assert snapshot.values["intent"] == "greeting"


async def test_chitchat_limited_to_three_calls_and_persists_in_checkpointer() -> None:
    """验证闲聊最多调用 3 次 agent，第 4 次返回固定文案且计数随父图快照持久化。"""
    # 1. 前三次闲聊调用子 agent，chitchat_count 依次递增且无引用图片。
    llm = _make_llm(
        intent="chitchat",
        chitchat_answers=["第一次闲聊", "第二次闲聊", "第三次闲聊"],
    )
    agent, service, checkpointer = _make_agent(llm=llm)
    for expected, expected_count in zip(
        ["第一次闲聊", "第二次闲聊", "第三次闲聊"], [1, 2, 3], strict=True
    ):
        result = await service.answer(
            ChatRequest(question="讲个笑话"), TEST_SCOPE, 2, "chitchat-limit"
        )
        assert result.answer == expected
        assert result.citations == []
        assert result.images == []
        assert result.refused is False
        assert result.trace_id.startswith("trace_")
        snapshot = await agent.aget_state(
            {"configurable": {"thread_id": "tenant-a:2:chitchat-limit"}}
        )
        assert snapshot.values["chitchat_count"] == expected_count
    assert len(llm.chitchat_calls) == 3

    # 2. 用同一个 checkpointer 重建 Agent，第 4 次直接返回固定文案且不调用闲聊模型。
    next_llm = _make_llm(intent="chitchat", chitchat_answers=["不应被调用"])
    next_agent, next_service, _ = _make_agent(llm=next_llm, saver=checkpointer)
    fourth = await next_service.answer(
        ChatRequest(question="再讲一个笑话"), TEST_SCOPE, 2, "chitchat-limit"
    )
    assert fourth.answer == CHITCHAT_LIMIT_ANSWER
    assert fourth.citations == []
    assert fourth.images == []
    assert fourth.refused is False
    assert next_llm.chitchat_calls == []

    snapshot = await next_agent.aget_state(
        {"configurable": {"thread_id": "tenant-a:2:chitchat-limit"}}
    )
    assert snapshot.values["chitchat_count"] == 3


async def test_chat_stream_chitchat_emits_tokens_and_result() -> None:
    """验证闲聊 agent 通过父图 custom 流逐 token 推送，且分类模型输出不泄露。"""
    # 1. 执行一次流式闲聊，收集 token 和最终 result 事件。
    llm = _make_llm(intent="chitchat", chitchat_answers=["你好 呀 很高兴 见到 你"])
    _, service, _ = _make_agent(llm=llm)
    request = ChatRequest(question="讲个笑话", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)

    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]

    # 2. token 增量拼接后等于闲聊回答，分类标签不会出现在 token 中。
    events = _parse_sse("".join(frames))
    token_events = events[:-1]
    assert token_events
    assert {event for event, _ in token_events} == {"token"}
    deltas = [payload["data"]["delta"] for _, payload in token_events]
    assert len(deltas) > 1
    assert "".join(deltas) == "你好 呀 很高兴 见到 你"
    assert all("chitchat" not in delta for delta in deltas)

    # 3. 最终 result 为完整闲聊回答，无引用和图片。
    assert events[-1][0] == "result"
    data = events[-1][1]["data"]
    assert data["answer"] == "你好 呀 很高兴 见到 你"
    assert data["citations"] == []
    assert data["images"] == []


async def test_chat_stream_greeting_emits_result_without_tokens() -> None:
    """验证流式纯问候没有 token 事件，直接返回固定文案 result。"""
    # 1. 流式请求纯问候。
    _, service, _ = _make_agent(llm=_make_llm())
    request = ChatRequest(question="你好", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)

    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]

    # 2. 只有 result 事件且内容为固定问候。
    events = _parse_sse("".join(frames))
    assert [event for event, _ in events] == ["result"]
    data = events[0][1]["data"]
    assert data["answer"] == GREETING_ANSWER
    assert data["citations"] == []
    assert data["images"] == []


async def test_intent_classifier_failure_and_invalid_label_fall_back_to_business(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证分类异常或输出非法标签时兜底进入业务链路。"""
    # 1. 分类调用异常时仍执行检索和业务回答，并在日志记录兜底意图。
    retriever = _FakeRetriever([_make_retrieved()])
    llm = _make_llm("兜底业务回答 [1]", classify_error=True, intent="business")
    _, service, _ = _make_agent(retriever=retriever, llm=llm)
    caplog.set_level("INFO", logger="app.agent.graph")
    result = await service.answer(
        ChatRequest(question="如何处理账号问题"), TEST_SCOPE, 2, "fallback-1"
    )
    assert result.answer == "兜底业务回答 [1]"
    assert len(result.citations) == 1
    assert len(retriever.calls) == 1
    assert len(llm.classify_calls) == 1
    assert "回退业务链路" in caplog.text
    assert "session_id=fallback-1 intent=business source=fallback" in caplog.text

    # 2. 分类模型返回无法识别的标签时同样回退业务链路并记录意图结果。
    retriever2 = _FakeRetriever([_make_retrieved()])
    llm2 = _make_llm("业务回答 [1]", intent="unknown-label")
    _, service2, _ = _make_agent(retriever=retriever2, llm=llm2)
    result2 = await service2.answer(
        ChatRequest(question="如何处理账号问题"), TEST_SCOPE, 2, "fallback-2"
    )
    assert result2.answer == "业务回答 [1]"
    assert len(retriever2.calls) == 1
    assert len(llm2.classify_calls) == 1
    assert "session_id=fallback-2 intent=business source=classifier" in caplog.text


async def test_chitchat_agent_sends_session_header_and_smaller_max_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证闲聊子 agent 携带 OpenCode 会话头且使用单独的较小 max_tokens。"""
    # 1. 覆盖闲聊 max_tokens 配置并清空配置缓存，让断言不依赖本机 .env。
    monkeypatch.setenv("MODEL__LLM__CHITCHAT_MAX_TOKENS", "123")
    clear_settings_cache()
    captured: list[dict[str, Any]] = []
    chunks = ["你好", "呀"]

    def handler(request: httpx.Request) -> httpx.Response:
        """按请求体区分分类/闲聊调用，对闲聊请求返回 SSE 流。"""
        # 1. 记录请求头、输出 token 上限和是否分类调用。
        body = json.loads(request.content or b"{}")
        messages = body.get("messages", [])
        system_text = str(messages[0].get("content", "")) if messages else ""
        is_classifier = "意图分类器" in system_text
        captured.append(
            {
                "path": request.url.path,
                "session": request.headers.get("x-opencode-session", ""),
                "max_tokens": body.get("max_completion_tokens"),
                "is_classifier": is_classifier,
            }
        )
        # 2. 分类请求返回 chitchat；闲聊流式请求返回分段 SSE。
        if is_classifier:
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-test",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "deepseek-v4.1-flash",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "chitchat"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                },
            )
        if body.get("stream"):
            sse = (
                "".join(
                    f"data: {
                        json.dumps(
                            {
                                'id': 'chatcmpl-test',
                                'object': 'chat.completion.chunk',
                                'created': 1,
                                'model': 'deepseek-v4.1-flash',
                                'choices': [
                                    {'index': 0, 'delta': {'content': chunk}, 'finish_reason': None}
                                ],
                            },
                            ensure_ascii=False,
                        )
                    }\n\n"
                    for chunk in chunks
                )
                + "data: [DONE]\n\n"
            )
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=sse.encode("utf-8"),
            )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 1,
                "model": "deepseek-v4.1-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "你好呀"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    # 2. 执行闲聊并断言两次请求都携带同一会话头，且 max_tokens 分别受限。
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        llm = init_chat_model(
            "deepseek-v4.1-flash",
            model_provider="openai",
            base_url="https://opencode.ai/inference/go/openai/v1",
            api_key="unit-chat-test",
            http_async_client=client,
        )
        _, service, _ = _make_agent(llm=llm)
        result = await service.answer(
            ChatRequest(question="讲个笑话"), TEST_SCOPE, 2, "session-chitchat-test"
        )

    assert result.answer == "你好呀"
    assert result.citations == []
    assert result.images == []
    assert len(captured) == 2
    assert all(item["path"] == "/inference/go/openai/v1/chat/completions" for item in captured)
    assert all(item["session"] == "session-chitchat-test" for item in captured)
    assert captured[0]["is_classifier"] is True
    assert captured[0]["max_tokens"] == 512
    assert captured[1]["is_classifier"] is False
    assert captured[1]["max_tokens"] == 123


async def test_chat_stream_emits_token_and_result_events() -> None:
    """验证流式问答依次输出 token 增量和完整 result 事件。"""
    # 1. 构造返回一条引用的 Agent 并执行流式问答。
    _, service, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    request = ChatRequest(question="如何排查 429？", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)

    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]

    # 2. 解析 SSE 事件：token 增量拼接后等于 answer，最后一条是完整 result。
    events = _parse_sse("".join(frames))
    assert {event for event, _ in events[:-1]} == {"token"}
    for _, payload in events[:-1]:
        assert payload["code"] == "OK"
        assert payload["message"] == "success"
        assert payload["data"]["delta"]

    final_event, final_payload = events[-1]
    assert final_event == "result"
    assert final_payload["code"] == "OK"
    data = final_payload["data"]
    assert data["session_id"] == session_id
    assert data["answer"] == "".join(payload["data"]["delta"] for _, payload in events[:-1])
    assert data["refused"] is False
    assert data["citations"][0]["index"] == 1
    assert data["citations"][0]["parent_id"] == "sop-a#p000"
    assert data["trace_id"].startswith("trace_")


async def test_chat_stream_refusal_skips_tokens_and_emits_result() -> None:
    """验证流式拒答没有 token 事件，直接发送 result 事件。"""
    # 1. 检索无结果时走拒答节点。
    _, service, _ = _make_agent(retriever=_FakeRetriever([]))
    request = ChatRequest(question="无法回答的问题", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)

    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]

    # 2. 只有一个 result 事件，内容为固定拒答。
    events = _parse_sse("".join(frames))
    assert [event for event, _ in events] == ["result"]
    data = events[0][1]["data"]
    assert data["answer"] == REFUSAL_ANSWER
    assert data["refused"] is True
    assert data["refusal_reason"] == "insufficient_evidence"
    assert data["citations"] == []
    assert data["images"] == []


async def test_chat_generation_failure_is_masked_in_service() -> None:
    """验证检索或模型异常映射为通用 500 错误，流式发送脱敏 error 事件。"""
    # 1. 注入带敏感信息文本的底层异常。
    failing_retriever = _FakeRetriever(error=RuntimeError("secret-token C:/local/path/milvus.db"))
    _, service, _ = _make_agent(retriever=failing_retriever)

    # 2. 非流式只抛出统一 500 异常，不泄露原始异常信息。
    with pytest.raises(ChatGenerationError) as exc_info:
        await service.answer(ChatRequest(question="问题"), TEST_SCOPE, 2, "fail-1")
    assert exc_info.value.status_code == 500
    assert exc_info.value.code == "INTERNAL_ERROR"
    assert "secret-token" not in exc_info.value.message

    # 3. 流式只发送固定 error 事件，响应中不包含异常详情。
    request = ChatRequest(question="问题", stream=True)
    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, "fail-1")]
    body = "".join(frames)
    assert "secret-token" not in body
    assert "C:/local/path" not in body
    events = _parse_sse(body)
    assert events == [
        ("error", {"code": "INTERNAL_ERROR", "message": "服务器内部错误", "data": None})
    ]


def test_chat_endpoint_returns_non_stream_response() -> None:
    """验证非流式问答接口返回统一响应、UUID 会话和引用图片。"""
    # 1. 构造带图片绑定的 Agent 存入 test_app.state.agent。
    asset = _make_asset("img_1")
    session = _FakeSession([_make_binding("sop-a#p000", 0, asset)])
    agent, _, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=_make_llm("先核对月度运行次数 [1]"),
        session=session,
    )
    client = _build_client(agent, session=session)

    # 2. 发送非流式问答请求。
    response = client.post("/api/v1/chat", json={"question": "如何排查 429？"})

    # 3. 校验统一响应结构、自动生成的 UUID 和引用、图片字段。
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == "OK"
    assert payload["message"] == "success"
    data = payload["data"]
    assert str(UUID(data["session_id"])) == data["session_id"]
    assert data["answer"] == "先核对月度运行次数 [1]"
    assert data["refused"] is False
    assert data["refusal_reason"] is None
    assert data["citations"][0]["title"] == "429 排查"
    assert data["citations"][0]["source_type"] == "sop"
    assert data["images"][0]["url"] == "/api/v1/images/img_1"
    assert data["trace_id"].startswith("trace_")


def test_chat_endpoint_returns_sse_stream() -> None:
    """验证流式问答接口返回 SSE 响应头与 token/result 事件。"""
    # 1. 构造 Agent 并通过 query 无关的请求体开启 stream。
    agent, _, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    client = _build_client(agent)

    # 2. 发送流式问答请求。
    response = client.post(
        "/api/v1/chat",
        json={"question": "如何排查 429？", "stream": True},
    )

    # 3. 校验响应头、事件格式和完整结果。
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    events = _parse_sse(response.text)
    assert events[-1][0] == "result"
    assert {event for event, _ in events[:-1]} == {"token"}
    assert events[-1][1]["data"]["answer"] == "默认回答 [1]"
    assert events[-1][1]["data"]["citations"][0]["index"] == 1


def test_chat_endpoint_rejects_invalid_payload() -> None:
    """验证非法请求体返回 422，且字段名与文档一致。"""
    # 1. 构造带 Agent 的测试客户端。
    agent, _, _ = _make_agent()
    client = _build_client(agent)

    # 2. 空问题返回 question 字段错误。
    response = client.post("/api/v1/chat", json={"question": "   "})
    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == "VALIDATION_ERROR"
    assert payload["data"]["errors"][0]["field"] == "question"

    # 3. 额外字段 tenant_id 被拒绝。
    response = client.post(
        "/api/v1/chat",
        json={"question": "问题", "tenant_id": "tenant-b"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_chat_endpoint_requires_bearer_token() -> None:
    """验证未携带 Bearer 令牌时返回 401 统一错误响应。"""
    # 1. 不覆盖认证依赖，直接访问问答接口。
    agent, _, _ = _make_agent()
    client = _build_client(agent, override_auth=False)

    # 2. 未登录返回 401。
    response = client.post("/api/v1/chat", json={"question": "如何排查 429？"})
    assert response.status_code == 401
    payload = response.json()
    assert payload["code"] == "UNAUTHORIZED"
    assert payload["data"] is None


def test_chat_endpoint_returns_404_for_other_users_session() -> None:
    """验证传入其他用户的 session_id 时返回 404 SESSION_NOT_FOUND。"""
    # 1. 先以用户 99 身份在该会话中完成一轮问答。
    agent, _, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    owner_client = _build_client(agent, user_id=99)
    first_response = owner_client.post(
        "/api/v1/chat",
        json={"question": "其他用户的问题", "session_id": "owned-by-99"},
    )
    assert first_response.status_code == 200

    # 2. 当前用户复用该 session_id 被拒绝。
    current_client = _build_client(agent, user_id=2)
    response = current_client.post(
        "/api/v1/chat",
        json={"question": "如何排查 429？", "session_id": "owned-by-99"},
    )
    assert response.status_code == 404
    payload = response.json()
    assert payload["code"] == "SESSION_NOT_FOUND"
    assert payload["message"] == "会话不存在或不属于当前用户"
    assert payload["data"] is None


def test_chat_endpoint_returns_500_when_agent_missing_or_fails() -> None:
    """验证 Agent 未初始化或生成失败时返回 500 INTERNAL_ERROR。"""
    # 1. 未设置 app.state.agent 时返回统一 500。
    client = _build_client(None)
    response = client.post("/api/v1/chat", json={"question": "如何排查 429？"})
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"

    # 2. 底层异常在非流式和流式请求中被统一脱敏处理。
    failing_retriever = _FakeRetriever(error=RuntimeError("secret-api-key"))
    agent, _, _ = _make_agent(retriever=failing_retriever)
    client = _build_client(agent)

    response = client.post("/api/v1/chat", json={"question": "如何排查 429？"})
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "服务器内部错误",
        "data": None,
    }
    assert "secret-api-key" not in response.text

    response = client.post(
        "/api/v1/chat",
        json={"question": "如何排查 429？", "stream": True},
    )
    assert response.status_code == 200
    events = _parse_sse(response.text)
    assert events == [
        ("error", {"code": "INTERNAL_ERROR", "message": "服务器内部错误", "data": None})
    ]
    assert "secret-api-key" not in response.text


def test_derive_session_title_matches_frontend_mock_rules() -> None:
    """验证会话标题合并空白、截断 30 字并处理空问题。"""
    # 1. 普通问题合并连续空白，恰好 30 个字符不截断。
    assert derive_session_title("  如何   排查\n429？ ") == "如何 排查 429？"
    exactly_30 = "一二三四五六七八九十" * 3
    assert len(exactly_30) == 30
    assert derive_session_title(exactly_30) == exactly_30

    # 2. 超过 30 个字符截断并追加省略号，空问题返回默认标题。
    assert derive_session_title("一二三四五六七八九十" * 3 + "多") == f"{exactly_30}…"
    assert derive_session_title("   ") == "新对话"


async def test_chat_syncs_session_metadata_for_answer_and_stream() -> None:
    """验证非流式和流式问答成功后都会同步会话摘要。"""
    # 1. 非流式两轮问答：标题取首轮问题，消息数分别为 2 和 4。
    repository = _FakeChatSessionRepository()
    metadata_session = _FakeSession()
    session_service = ChatSessionService(metadata_session, repository=repository)  # type: ignore[arg-type]
    agent, _, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    service = ChatService(agent, _FakeSession(), session_service=session_service)  # type: ignore[arg-type]
    long_question = "  如何   排查\n429 限流？" + "详情" * 20
    await service.answer(ChatRequest(question=long_question), TEST_SCOPE, 2, "meta-1")
    await service.answer(ChatRequest(question="继续说明"), TEST_SCOPE, 2, "meta-1")
    assert len(repository.upsert_calls) == 2
    assert repository.upsert_calls[0]["session_id"] == "meta-1"
    assert repository.upsert_calls[0]["tenant_id"] == "tenant-a"
    assert repository.upsert_calls[0]["user_id"] == 2
    assert repository.upsert_calls[0]["title"] == derive_session_title(long_question)
    assert len(repository.upsert_calls[0]["title"]) == 31
    assert repository.upsert_calls[0]["message_count"] == 2
    assert repository.upsert_calls[1]["title"] == derive_session_title(long_question)
    assert repository.upsert_calls[1]["message_count"] == 4
    assert len(repository.trace_calls) == 2
    assert repository.trace_calls[0]["trace_id"].startswith("trace_")
    assert repository.trace_calls[0]["tenant_id"] == "tenant-a"
    assert repository.trace_calls[0]["user_id"] == 2
    assert repository.trace_calls[0]["session_id"] == "meta-1"
    assert repository.trace_calls[1]["trace_id"] != repository.trace_calls[0]["trace_id"]
    assert metadata_session.committed == 2

    # 2. 流式问候同样在发送 result 前同步用户与助手两条消息及 trace 归属。
    frames = [
        frame
        async for frame in service.stream_answer(
            ChatRequest(question="你好", stream=True), TEST_SCOPE, 2, "meta-stream"
        )
    ]
    assert _parse_sse("".join(frames))[-1][0] == "result"
    assert repository.upsert_calls[-1]["session_id"] == "meta-stream"
    assert repository.upsert_calls[-1]["title"] == "你好"
    assert repository.upsert_calls[-1]["message_count"] == 2
    assert repository.trace_calls[-1]["session_id"] == "meta-stream"
    assert repository.trace_calls[-1]["trace_id"].startswith("trace_")
    assert metadata_session.committed == 3


async def test_chat_metadata_sync_failure_does_not_break_answer(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """验证会话摘要写入失败时只记录脱敏告警，不影响接口返回回答。"""
    # 1. 使用写入必失败的仓储并捕获告警日志。
    repository = _FakeChatSessionRepository(error=RuntimeError("secret-db-dsn"))
    metadata_session = _FakeSession()
    session_service = ChatSessionService(metadata_session, repository=repository)  # type: ignore[arg-type]
    agent, _, _ = _make_agent(retriever=_FakeRetriever([_make_retrieved()]))
    service = ChatService(agent, _FakeSession(), session_service=session_service)  # type: ignore[arg-type]
    caplog.set_level("WARNING", logger="app.modules.chat.service")

    # 2. 回答仍然成功返回，事务回滚且日志不包含底层异常文本。
    result = await service.answer(
        ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "meta-fail"
    )
    assert result.answer == "默认回答 [1]"
    assert metadata_session.rolled_back == 1
    assert "会话元数据同步失败" in caplog.text
    assert "error_type=RuntimeError" in caplog.text
    assert "secret-db-dsn" not in caplog.text


def test_chat_sessions_endpoint_returns_paginated_summaries() -> None:
    """验证会话列表接口返回分页结构、UTC 时间并按当前用户过滤排序。"""
    from sqlalchemy.dialects import postgresql

    # 1. 构造会话摘要查询返回两条记录和总数。
    created = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    updated = datetime(2026, 12, 27, 10, 0, 5, tzinfo=UTC)
    sessions = [
        ChatSession(
            session_id="session-2",
            tenant_id="tenant-a",
            user_id=2,
            title="第二个会话",
            message_count=4,
            created_at=created,
            updated_at=updated,
        ),
        ChatSession(
            session_id="session-1",
            tenant_id="tenant-a",
            user_id=2,
            title="第一个会话",
            message_count=2,
            created_at=created,
            updated_at=created,
        ),
    ]
    session = _FakeSession(
        results=[
            _FakeResult(scalar=25),
            _FakeResult(sessions),
        ]
    )
    client = _build_client(None, session=session)

    # 2. 请求第二页并校验统一响应与 ChatSessionSummary 字段。
    response = client.get("/api/v1/chat/sessions?page=2&page_size=10")
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == "OK"
    data = payload["data"]
    assert data["page"] == 2
    assert data["page_size"] == 10
    assert data["total"] == 25
    assert data["items"] == [
        {
            "session_id": "session-2",
            "title": "第二个会话",
            "message_count": 4,
            "created_at": "2026-12-27T10:00:00Z",
            "updated_at": "2026-12-27T10:00:05Z",
        },
        {
            "session_id": "session-1",
            "title": "第一个会话",
            "message_count": 2,
            "created_at": "2026-12-27T10:00:00Z",
            "updated_at": "2026-12-27T10:00:00Z",
        },
    ]

    # 3. 校验 SQL 只按当前租户和用户查询，并带倒序排序与分页参数。
    assert len(session.statements) == 2
    list_sql = str(
        session.statements[1].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "chat_sessions.tenant_id = 'tenant-a'" in list_sql
    assert "chat_sessions.user_id = 2" in list_sql
    assert "ORDER BY chat_sessions.updated_at DESC, chat_sessions.session_id DESC" in list_sql
    assert "LIMIT 10 OFFSET 10" in list_sql


def test_chat_sessions_endpoint_validates_pagination_and_auth() -> None:
    """验证会话列表未登录返回 401，分页参数非法返回 422。"""
    # 1. 未登录访问返回 401。
    unauthorized = _build_client(None, override_auth=False).get("/api/v1/chat/sessions")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "UNAUTHORIZED"

    # 2. 非法的 page 与 page_size 返回字段级 422 错误。
    client = _build_client(None)
    response = client.get("/api/v1/chat/sessions?page=0&page_size=101")
    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == "VALIDATION_ERROR"
    assert {item["field"] for item in payload["data"]["errors"]} == {"page", "page_size"}


async def test_chat_session_detail_returns_messages_with_per_turn_metadata() -> None:
    """验证详情接口返回摘要、正序消息和每轮助手消息独立元数据。"""
    from sqlalchemy.dialects import postgresql

    # 1. 在同一会话中先执行带引用图片的业务问答，再执行会清空引用的纯问候。
    asset = _make_asset("img_detail")
    chat_session = _FakeSession([_make_binding("sop-a#p000", 0, asset)])
    agent, service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=_make_llm("第一轮回答 [1]"),
        session=chat_session,
    )
    await service.answer(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "detail-1")
    await service.answer(ChatRequest(question="你好"), TEST_SCOPE, 2, "detail-1")

    # 2. 构造摘要表查询结果并通过详情接口读取 checkpointer 状态。
    created = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    updated = datetime(2026, 12, 27, 10, 0, 5, tzinfo=UTC)
    row = ChatSession(
        session_id="detail-1",
        tenant_id="tenant-a",
        user_id=2,
        title="如何排查 429？",
        message_count=4,
        created_at=created,
        updated_at=updated,
    )
    detail_session = _FakeSession(results=[_FakeResult([row])])
    client = _build_client(agent, session=detail_session)
    response = client.get("/api/v1/chat/sessions/detail-1")

    # 3. 校验摘要字段、消息顺序、用户消息默认值和两轮助手消息各自的元数据。
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == "OK"
    data = payload["data"]
    assert data["session_id"] == "detail-1"
    assert data["title"] == "如何排查 429？"
    assert data["message_count"] == 4
    assert data["created_at"] == "2026-12-27T10:00:00Z"
    assert data["updated_at"] == "2026-12-27T10:00:05Z"
    assert [item["role"] for item in data["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert [item["content"] for item in data["messages"]] == [
        "如何排查 429？",
        "第一轮回答 [1]",
        "你好",
        GREETING_ANSWER,
    ]
    message_ids = [item["id"] for item in data["messages"]]
    assert len(set(message_ids)) == 4
    assert all(message_id for message_id in message_ids)
    assert all(item["created_at"] for item in data["messages"])

    first_user, first_assistant, second_user, second_assistant = data["messages"]
    assert first_user["citations"] == []
    assert first_user["images"] == []
    assert first_user["refused"] is False
    assert first_user["refusal_reason"] is None
    assert first_user["trace_id"] is None

    assert first_assistant["citations"][0]["parent_id"] == "sop-a#p000"
    assert first_assistant["images"][0]["image_id"] == "img_detail"
    assert first_assistant["refused"] is False
    assert first_assistant["refusal_reason"] is None
    assert first_assistant["trace_id"].startswith("trace_")

    assert second_user["citations"] == []
    assert second_user["images"] == []
    assert second_user["trace_id"] is None

    assert second_assistant["citations"] == []
    assert second_assistant["images"] == []
    assert second_assistant["refused"] is False
    assert second_assistant["refusal_reason"] is None
    assert second_assistant["trace_id"].startswith("trace_")
    assert second_assistant["trace_id"] != first_assistant["trace_id"]

    # 4. 校验摘要查询同时限制会话 ID、当前租户和当前用户。
    assert len(detail_session.statements) == 1
    query_sql = str(
        detail_session.statements[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "chat_sessions.session_id = 'detail-1'" in query_sql
    assert "chat_sessions.tenant_id = 'tenant-a'" in query_sql
    assert "chat_sessions.user_id = 2" in query_sql


async def test_chat_session_detail_returns_refusal_metadata() -> None:
    """验证拒答消息详情保留拒答状态、原因和追踪信息。"""
    # 1. 执行一次证据不足的拒答问答。
    agent, service, _ = _make_agent(retriever=_FakeRetriever([]))
    await service.answer(ChatRequest(question="无法回答的问题"), TEST_SCOPE, 2, "detail-refuse")
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    row = ChatSession(
        session_id="detail-refuse",
        tenant_id="tenant-a",
        user_id=2,
        title="无法回答的问题",
        message_count=2,
        created_at=now,
        updated_at=now,
    )
    client = _build_client(
        agent,
        session=_FakeSession(results=[_FakeResult([row])]),
    )

    # 2. 详情接口返回拒答助手消息及其原因和 trace_id。
    response = client.get("/api/v1/chat/sessions/detail-refuse")
    assert response.status_code == 200
    messages = response.json()["data"]["messages"]
    assert len(messages) == 2
    assistant = messages[1]
    assert assistant["content"] == REFUSAL_ANSWER
    assert assistant["citations"] == []
    assert assistant["images"] == []
    assert assistant["refused"] is True
    assert assistant["refusal_reason"] == "insufficient_evidence"
    assert assistant["trace_id"].startswith("trace_")


def test_chat_session_detail_returns_404_and_401() -> None:
    """验证不存在的会话返回 404，未登录访问返回 401。"""
    # 1. 摘要表无记录时返回统一 404。
    agent, _, _ = _make_agent()
    client = _build_client(agent, session=_FakeSession(results=[_FakeResult()]))
    response = client.get("/api/v1/chat/sessions/not-exist")
    assert response.status_code == 404
    assert response.json() == {
        "code": "SESSION_NOT_FOUND",
        "message": "会话不存在或不属于当前用户",
        "data": None,
    }

    # 2. 未携带 Bearer 令牌返回 401。
    unauthorized = _build_client(agent, override_auth=False).get("/api/v1/chat/sessions/not-exist")
    assert unauthorized.status_code == 401
    assert unauthorized.json()["code"] == "UNAUTHORIZED"


async def test_chat_session_detail_falls_back_for_legacy_messages() -> None:
    """验证改造前缺少元数据的旧消息返回兼容默认值。"""
    from types import SimpleNamespace

    # 1. 构造只包含正文的旧版用户和助手消息快照。
    legacy_values = {
        "messages": [
            HumanMessage(content="旧问题"),
            AIMessage(content="旧回答"),
        ]
    }

    class _LegacyAgent:
        """返回固定旧版状态快照的 Agent 替身。"""

        async def aget_state(self, _config: dict[str, Any]) -> SimpleNamespace:
            """忽略线程配置并返回旧版消息快照。"""
            return SimpleNamespace(values=legacy_values)

    created = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    updated = datetime(2026, 12, 27, 10, 0, 5, tzinfo=UTC)
    row = ChatSession(
        session_id="legacy-1",
        tenant_id="tenant-a",
        user_id=2,
        title="旧问题",
        message_count=2,
        created_at=created,
        updated_at=updated,
    )
    service = ChatSessionService(_FakeSession(results=[_FakeResult([row])]))  # type: ignore[arg-type]

    # 2. 旧消息使用会话时间兜底，引用/图片/追踪字段返回空值。
    detail = await service.get_session_detail(
        _LegacyAgent(),  # type: ignore[arg-type]
        TEST_SCOPE,
        2,
        "legacy-1",
    )
    assert [message.role for message in detail.messages] == ["user", "assistant"]
    assert detail.messages[0].created_at == created
    assert detail.messages[0].citations == []
    assert detail.messages[0].trace_id is None
    assert detail.messages[1].created_at == updated
    assert detail.messages[1].citations == []
    assert detail.messages[1].images == []
    assert detail.messages[1].refused is False
    assert detail.messages[1].refusal_reason is None
    assert detail.messages[1].trace_id is None


class _SpySaver(InMemorySaver):
    """记录 adelete_thread 调用的内存 checkpointer 替身。"""

    def __init__(self) -> None:
        super().__init__()
        self.deleted_threads: list[str] = []
        self.fail_delete = False

    async def adelete_thread(self, thread_id: str) -> None:
        """记录被删除的线程 ID 并按测试开关决定是否抛出异常。"""
        # 1. 模拟删除失败，或记录线程 ID 后调用真实的 InMemorySaver 删除逻辑。
        if self.fail_delete:
            raise RuntimeError("checkpointer-delete-failed")
        self.deleted_threads.append(thread_id)
        await super().adelete_thread(thread_id)


async def test_delete_chat_session_removes_snapshot_and_summary() -> None:
    """验证删除接口返回成功，同时删除 checkpointer 快照和摘要表记录。"""
    from sqlalchemy.dialects import postgresql

    # 1. 先完成一轮问答生成 checkpointer 快照。
    saver = _SpySaver()
    agent, chat_service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        saver=saver,
        session=_FakeSession(),
    )
    await chat_service.answer(ChatRequest(question="如何排查 429？"), TEST_SCOPE, 2, "delete-1")
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    row = ChatSession(
        session_id="delete-1",
        tenant_id="tenant-a",
        user_id=2,
        title="如何排查 429？",
        message_count=2,
        created_at=now,
        updated_at=now,
    )
    delete_session = _FakeSession(
        results=[_FakeResult([row]), _FakeResult()],
    )
    client = _build_client(agent, session=delete_session)

    # 2. 删除接口返回 200 和 data=null，并依次删除快照与摘要。
    response = client.delete("/api/v1/chat/sessions/delete-1")
    assert response.status_code == 200
    assert response.json() == {"code": "OK", "message": "success", "data": None}
    assert saver.deleted_threads == ["tenant-a:2:delete-1"]
    assert delete_session.committed == 1
    assert len(delete_session.statements) == 2

    # 3. 校验删除 SQL 只删除当前用户的摘要记录，checkpointer 快照已被清理。
    delete_sql = str(
        delete_session.statements[1].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "DELETE FROM chat_sessions" in delete_sql
    assert "chat_sessions.session_id = 'delete-1'" in delete_sql
    assert "chat_sessions.tenant_id = 'tenant-a'" in delete_sql
    assert "chat_sessions.user_id = 2" in delete_sql
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:2:delete-1"}})
    assert snapshot.values == {}


async def test_delete_chat_session_is_idempotent_and_keeps_other_users_data() -> None:
    """验证删除不存在或属于其他用户的会话时返回成功且不删除对方数据。"""
    # 1. 用户 99 创建会话快照。
    saver = _SpySaver()
    agent, owner_service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        saver=saver,
        session=_FakeSession(),
    )
    await owner_service.answer(
        ChatRequest(question="其他用户的会话"),
        TEST_SCOPE,
        99,
        "owned-delete",
    )

    # 2. 当前用户两次删除该会话都返回 200，且不调用 checkpointer 删除。
    current_session = _FakeSession(results=[_FakeResult(), _FakeResult()])
    client = _build_client(agent, user_id=2, session=current_session)
    first = client.delete("/api/v1/chat/sessions/owned-delete")
    second = client.delete("/api/v1/chat/sessions/owned-delete")
    assert first.status_code == 200
    assert first.json() == {"code": "OK", "message": "success", "data": None}
    assert second.status_code == 200
    assert saver.deleted_threads == []
    assert len(current_session.statements) == 2
    assert current_session.committed == 0

    # 3. 用户 99 的会话快照仍然完整。
    snapshot = await agent.aget_state({"configurable": {"thread_id": "tenant-a:99:owned-delete"}})
    assert snapshot.values["messages"][-1].content == "默认回答 [1]"


async def test_delete_chat_session_checkpointer_failure_keeps_summary() -> None:
    """验证 checkpointer 删除失败时返回 500，且不删除摘要表记录。"""
    # 1. 构造 checkpointer 删除必失败的 Agent 和存在的摘要记录。
    saver = _SpySaver()
    saver.fail_delete = True
    agent, _, _ = _make_agent(saver=saver)
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    row = ChatSession(
        session_id="delete-fail",
        tenant_id="tenant-a",
        user_id=2,
        title="删除失败",
        message_count=2,
        created_at=now,
        updated_at=now,
    )
    delete_session = _FakeSession(results=[_FakeResult([row])])
    client = _build_client(agent, session=delete_session)

    # 2. 接口返回脱敏 500，摘要行未执行删除也没有提交事务。
    response = client.delete("/api/v1/chat/sessions/delete-fail")
    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "服务器内部错误",
        "data": None,
    }
    assert "checkpointer-delete-failed" not in response.text
    assert len(delete_session.statements) == 1
    assert delete_session.committed == 0


def test_delete_chat_session_requires_bearer_token() -> None:
    """验证未登录调用删除接口返回 401。"""
    # 1. 不覆盖认证依赖，直接访问删除接口。
    agent, _, _ = _make_agent()
    client = _build_client(agent, override_auth=False)
    response = client.delete("/api/v1/chat/sessions/any-session")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


class _TracingObservation:
    """记录 Langfuse 观察更新内容的测试替身。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self.updates: list[dict[str, Any]] = []

    def update(self, **kwargs: Any) -> None:
        """记录观察更新参数。"""
        self.updates.append(kwargs)


class _TracingClient:
    """记录 Langfuse 观察调用的测试客户端替身。"""

    def __init__(self) -> None:
        self.start_calls: list[dict[str, Any]] = []
        self.observations: list[_TracingObservation] = []

    @contextmanager
    def start_as_current_observation(self, **kwargs: Any) -> Iterator[_TracingObservation]:
        """记录观察参数并返回观察替身。"""
        observation = _TracingObservation(str(kwargs.get("name", "")))
        self.start_calls.append(kwargs)
        self.observations.append(observation)
        yield observation


def _enable_fake_tracing(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[_TracingClient, list[dict[str, Any]]]:
    """为问答服务注入假 Langfuse 客户端并记录属性传播参数。"""
    # 1. 替换追踪模块的客户端、属性传播和回调处理器。
    client = _TracingClient()
    propagate_calls: list[dict[str, Any]] = []

    @contextmanager
    def fake_propagate(**kwargs: Any) -> Iterator[None]:
        propagate_calls.append(kwargs)
        yield

    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "propagate_attributes", fake_propagate)
    monkeypatch.setattr(tracing_module, "CallbackHandler", lambda: BaseCallbackHandler())
    return client, propagate_calls


async def test_chat_service_traces_request_with_langfuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证非流式问答创建 Langfuse trace 并记录节点子观察。"""
    # 1. 启用假追踪并执行一次业务问答。
    client, propagate_calls = _enable_fake_tracing(monkeypatch)
    _, service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=_make_llm("追踪回答 [1]"),
    )
    result = await service.answer(
        ChatRequest(question="如何排查 429？"),
        TEST_SCOPE,
        2,
        "trace-session-1",
    )

    # 2. 根 trace 使用业务 trace_id 的确定性映射，并传播用户和会话属性。
    root_call = client.start_calls[0]
    assert root_call["trace_context"] == {
        "trace_id": Langfuse.create_trace_id(seed=result.trace_id)
    }
    assert root_call["name"] == "chat"
    assert root_call["as_type"] == "agent"
    assert root_call["input"] == {"question": "如何排查 429？"}
    assert propagate_calls[0]["user_id"] == "tenant-a:2"
    assert propagate_calls[0]["session_id"] == "trace-session-1"
    assert propagate_calls[0]["trace_name"] == "chat"

    # 3. 检索、证据判断和生成节点创建子观察，根观察输出最终结果摘要。
    names = [call["name"] for call in client.start_calls]
    assert names == ["chat", "retrieval", "judge_evidence", "generate"]
    root_output = client.observations[0].updates[-1]["output"]
    assert root_output["answer"] == "追踪回答 [1]"
    assert root_output["refused"] is False
    assert root_output["citation_parent_ids"] == ["sop-a#p000"]
    retrieval_output = client.observations[1].updates[-1]["output"]
    assert retrieval_output["result_count"] == 1
    assert retrieval_output["results"][0]["parent_id"] == "sop-a#p000"


async def test_chat_stream_traces_request_with_langfuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证流式问答同样创建 Langfuse trace 并在结束时写入结果摘要。"""
    # 1. 启用假追踪并消费一次流式问答。
    client, _ = _enable_fake_tracing(monkeypatch)
    _, service, _ = _make_agent(
        retriever=_FakeRetriever([_make_retrieved()]),
        llm=_make_llm("流式追踪回答 [1]"),
    )
    request = ChatRequest(question="如何排查 429？", stream=True)
    session_id = await service.prepare_session(request, TEST_SCOPE, 2)
    frames = [frame async for frame in service.stream_answer(request, TEST_SCOPE, 2, session_id)]

    # 2. 最终 result 的 trace_id 与 Langfuse 根 trace 一致，并记录最终输出。
    events = _parse_sse("".join(frames))
    data = events[-1][1]["data"]
    assert client.start_calls[0]["trace_context"] == {
        "trace_id": Langfuse.create_trace_id(seed=data["trace_id"])
    }
    root_output = client.observations[0].updates[-1]["output"]
    assert root_output["answer"] == "流式追踪回答 [1]"
    assert root_output["citation_parent_ids"] == ["sop-a#p000"]
