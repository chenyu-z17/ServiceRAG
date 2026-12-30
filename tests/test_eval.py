from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse
from pydantic import ValidationError

import app.modules.eval.dataset as eval_dataset_module
import app.modules.eval.router as eval_router_module
import app.modules.eval.runner as eval_runner_module
import app.observability.tracing as tracing_module
from app.core.access import AccessScope
from app.core.exception_handlers import register_exception_handlers
from app.core.schemas import PageResult
from app.infra.database import get_session
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.service import CurrentUser
from app.modules.eval.dataset import (
    ALL_EVAL_CATEGORIES,
    EvalCase,
    GoldEvidence,
    ParentChunkRef,
    build_gold_parent_map,
    load_eval_cases,
)
from app.modules.eval.exceptions import (
    EvalAdminForbiddenError,
    EvalDatasetError,
    EvalRunConflictError,
    EvalRunNotFoundError,
)
from app.modules.eval.metrics import (
    CaseEvalResult,
    aggregate_metrics,
    build_judge_prompt,
    compute_retrieval_metrics,
    extract_token_count,
    parse_judge_scores,
)
from app.modules.eval.models import EvalRun
from app.modules.eval.router import router as eval_router
from app.modules.eval.runner import EvalRunner, _build_scope
from app.modules.eval.schemas import (
    EvalMetrics,
    EvalRunAccepted,
    EvalRunDetail,
    EvalRunRequest,
    EvalRunSummary,
)
from app.modules.eval.service import EvalService


def _platform_scope() -> AccessScope:
    """返回平台管理员权限范围。"""
    return AccessScope(tenant_id="platform", role="platform_admin", editions=("cloud",))


def _admin_scope() -> AccessScope:
    """返回普通租户管理员权限范围。"""
    return AccessScope(tenant_id="tenant-a", role="admin", editions=("cloud",))


def _make_case(
    eval_id: str = "SD-001",
    *,
    category: str = "single_doc",
    expected_behavior: str = "answer_with_citation",
    gold_evidence: tuple[GoldEvidence, ...] = (),
    restricted_source_ids: tuple[str, ...] = (),
) -> EvalCase:
    """构造测试评测用例。"""
    return EvalCase(
        eval_id=eval_id,
        category=category,  # type: ignore[arg-type]
        question="如何重置管理员密码？",
        tenant_id="tenant-a",
        role="admin",
        required_edition="both",
        expected_behavior=expected_behavior,
        should_cite=True,
        gold_evidence=gold_evidence,
        restricted_source_ids=restricted_source_ids,
        reference_answer="参考答案",
        answerability="answerable",
    )


def _make_run(
    run_id: str = "eval_20261229_001",
    *,
    status: str = "pending",
    metrics: dict[str, Any] | None = None,
) -> EvalRun:
    """构造带时间字段的测试评测批次。"""
    run = EvalRun(
        run_id=run_id,
        status=status,
        total_cases=10,
        categories=["single_doc", "no_answer"],
        k=8,
        metrics=metrics,
    )
    run.created_at = datetime(2026, 12, 29, 8, 0, tzinfo=UTC)
    run.started_at = None
    run.finished_at = None
    return run


def _sample_metrics() -> EvalMetrics:
    """返回完整的 11 项测试指标。"""
    return EvalMetrics(
        recall_at_k=0.8,
        mrr=0.75,
        ndcg=0.7,
        answer_accuracy=0.9,
        faithfulness=0.85,
        citation_accuracy=0.8,
        no_answer_accuracy=1.0,
        acl_leakage_rate=0.0,
        latency_p50_ms=120,
        latency_p95_ms=300,
        token_cost=0.25,
    )


def test_eval_request_schema_validation_and_deduplication() -> None:
    """验证评测请求默认值、类别去重、空数组和字段约束。"""
    default_request = EvalRunRequest.model_validate({})
    assert default_request.categories is None
    assert default_request.k == 8

    deduplicated = EvalRunRequest.model_validate(
        {"categories": ["single_doc", "permission", "single_doc"], "k": 20}
    )
    assert deduplicated.categories == ["single_doc", "permission"]
    assert deduplicated.k == 20

    empty_categories = EvalRunRequest.model_validate({"categories": []})
    assert empty_categories.categories is None

    invalid_payloads = [
        {"k": 0},
        {"k": 21},
        {"k": "8"},
        {"k": True},
        {"categories": ["unknown"]},
        {"cases_path": "data/eval/eval_cases.jsonl"},
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            EvalRunRequest.model_validate(payload)


def test_load_eval_cases_from_fixed_dataset() -> None:
    """验证固定评测集可读取并支持按类别过滤。"""
    cases = load_eval_cases()
    assert len(cases) == 80
    assert {case.category for case in cases} == set(ALL_EVAL_CATEGORIES)

    permission_cases = load_eval_cases(["permission"])
    assert len(permission_cases) == 5
    assert all(case.category == "permission" for case in permission_cases)
    assert all(case.eval_id for case in permission_cases)


def test_load_eval_cases_raises_dataset_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
) -> None:
    """验证评测数据缺失或为空时抛出统一数据异常。"""
    missing = tmp_path / "missing.jsonl"
    monkeypatch.setattr(eval_dataset_module, "get_eval_cases_path", lambda: missing)
    with pytest.raises(EvalDatasetError):
        load_eval_cases()

    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n", encoding="utf-8")
    monkeypatch.setattr(eval_dataset_module, "get_eval_cases_path", lambda: empty)
    with pytest.raises(EvalDatasetError):
        load_eval_cases()


