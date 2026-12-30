"""评测数据集加载与 gold 父块映射。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.core.config import PROJECT_ROOT, get_settings
from app.modules.eval.exceptions import EvalDatasetError
from app.modules.eval.schemas import EvalCategory

# 评测集支持的六个类别，顺序与前端筛选项保持一致。
ALL_EVAL_CATEGORIES: tuple[EvalCategory, ...] = (
    "single_doc",
    "multi_doc",
    "table_code_error",
    "edition_diff",
    "no_answer",
    "permission",
)


@dataclass(frozen=True, slots=True)
class GoldEvidence:
    """评测用例中的一条 gold 证据定位信息。"""

    doc_id: str
    heading_path: tuple[str, ...]
    title: str


@dataclass(frozen=True, slots=True)
class EvalCase:
    """单条评测用例。"""

    eval_id: str
    category: EvalCategory
    question: str
    tenant_id: str
    role: str
    required_edition: str
    expected_behavior: str
    should_cite: bool
    gold_evidence: tuple[GoldEvidence, ...]
    restricted_source_ids: tuple[str, ...]
    reference_answer: str
    answerability: str


@dataclass(frozen=True, slots=True)
class ParentChunkRef:
    """构建 gold 父块映射所需的父块摘要。"""

    parent_id: str
    doc_id: str
    heading_path: tuple[str, ...]
    title: str
    content: str


def get_eval_cases_path() -> Path:
    """返回固定评测数据文件路径。

    参数:
        无。

    返回值:
        服务端 `data/eval/eval_cases.jsonl` 的绝对路径。
    """
    # 1. 数据根目录支持配置为相对路径或绝对路径，默认相对项目根目录。
    data_dir = Path(get_settings().ingestion.data_dir)
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    return data_dir / "eval" / "eval_cases.jsonl"


def load_eval_cases(categories: list[EvalCategory] | None = None) -> list[EvalCase]:
    """读取固定评测集并按类别过滤。

    参数:
        categories: 可选的评测类别列表；None 表示全部类别。

    返回值:
        按文件顺序排列的评测用例列表。

    异常:
        EvalDatasetError: 数据文件缺失、JSON 非法或字段缺失。
    """
    path = get_eval_cases_path()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise EvalDatasetError() from exc

    # 1. 逐行解析 JSONL，忽略空行并校验必需字段。
    selected = set(categories) if categories else None
    cases: list[EvalCase] = []
    try:
        for line in lines:
            if not line.strip():
                continue
            payload = json.loads(line)
            case = _parse_case(payload)
            if selected is None or case.category in selected:
                cases.append(case)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise EvalDatasetError() from exc

    if not cases:
        raise EvalDatasetError()
    return cases


def _parse_case(payload: dict[str, object]) -> EvalCase:
    """把一行 JSON 转换为 EvalCase。"""
    # 1. 只读取固定字段，gold_evidence 转换为不可变元组。
    evidence = tuple(
        GoldEvidence(
            doc_id=str(item["doc_id"]),
            heading_path=tuple(str(part) for part in item.get("heading_path", [])),
            title=str(item.get("title", "")),
        )
        for item in payload.get("gold_evidence", [])
    )
    return EvalCase(
        eval_id=str(payload["eval_id"]),
        category=str(payload["category"]),  # type: ignore[arg-type]
        question=str(payload["question"]),
        tenant_id=str(payload["tenant_id"]),
        role=str(payload["role"]),
        required_edition=str(payload["required_edition"]),
        expected_behavior=str(payload["expected_behavior"]),
        should_cite=bool(payload.get("should_cite", False)),
        gold_evidence=evidence,
        restricted_source_ids=tuple(str(item) for item in payload.get("restricted_source_ids", [])),
        reference_answer=str(payload.get("reference_answer", "")),
        answerability=str(payload.get("answerability", "")),
    )


def _normalize_text(value: str) -> str:
    """归一化标题或正文文本，忽略大小写和多余空白。"""
    # 1. 合并连续空白并转小写，避免标题格式差异影响匹配。
    return re.sub(r"\s+", " ", value).strip().lower()


def _normalize_heading_path(path: tuple[str, ...]) -> tuple[str, ...]:
    """归一化标题路径，忽略空段和格式差异。"""
    # 1. 逐段归一化并过滤空标题。
    normalized = (_normalize_text(part) for part in path)
    return tuple(part for part in normalized if part)


def _segments_match(left: str, right: str) -> bool:
    """判断两个标题段是否相同或互为前缀。"""
    # 1. 兼容“Professional”与“Professional Team”这类标题文本差异。
    left_text = _normalize_text(left)
    right_text = _normalize_text(right)
    if not left_text or not right_text:
        return False
    return (
        left_text == right_text
        or left_text.startswith(right_text)
        or right_text.startswith(left_text)
    )


def _common_prefix_len(left: tuple[str, ...], right: tuple[str, ...]) -> int:
    """返回两个标题路径的最长公共前缀长度。"""
    # 1. 逐级比较，遇到不匹配的标题立即停止。
    length = 0
    for left_part, right_part in zip(left, right, strict=False):
        if not _segments_match(left_part, right_part):
            break
        length += 1
    return length


def _is_prefix_related(left: tuple[str, ...], right: tuple[str, ...]) -> bool:
    """判断两个非空标题路径是否互为前缀。"""
    # 1. 空标题路径不参与前缀匹配，避免回退到文档根父块造成误判。
    if not left or not right:
        return False
    return _common_prefix_len(left, right) == min(len(left), len(right))


def _leaf_matches(parent: ParentChunkRef, leaf: str) -> bool:
    """判断 gold 标题末段是否出现在父块标题或正文中。"""
    # 1. 归一化后匹配标题或正文，兼容 Markdown 标题和正文中的文字差异。
    target = _normalize_text(leaf)
    if not target:
        return False
    return target in _normalize_text(parent.title) or target in _normalize_text(parent.content)


def build_gold_parent_map(
    cases: list[EvalCase],
    parents: list[ParentChunkRef],
) -> dict[str, set[str]]:
    """把旧 gold_evidence 映射到当前分块的 parent_id 集合。

    参数:
        cases: 评测用例列表。
        parents: 当前 PostgreSQL 中的父块摘要列表。

    返回值:
        eval_id -> gold parent_id 集合；无 gold 证据的用例为空集合。
    """
    # 1. 按 doc_id 分组父块，避免每条证据扫描全部父块。
    parents_by_doc: dict[str, list[ParentChunkRef]] = {}
    for parent in parents:
        parents_by_doc.setdefault(parent.doc_id, []).append(parent)

    # 2. 逐条 gold 证据匹配：精确路径 -> 标题段前缀 -> 标题末段/标题文本兜底。
    result: dict[str, set[str]] = {}
    for case in cases:
        matched_ids: set[str] = set()
        for evidence in case.gold_evidence:
            candidates = parents_by_doc.get(evidence.doc_id, [])
            if not candidates:
                continue

            # 3. 归一化标题路径完全一致时直接命中。
            normalized_evidence = _normalize_heading_path(evidence.heading_path)
            exact = [
                parent
                for parent in candidates
                if _normalize_heading_path(parent.heading_path) == normalized_evidence
            ]
            if exact:
                matched_ids.update(parent.parent_id for parent in exact)
                continue

            # 4. 非空标题路径互为前缀时取最长公共前缀，多候选再用末段标题收窄。
            related = [
                parent
                for parent in candidates
                if _is_prefix_related(parent.heading_path, evidence.heading_path)
            ]
            if related:
                max_common = max(
                    _common_prefix_len(parent.heading_path, evidence.heading_path)
                    for parent in related
                )
                best = [
                    parent
                    for parent in related
                    if _common_prefix_len(parent.heading_path, evidence.heading_path) == max_common
                ]
                if len(best) > 1 and evidence.heading_path:
                    narrowed = [
                        parent
                        for parent in best
                        if _leaf_matches(parent, evidence.heading_path[-1])
                    ]
                    if narrowed:
                        best = narrowed
                matched_ids.update(parent.parent_id for parent in best)
                continue

            # 5. 标题路径无法匹配时，用 gold 末段标题或证据标题在候选父块中兜底匹配。
            fallback_text = evidence.heading_path[-1] if evidence.heading_path else evidence.title
            if fallback_text:
                fallback = [parent for parent in candidates if _leaf_matches(parent, fallback_text)]
                if fallback:
                    matched_ids.update(parent.parent_id for parent in fallback)
        result[case.eval_id] = matched_ids
    return result