def test_build_gold_parent_map_matches_exact_and_prefix() -> None:
    """验证 gold 证据按标题路径精确匹配、最长前缀匹配并收窄多候选。"""
    case = _make_case(
        gold_evidence=(
            GoldEvidence(doc_id="doc-a", heading_path=("部署", "Docker"), title="Docker"),
            GoldEvidence(doc_id="doc-b", heading_path=("鉴权", "令牌", "刷新"), title="刷新"),
            GoldEvidence(doc_id="doc-c", heading_path=("不存在",), title="不存在"),
        )
    )
    parents = [
        ParentChunkRef("p1", "doc-a", ("部署", "Docker"), "Docker", "内容"),
        ParentChunkRef("p2", "doc-b", ("鉴权",), "鉴权", "令牌 刷新"),
        ParentChunkRef("p3", "doc-b", ("鉴权",), "鉴权", "其他内容"),
    ]

    gold_map = build_gold_parent_map([case], parents)
    assert gold_map["SD-001"] == {"p1", "p2"}


def test_build_gold_parent_map_normalizes_heading_segments_and_avoids_root_fallback() -> None:
    """验证标题段前缀差异可命中，且无匹配时不回退到根父块。"""
    cases = [
        _make_case(
            "TCE-004",
            gold_evidence=(
                GoldEvidence(
                    doc_id="doc-logs",
                    heading_path=("管理归档日志 Professional Team", "下载"),
                    title="管理归档日志 Professional Team",
                ),
            ),
        ),
        _make_case(
            "SD-999",
            gold_evidence=(
                GoldEvidence(doc_id="doc-root", heading_path=("不存在",), title="不存在"),
            ),
        ),
        _make_case(
            "ED-008",
            gold_evidence=(
                GoldEvidence(
                    doc_id="doc-root",
                    heading_path=("在 Langfuse 中查看监控数据",),
                    title="在 Langfuse 中查看监控数据",
                ),
            ),
        ),
    ]
    parents = [
        ParentChunkRef("logs-root", "doc-logs", (), "日志", "文档简介"),
        ParentChunkRef(
            "logs-p007",
            "doc-logs",
            ("管理归档日志 Professional",),
            "管理归档日志 Professional",
            "## 管理归档日志 Professional Team\n### 下载",
        ),
        ParentChunkRef(
            "root-p000",
            "doc-root",
            (),
            "集成 Langfuse",
            "## 在 Langfuse 中查看监控数据\n正文",
        ),
    ]

    gold_map = build_gold_parent_map(cases, parents)
    assert gold_map["TCE-004"] == {"logs-p007"}
    assert gold_map["SD-999"] == set()
    assert gold_map["ED-008"] == {"root-p000"}


def test_compute_retrieval_metrics() -> None:
    """验证 Recall@K、MRR 和 nDCG@K 计算及边界情况。"""
    metrics = compute_retrieval_metrics(["a", "b", "c"], {"b", "d"}, 3)
    assert metrics == {"recall_at_k": 0.5, "mrr": 0.5, "ndcg": 0.3869}

    assert compute_retrieval_metrics([], {"b"}, 3) == {
        "recall_at_k": 0.0,
        "mrr": 0.0,
        "ndcg": 0.0,
    }
    assert compute_retrieval_metrics(["a"], set(), 3) == {
        "recall_at_k": 0.0,
        "mrr": 0.0,
        "ndcg": 0.0,
    }
    assert compute_retrieval_metrics(["a", "b"], {"b"}, 1)["mrr"] == 0.0


def test_build_judge_prompt_keeps_evidence_after_1200_chars() -> None:
    """验证评审提示词保留父块 1200 字符之后的证据内容。"""
    case = _make_case()
    content = "开头" * 700 + "关键答案位于末尾"
    prompt = build_judge_prompt(
        case,
        "模型回答 [1]",
        [{"index": 1, "doc_id": "doc-a", "parent_id": "p1", "title": "配置", "content": content}],
        [{"index": 1, "doc_id": "doc-a", "parent_id": "p1", "title": "配置"}],
    )
    assert "关键答案位于末尾" in prompt
    assert 1200 < len(content) < 2000


def test_parse_judge_scores_and_extract_token_count() -> None:
    """验证 LLM 评审分数解析、裁剪和 token 数提取。"""
    scores = parse_judge_scores(
        '评审结果：{"answer_accuracy": 0.9, "faithfulness": 1.2, "citation_accuracy": -0.1}'
    )
    assert scores is not None
    assert scores.answer_accuracy == 0.9
    assert scores.faithfulness == 1.0
    assert scores.citation_accuracy == 0.0

    assert parse_judge_scores("无法评分") is None
    assert parse_judge_scores('{"answer_accuracy": 0.9}') is None
    assert parse_judge_scores('{"answer_accuracy": true, "faithfulness": 1, "citation": 1}') is None

    state = {
        "messages": [
            SimpleNamespace(usage_metadata={"total_tokens": 120}),
            SimpleNamespace(usage_metadata={"input_tokens": 30, "output_tokens": 20}),
            SimpleNamespace(usage_metadata=None),
        ]
    }
    assert extract_token_count(state) == 170
    assert extract_token_count({"question": "这是一个评测问题", "answer": "这是模型回答内容"}) == 4


def test_aggregate_metrics_calculates_all_fields() -> None:
    """验证 11 项汇总指标的平均值、分位数和 token_cost 口径。"""
    results = [
        CaseEvalResult(
            eval_id="1",
            category="single_doc",
            question="q1",
            status="completed",
            answer="a1",
            refused=False,
            latency_ms=100,
            token_count=200,
            metrics={
                "has_gold": True,
                "recall_at_k": 1.0,
                "mrr": 1.0,
                "ndcg": 1.0,
                "answer_accuracy": 0.8,
                "faithfulness": 0.9,
                "citation_accuracy": 0.7,
            },
        ),
        CaseEvalResult(
            eval_id="2",
            category="no_answer",
            question="q2",
            status="completed",
            answer="",
            refused=True,
            latency_ms=300,
            token_count=400,
            metrics={"has_gold": False, "no_answer_correct": True},
        ),
        CaseEvalResult(
            eval_id="3",
            category="permission",
            question="q3",
            status="completed",
            answer="a3",
            refused=True,
            latency_ms=200,
            token_count=300,
            metrics={"has_gold": False, "acl_leakage": False},
        ),
        CaseEvalResult(
            eval_id="4",
            category="single_doc",
            question="q4",
            status="failed",
            answer=None,
            refused=False,
            latency_ms=None,
            token_count=None,
            metrics={},
            error_message="单条用例评测失败",
        ),
    ]

    metrics = aggregate_metrics(results)
    assert metrics.recall_at_k == 1.0
    assert metrics.mrr == 1.0
    assert metrics.ndcg == 1.0
    assert metrics.answer_accuracy == 0.8
    assert metrics.faithfulness == 0.9
    assert metrics.citation_accuracy == 0.7
    assert metrics.no_answer_accuracy == 1.0
    assert metrics.acl_leakage_rate == 0.0
    assert metrics.latency_p50_ms == 200
    assert metrics.latency_p95_ms == 290
    assert metrics.token_cost == 0.3


class _FakeTransaction:
    """记录事务进入与退出的异步事务替身。"""

    def __init__(self, session: _FakeSession) -> None:
        self._session = session

    async def __aenter__(self) -> _FakeTransaction:
        """进入事务。"""
        self._session.transaction_entered += 1
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """记录异常回滚。"""
        if exc is not None:
            self._session.rollback_count += 1
        return False


class _FakeSession:
    """提供 begin 的会话替身。"""

    def __init__(self) -> None:
        self.transaction_entered = 0
        self.rollback_count = 0

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。"""
        return _FakeTransaction(self)


class _FakeEvalRepository:
    """评测服务单元测试使用的内存仓储替身。"""

    def __init__(self) -> None:
        self.active = False
        self.prefix_count = 0
        self.added_runs: list[EvalRun] = []
        self.runs: list[EvalRun] = []
        self.total = 0
        self.get_result: EvalRun | None = None
        self.recovered_count = 0
        self.list_calls: list[tuple[int, int]] = []
        self.recover_calls: list[datetime] = []

    async def has_active_run(self) -> bool:
        """返回是否存在活动批次。"""
        return self.active

    async def count_runs_for_prefix(self, prefix: str) -> int:
        """返回当天已有批次数量。"""
        assert prefix.startswith("eval_")
        return self.prefix_count

    async def create_run(self, run: EvalRun) -> EvalRun:
        """记录新增批次并补齐创建时间。"""
        run.created_at = datetime.now(UTC)
        self.added_runs.append(run)
        return run

    async def list_runs(self, *, page: int, page_size: int) -> tuple[list[EvalRun], int]:
        """记录分页参数并返回预设批次。"""
        self.list_calls.append((page, page_size))
        return self.runs, self.total

    async def get_run(self, run_id: str) -> EvalRun | None:
        """返回预设批次详情。"""
        return self.get_result

    async def recover_interrupted_runs(self, now: datetime) -> int:
        """记录恢复调用并返回预设数量。"""
        self.recover_calls.append(now)
        return self.recovered_count


def test_eval_service_permission_and_create_conflict() -> None:
    """验证评测服务仅允许平台管理员并阻止并发批次。"""
    repository = _FakeEvalRepository()
    service = EvalService(_FakeSession(), repository)  # type: ignore[arg-type]

    with pytest.raises(EvalAdminForbiddenError):
        asyncio.run(service.create_run(_admin_scope(), EvalRunRequest()))

    repository.active = True
    with pytest.raises(EvalRunConflictError):
        asyncio.run(service.create_run(_platform_scope(), EvalRunRequest()))

    repository.active = False
    repository.prefix_count = 2
    accepted = asyncio.run(
        service.create_run(
            _platform_scope(),
            EvalRunRequest.model_validate({"categories": ["permission"], "k": 5}),
        )
    )
    assert accepted.status == "pending"
    assert accepted.total_cases == 5
    assert accepted.run_id.startswith("eval_")
    assert accepted.run_id.endswith("_003")
    run = repository.added_runs[0]
    assert run.categories == ["permission"]
    assert run.k == 5
    assert run.total_cases == 5


def test_eval_service_list_detail_and_recover() -> None:
    """验证评测列表分页、详情指标和启动恢复。"""
    repository = _FakeEvalRepository()
    service = EvalService(_FakeSession(), repository)  # type: ignore[arg-type]

    with pytest.raises(EvalAdminForbiddenError):
        asyncio.run(service.list_runs(_admin_scope()))
    with pytest.raises(EvalAdminForbiddenError):
        asyncio.run(service.get_run(_admin_scope(), "eval_20261229_001"))

    repository.runs = [_make_run()]
    repository.total = 1
    page = asyncio.run(service.list_runs(_platform_scope(), page=2, page_size=5))
    assert repository.list_calls == [(2, 5)]
    assert page.total == 1
    assert page.items[0].run_id == "eval_20261229_001"

    with pytest.raises(EvalRunNotFoundError):
        asyncio.run(service.get_run(_platform_scope(), "missing"))

    completed = _make_run(status="completed", metrics=_sample_metrics().model_dump())
    repository.get_result = completed
    detail = asyncio.run(service.get_run(_platform_scope(), completed.run_id))
    assert detail.status == "completed"
    assert detail.metrics is not None
    assert detail.metrics.token_cost == 0.25

    repository.recovered_count = 2
    assert asyncio.run(service.recover_interrupted_runs()) == 2
    assert len(repository.recover_calls) == 1


class _FakeRouteService:
    """记录评测路由调用并返回预设结果的替身。"""

    create_result: EvalRunAccepted | None = None
    list_result: PageResult[EvalRunSummary] | None = None
    detail_result: EvalRunDetail | None = None
    error: Exception | None = None
    calls: list[dict[str, Any]] = []

    def __init__(self, session: Any) -> None:
        self.session = session

    async def create_run(self, scope: AccessScope, request: EvalRunRequest) -> EvalRunAccepted:
        """记录创建调用。"""
        self.__class__.calls.append({"method": "create", "scope": scope, "request": request})
        if self.__class__.error is not None:
            raise self.__class__.error
        assert self.__class__.create_result is not None
        return self.__class__.create_result

    async def list_runs(self, scope: AccessScope, **kwargs: Any) -> PageResult[EvalRunSummary]:
        """记录列表调用。"""
        self.__class__.calls.append({"method": "list", "scope": scope, **kwargs})
        if self.__class__.error is not None:
            raise self.__class__.error
        assert self.__class__.list_result is not None
        return self.__class__.list_result

    async def get_run(self, scope: AccessScope, run_id: str) -> EvalRunDetail:
        """记录详情调用。"""
        self.__class__.calls.append({"method": "detail", "scope": scope, "run_id": run_id})
        if self.__class__.error is not None:
            raise self.__class__.error
        assert self.__class__.detail_result is not None
        return self.__class__.detail_result


class _FakeRunner:
    """记录后台评测任务启动的替身。"""

    started: list[dict[str, Any]] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def run(self) -> None:
        """记录任务执行。"""
        self.__class__.started.append(self.kwargs)


def _make_current_user(role: str = "platform_admin") -> CurrentUser:
    """构造当前用户。"""
    return CurrentUser(
        user_id=1,
        username="admin-platform",
        email="admin-platform@example.com",
        display_name="Platform Admin",
        avatar_key=None,
        tenant_id="platform",
        role=role,
        editions=("cloud",),
    )


def _build_eval_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    with_dependencies: bool = True,
    role: str = "platform_admin",
) -> TestClient:
    """挂载评测路由并注入替身依赖。"""
    test_app = FastAPI()
    register_exception_handlers(test_app)
    test_app.include_router(eval_router)
    if with_dependencies:
        test_app.state.agent = SimpleNamespace()
        test_app.state.retriever = SimpleNamespace()
    test_app.state.eval_tasks = set()

    async def fake_user() -> CurrentUser:
        """返回预设当前用户。"""
        return _make_current_user(role)

    async def fake_session() -> AsyncIterator[Any]:
        """返回空会话替身。"""
        yield SimpleNamespace()

    test_app.dependency_overrides[get_current_user] = fake_user
    test_app.dependency_overrides[get_session] = fake_session
    monkeypatch.setattr(eval_router_module, "EvalService", _FakeRouteService)
    monkeypatch.setattr(eval_router_module, "EvalRunner", _FakeRunner)
    return TestClient(test_app)


@pytest.fixture(autouse=True)
def _reset_eval_fakes() -> None:
    """重置评测路由与后台任务替身。"""
    _FakeRouteService.calls = []
    _FakeRouteService.error = None
    _FakeRunner.started = []


def test_eval_routes_trigger_list_and_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证评测三个路由的参数、状态码、响应结构和后台任务启动。"""
    _FakeRouteService.create_result = EvalRunAccepted(
        run_id="eval_20261229_001",
        status="pending",
        total_cases=5,
    )
    summary = EvalRunSummary(
        run_id="eval_20261229_001",
        status="pending",
        total_cases=5,
        categories=["permission"],
        k=5,
        created_at=datetime(2026, 12, 29, 8, 0, tzinfo=UTC),
        started_at=None,
        finished_at=None,
    )
    _FakeRouteService.list_result = PageResult[EvalRunSummary](
        items=[summary],
        page=1,
        page_size=20,
        total=1,
    )
    _FakeRouteService.detail_result = EvalRunDetail(
        run_id="eval_20261229_001",
        status="completed",
        total_cases=5,
        metrics=_sample_metrics(),
        started_at=datetime(2026, 12, 29, 8, 1, tzinfo=UTC),
        finished_at=datetime(2026, 12, 29, 8, 2, tzinfo=UTC),
    )
    client = _build_eval_client(monkeypatch)

    accepted = client.post("/api/v1/eval/run", json={"categories": ["permission"], "k": 5})
    assert accepted.status_code == 202
    assert accepted.json()["data"] == {
        "run_id": "eval_20261229_001",
        "status": "pending",
        "total_cases": 5,
    }
    assert _FakeRouteService.calls[0]["scope"].role == "platform_admin"
    assert _FakeRouteService.calls[0]["request"].categories == ["permission"]
    assert _FakeRunner.started[0]["run_id"] == "eval_20261229_001"
    assert _FakeRunner.started[0]["categories"] == ["permission"]
    assert _FakeRunner.started[0]["k"] == 5

    listed = client.get("/api/v1/eval/runs?page=1&page_size=20")
    assert listed.status_code == 200
    assert listed.json()["data"]["items"][0]["run_id"] == "eval_20261229_001"
    assert _FakeRouteService.calls[1]["page"] == 1
    assert _FakeRouteService.calls[1]["page_size"] == 20

    detail = client.get("/api/v1/eval/runs/eval_20261229_001")
    assert detail.status_code == 200
    assert detail.json()["data"]["metrics"]["token_cost"] == 0.25
    assert _FakeRouteService.calls[2]["run_id"] == "eval_20261229_001"

    invalid_k = client.post("/api/v1/eval/run", json={"k": 21})
    assert invalid_k.status_code == 422
    assert invalid_k.json()["code"] == "VALIDATION_ERROR"
    invalid_extra = client.post("/api/v1/eval/run", json={"cases_path": "x.jsonl"})
    assert invalid_extra.status_code == 422
    invalid_page = client.get("/api/v1/eval/runs?page_size=101")
    assert invalid_page.status_code == 422


def test_eval_routes_map_errors_and_missing_dependencies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证评测路由的业务错误映射与依赖缺失 503。"""
    client = _build_eval_client(monkeypatch)
    _FakeRouteService.error = EvalAdminForbiddenError()
    forbidden = client.post("/api/v1/eval/run", json={})
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    _FakeRouteService.error = EvalRunConflictError()
    conflict = client.post("/api/v1/eval/run", json={})
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "CONFLICT"

    _FakeRouteService.error = EvalRunNotFoundError()
    missing = client.get("/api/v1/eval/runs/missing")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    unavailable_client = _build_eval_client(monkeypatch, with_dependencies=False)
    unavailable = unavailable_client.post("/api/v1/eval/run", json={})
    assert unavailable.status_code == 503
    assert unavailable.json()["code"] == "SERVICE_UNAVAILABLE"


class _FakeRetriever:
    """返回预设检索结果的检索器替身。"""

    def __init__(self, items: list[Any]) -> None:
        self._items = items
        self.calls: list[dict[str, Any]] = []

    async def retrieve(
        self,
        query: str,
        *,
        scope: AccessScope,
        k: int | None = None,
    ) -> list[Any]:
        """记录调用并返回预设结果。"""
        self.calls.append({"query": query, "scope": scope, "k": k})
        return self._items


class _FakeAgent:
    """返回预设最终状态的问答 Agent 替身。"""

    checkpointer = None

    def __init__(self, state: dict[str, Any]) -> None:
        self._state = state
        self.calls: list[dict[str, Any]] = []

    async def ainvoke(
        self,
        payload: dict[str, Any],
        *,
        config: dict[str, Any],
        context: Any,
    ) -> dict[str, Any]:
        """记录调用并返回预设状态。"""
        self.calls.append({"payload": payload, "config": config, "context": context})
        return self._state


class _FakeJudgeLLM:
    """返回固定 JSON 评分并记录会话头绑定的评审模型替身。"""

    def __init__(self) -> None:
        self.bind_calls: list[dict[str, Any]] = []

    def bind(self, **kwargs: Any) -> _FakeJudgeLLM:
        """记录 bind_session_llm 传入的请求头和参数。"""
        self.bind_calls.append(kwargs)
        return self

    async def ainvoke(self, messages: list[Any], **kwargs: Any) -> Any:
        """返回固定评分。"""
        return SimpleNamespace(
            text='{"answer_accuracy": 0.9, "faithfulness": 0.8, "citation_accuracy": 0.7}'
        )


class _FakeRunnerSessionFactory:
    """提供异步会话上下文的工厂替身。"""

    def __init__(self, session: _FakeRunnerSession) -> None:
        self._session = session

    def __call__(self) -> _FakeRunnerSessionFactory:
        """返回自身作为异步上下文管理器。"""
        return self

    async def __aenter__(self) -> _FakeRunnerSession:
        """进入会话。"""
        return self._session

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        """退出会话。"""
        return False


class _FakeRunnerSession:
    """评测执行器使用的会话替身。"""

    def __init__(self) -> None:
        self.transaction_entered = 0

    def begin(self) -> _FakeTransaction:
        """创建假事务上下文。"""
        return _FakeTransaction(self)  # type: ignore[arg-type]


class _FakeRunnerRepository:
    """记录执行器状态变更与结果的仓储替身。"""

    records: dict[str, Any] = {}

    def __init__(self, session: Any) -> None:
        self.session = session

    async def list_parent_chunk_refs(self) -> list[ParentChunkRef]:
        """返回预设父块列表。"""
        return [ParentChunkRef("p1", "doc-a", ("部署",), "部署", "内容")]

    async def mark_running(self, run_id: str, started_at: datetime) -> None:
        """记录 running 状态。"""
        self.records["running"] = (run_id, started_at)

    async def add_results(self, results: list[Any]) -> None:
        """记录逐条结果。"""
        self.records["results"] = results

    async def mark_completed(
        self,
        run_id: str,
        metrics: dict[str, Any],
        finished_at: datetime,
    ) -> None:
        """记录完成状态和指标。"""
        self.records["completed"] = (run_id, metrics, finished_at)

    async def mark_failed(
        self,
        run_id: str,
        error_message: str,
        finished_at: datetime,
    ) -> None:
        """记录失败状态。"""
        self.records["failed"] = (run_id, error_message, finished_at)


def test_eval_runner_executes_cases_and_aggregates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证执行器逐条调用 Agent、复用上下文计算检索指标并保存汇总结果。"""
    _FakeRunnerRepository.records = {}
    monkeypatch.setattr(eval_runner_module, "EvalRepository", _FakeRunnerRepository)
    cases = [
        _make_case(
            "SD-001",
            gold_evidence=(GoldEvidence("doc-a", ("部署",), "部署"),),
        ),
        _make_case(
            "NA-001", category="no_answer", expected_behavior="refuse_insufficient_evidence"
        ),
    ]
    monkeypatch.setattr(eval_runner_module, "load_eval_cases", lambda categories: cases)

    state = {
        "answer": "请参考文档 [1]",
        "refused": False,
        "contexts": [{"parent_id": "p1", "doc_id": "doc-a", "content": "内容"}],
        "citations": [{"parent_id": "p1", "doc_id": "doc-a"}],
        "messages": [SimpleNamespace(usage_metadata={"total_tokens": 500})],
    }
    agent = _FakeAgent(state)
    session = _FakeRunnerSession()
    judge_llm = _FakeJudgeLLM()
    runner = EvalRunner(
        run_id="eval_20261229_001",
        categories=["single_doc", "no_answer"],
        k=8,
        agent=agent,  # type: ignore[arg-type]
        judge_llm=judge_llm,  # type: ignore[arg-type]
        session_factory=_FakeRunnerSessionFactory(session),  # type: ignore[arg-type]
    )

    asyncio.run(runner.run())

    repository = SimpleNamespace(**{"records": _FakeRunnerRepository.records})
    assert repository.records["running"][0] == "eval_20261229_001"
    assert len(repository.records["results"]) == 2
    first, second = repository.records["results"]
    assert first.status == "completed"
    assert first.metrics["recall_at_k"] == 1.0
    assert first.metrics["retrieved_parent_ids"] == ["p1"]
    assert first.metrics["answer_accuracy"] == 0.9
    assert first.metrics["faithfulness"] == 0.8
    assert first.metrics["citation_accuracy"] == 0.7
    assert second.metrics["no_answer_correct"] is False
    assert repository.records["completed"][0] == "eval_20261229_001"
    completed_metrics = repository.records["completed"][1]
    assert completed_metrics["recall_at_k"] == 1.0
    assert completed_metrics["token_cost"] == 0.5
    assert len(agent.calls) == 2
    assert agent.calls[0]["context"].scope == AccessScope(
        tenant_id="tenant-a",
        role="admin",
        editions=("cloud", "self-host"),
    )
    assert agent.calls[0]["config"]["configurable"]["thread_id"].startswith("eval:")
    assert judge_llm.bind_calls == [
        {"extra_headers": {"x-opencode-session": "eval-judge-eval_20261229_001"}}
    ]


def test_eval_runner_retries_transient_case_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证单条用例首次调用失败时会重试并最终记录为 completed。"""
    _FakeRunnerRepository.records = {}
    monkeypatch.setattr(eval_runner_module, "EvalRepository", _FakeRunnerRepository)
    monkeypatch.setattr(eval_runner_module, "CASE_RETRY_DELAY_SECONDS", 0)
    cases = [
        _make_case(
            "SD-001",
            gold_evidence=(GoldEvidence("doc-a", ("部署",), "部署"),),
        )
    ]
    monkeypatch.setattr(eval_runner_module, "load_eval_cases", lambda categories: cases)
    state = {
        "answer": "请参考文档 [1]",
        "refused": False,
        "contexts": [{"parent_id": "p1", "doc_id": "doc-a", "content": "内容"}],
        "citations": [{"parent_id": "p1", "doc_id": "doc-a"}],
        "messages": [SimpleNamespace(usage_metadata={"total_tokens": 500})],
    }

    class _FlakyAgent(_FakeAgent):
        """首次调用抛出连接异常、后续调用正常返回的 Agent 替身。"""

        async def ainvoke(
            self,
            payload: dict[str, Any],
            *,
            config: dict[str, Any],
            context: Any,
        ) -> dict[str, Any]:
            """模拟一次模型网关连接失败。"""
            if not self.calls:
                self.calls.append({"payload": payload, "config": config, "context": context})
                raise ConnectionError("transient")
            return await super().ainvoke(payload, config=config, context=context)

    agent = _FlakyAgent(state)
    runner = EvalRunner(
        run_id="eval_20261229_003",
        categories=["single_doc"],
        k=8,
        agent=agent,  # type: ignore[arg-type]
        judge_llm=_FakeJudgeLLM(),  # type: ignore[arg-type]
        session_factory=_FakeRunnerSessionFactory(_FakeRunnerSession()),  # type: ignore[arg-type]
    )

    asyncio.run(runner.run())

    results = _FakeRunnerRepository.records["results"]
    assert len(results) == 1
    assert results[0].status == "completed"
    assert results[0].metrics["recall_at_k"] == 1.0
    assert len(agent.calls) == 2


def test_eval_runner_marks_failed_on_dataset_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """验证评测数据加载失败时批次标记 failed。"""
    _FakeRunnerRepository.records = {}

    def raise_dataset_error(categories: list[str] | None = None) -> list[EvalCase]:
        raise EvalDatasetError()

    monkeypatch.setattr(eval_runner_module, "EvalRepository", _FakeRunnerRepository)
    monkeypatch.setattr(eval_runner_module, "load_eval_cases", raise_dataset_error)
    session = _FakeRunnerSession()
    runner = EvalRunner(
        run_id="eval_20261229_002",
        categories=["single_doc"],
        k=8,
        agent=_FakeAgent({}),  # type: ignore[arg-type]
        judge_llm=_FakeJudgeLLM(),  # type: ignore[arg-type]
        session_factory=_FakeRunnerSessionFactory(session),  # type: ignore[arg-type]
    )

    asyncio.run(runner.run())

    failed = _FakeRunnerRepository.records["failed"]
    assert failed[0] == "eval_20261229_002"
    assert failed[1] == "评测执行失败"


def test_build_scope_uses_required_edition() -> None:
    """验证评测用例按 required_edition 构造服务端权限范围。"""
    single = _build_scope(_make_case())
    assert single.editions == ("cloud", "self-host")
    case = EvalCase(
        eval_id="E-001",
        category="edition_diff",
        question="q",
        tenant_id="tenant-b",
        role="agent",
        required_edition="self-host",
        expected_behavior="answer_with_citation",
        should_cite=True,
        gold_evidence=(),
        restricted_source_ids=(),
        reference_answer="a",
        answerability="answerable",
    )
    scope = _build_scope(case)
    assert scope.tenant_id == "tenant-b"
    assert scope.role == "agent"
    assert scope.editions == ("self-host",)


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


def test_eval_runner_traces_case_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    """验证评测用例执行创建独立 Langfuse trace 并传入回调。"""
    # 1. 启用假追踪并执行一条可回答评测用例。
    _FakeRunnerRepository.records = {}
    monkeypatch.setattr(eval_runner_module, "EvalRepository", _FakeRunnerRepository)
    cases = [
        _make_case(
            "SD-001",
            gold_evidence=(GoldEvidence("doc-a", ("部署",), "部署"),),
        )
    ]
    monkeypatch.setattr(eval_runner_module, "load_eval_cases", lambda categories: cases)
    state = {
        "answer": "请参考文档 [1]",
        "refused": False,
        "contexts": [{"parent_id": "p1", "doc_id": "doc-a", "content": "内容"}],
        "citations": [{"parent_id": "p1", "doc_id": "doc-a"}],
        "messages": [SimpleNamespace(usage_metadata={"total_tokens": 500})],
    }
    client = _TracingClient()
    propagate_calls: list[dict[str, Any]] = []

    @contextmanager
    def fake_propagate(**kwargs: Any) -> Iterator[None]:
        propagate_calls.append(kwargs)
        yield

    monkeypatch.setattr(tracing_module, "_client", client)
    monkeypatch.setattr(tracing_module, "propagate_attributes", fake_propagate)
    monkeypatch.setattr(tracing_module, "CallbackHandler", lambda: BaseCallbackHandler())
    agent = _FakeAgent(state)
    runner = EvalRunner(
        run_id="eval_20261229_001",
        categories=["single_doc"],
        k=8,
        agent=agent,  # type: ignore[arg-type]
        judge_llm=_FakeJudgeLLM(),  # type: ignore[arg-type]
        session_factory=_FakeRunnerSessionFactory(_FakeRunnerSession()),  # type: ignore[arg-type]
    )

    asyncio.run(runner.run())

    # 2. Agent 输入携带评测 trace_id 和回调，Langfuse 根观察记录用例元数据和指标。
    trace_id = agent.calls[0]["payload"]["trace_id"]
    assert trace_id == "trace_eval_20261229_001_SD-001"
    assert len(agent.calls[0]["config"]["callbacks"]) == 1
    root_call = client.start_calls[0]
    assert root_call["trace_context"] == {"trace_id": Langfuse.create_trace_id(seed=trace_id)}
    assert root_call["name"] == "eval:SD-001"
    assert root_call["as_type"] == "agent"
    assert root_call["metadata"]["run_id"] == "eval_20261229_001"
    assert root_call["metadata"]["eval_id"] == "SD-001"
    assert root_call["metadata"]["category"] == "single_doc"
    assert propagate_calls[0]["user_id"] == "tenant-a:eval"
    assert propagate_calls[0]["tags"] == ["eval", "single_doc"]
    output = client.observations[0].updates[-1]["output"]
    assert output["recall_at_k"] == 1.0
    assert output["answer_accuracy"] == 0.9
    assert output["token_count"] == 500
