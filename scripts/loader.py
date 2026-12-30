"""读取 docs / sop / tickets 下的 Markdown 并映射为统一文档记录。"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import yaml

from scripts.exceptions import DocumentLoadError
from scripts.schemas import LoadedDocument, SourceType
from scripts.utils import json_safe, normalize_newlines, sha256_text

SOURCE_DIRS: dict[str, SourceType] = {
    "docs": "product_doc",
    "sop": "sop",
    "tickets": "ticket",
}
SOURCE_TYPE_TO_DIR: dict[SourceType, str] = {value: key for key, value in SOURCE_DIRS.items()}
VALID_EDITIONS = {"cloud", "self-host", "both"}

DEFAULT_DOCUMENT_ACL = ["customer", "agent", "admin"]
DEFAULT_TICKET_ACL = ["agent", "admin"]


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """拆分 YAML frontmatter 与正文。"""
    normalized = normalize_newlines(text)
    lines = normalized.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise DocumentLoadError("文件缺少起始 YAML frontmatter 分隔符 ---")

    end_index: int | None = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end_index = index
            break
    if end_index is None:
        raise DocumentLoadError("文件缺少结束 YAML frontmatter 分隔符 ---")

    try:
        raw_frontmatter = yaml.safe_load("".join(lines[1:end_index]))
    except yaml.YAMLError as exc:
        raise DocumentLoadError(f"YAML frontmatter 解析失败：{exc}") from exc

    if raw_frontmatter is None:
        frontmatter: dict[str, Any] = {}
    elif isinstance(raw_frontmatter, dict):
        frontmatter = raw_frontmatter
    else:
        raise DocumentLoadError("YAML frontmatter 顶层必须是对象")

    body = "".join(lines[end_index + 1 :]).lstrip("\n")
    return frontmatter, body


def _required_text(frontmatter: dict[str, Any], key: str, path: Path) -> str:
    value = frontmatter.get(key)
    if value is None or str(value).strip() == "":
        raise DocumentLoadError(f"{path.name}: frontmatter 缺少必填字段 {key}")
    return str(value).strip()


def _optional_text(frontmatter: dict[str, Any], key: str) -> str | None:
    value = frontmatter.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _normalize_acl(value: Any, default: list[str], path: Path, key: str) -> list[str]:
    """兼容缺省、单个字符串和数组写法，按出现顺序去重并禁止空 ACL。"""
    if value is None:
        result = list(default)
    elif isinstance(value, str):
        result = [value.strip()] if value.strip() else []
    elif isinstance(value, (list, tuple)):
        result = [str(item).strip() for item in value if str(item).strip()]
    else:
        raise DocumentLoadError(f"{path.name}: {key} 必须是字符串数组")
    if not result:
        raise DocumentLoadError(f"{path.name}: {key} 不能为空")
    return list(dict.fromkeys(result))


def _validate_edition(frontmatter: dict[str, Any], path: Path) -> str:
    edition = str(frontmatter.get("edition") or "both").strip()
    if edition not in VALID_EDITIONS:
        raise DocumentLoadError(f"{path.name}: 不支持的 edition={edition!r}")
    return edition


def _build_document(
    path: Path,
    source_type: SourceType,
    data_dir: Path,
    frontmatter: dict[str, Any],
    body: str,
    raw_text: str,
) -> LoadedDocument:
    """按来源类型把 frontmatter 映射为统一的文档记录。"""
    try:
        source_path = path.resolve().relative_to(data_dir.resolve()).as_posix()
    except ValueError as exc:
        raise DocumentLoadError(f"文件不在数据目录内：{path}") from exc
    content_hash = sha256_text(raw_text)

    if source_type == "product_doc":
        doc_id = _required_text(frontmatter, "doc_id", path)
        title = str(frontmatter.get("title") or doc_id).strip()
        edition = _validate_edition(frontmatter, path)
        topic = str(frontmatter.get("topic") or "").strip()
        tenant_scope = "*"
        acl_groups = _normalize_acl(
            frontmatter.get("acl_groups"), DEFAULT_DOCUMENT_ACL, path, "acl_groups"
        )
        source_url = _optional_text(frontmatter, "source_url")
        source_commit = _optional_text(frontmatter, "source_commit")
        consumed_fields = {
            "doc_id",
            "title",
            "edition",
            "topic",
            "source_url",
            "source_commit",
            "source_path",
        }
    elif source_type == "sop":
        doc_id = _required_text(frontmatter, "sop_id", path)
        title = str(frontmatter.get("title") or doc_id).strip()
        edition = _validate_edition(frontmatter, path)
        topic = str(frontmatter.get("topic") or "").strip()
        tenant_scope = _required_text(frontmatter, "tenant_id", path)
        acl_groups = _normalize_acl(frontmatter.get("acl_groups"), [], path, "acl_groups")
        source_url = None
        source_docs = frontmatter.get("source_docs")
        if isinstance(source_docs, list):
            for item in source_docs:
                if isinstance(item, dict) and item.get("source_url"):
                    candidate = str(item["source_url"]).strip()
                    if candidate:
                        source_url = candidate
                        break
        source_commit = None
        consumed_fields = {"sop_id", "title", "edition", "topic", "tenant_id", "acl_groups"}
    else:
        doc_id = _required_text(frontmatter, "ticket_id", path)
        title = str(frontmatter.get("title") or doc_id).strip()
        edition = "both"
        topic = str(frontmatter.get("topic") or "").strip()
        tenant_scope = "*"
        acl_groups = _normalize_acl(
            frontmatter.get("suggested_acl_groups"),
            DEFAULT_TICKET_ACL,
            path,
            "suggested_acl_groups",
        )
        source_url = _optional_text(frontmatter, "source_url")
        source_commit = None
        consumed_fields = {
            "ticket_id",
            "title",
            "topic",
            "suggested_acl_groups",
            "source_url",
        }

    metadata = json_safe(
        {key: value for key, value in frontmatter.items() if key not in consumed_fields}
    )
    if source_type == "product_doc" and frontmatter.get("source_path"):
        metadata["upstream_source_path"] = str(frontmatter["source_path"])

    return LoadedDocument(
        doc_id=doc_id,
        source_type=source_type,
        title=title,
        edition=edition,
        topic=topic,
        tenant_scope=tenant_scope,
        acl_groups=acl_groups,
        source_path=source_path,
        source_url=source_url,
        source_commit=source_commit,
        content_hash=content_hash,
        body=body,
        frontmatter=json_safe(frontmatter),
        metadata=metadata,
        file_path=path,
    )


def load_document(path: Path, source_type: SourceType, data_dir: Path) -> LoadedDocument:
    """读取单个 UTF-8 Markdown 文件并转换为 LoadedDocument。"""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DocumentLoadError(f"读取文件失败：{path}：{exc}") from exc
    except UnicodeDecodeError as exc:
        raise DocumentLoadError(f"文件不是有效 UTF-8：{path}：{exc}") from exc

    normalized = normalize_newlines(raw_text)
    frontmatter, body = split_frontmatter(normalized)
    return _build_document(path, source_type, data_dir, frontmatter, body, normalized)


def iter_source_files(
    data_dir: Path,
    sources: Iterable[str] | None = None,
) -> Iterator[tuple[Path, SourceType]]:
    """按 docs -> sop -> tickets 的顺序遍历各目录下的 Markdown 文件。"""
    if not sources:
        resolved_sources = list(SOURCE_DIRS.items())
    else:
        resolved_sources = []
        for source in sources:
            if source in SOURCE_DIRS:
                key, source_type = source, SOURCE_DIRS[source]
            elif source in SOURCE_TYPE_TO_DIR:
                source_type = source  # type: ignore[assignment]
                key = SOURCE_TYPE_TO_DIR[source_type]
            else:
                raise ValueError(f"未知数据源：{source}")
            if (key, source_type) not in resolved_sources:
                resolved_sources.append((key, source_type))

    for key, source_type in resolved_sources:
        directory = data_dir / key
        if not directory.exists():
            raise DocumentLoadError(f"数据目录不存在：{directory}")
        for path in sorted(directory.glob("*.md")):
            yield path, source_type


def load_documents(
    data_dir: Path,
    sources: Iterable[str] | None = None,
) -> list[LoadedDocument]:
    """加载指定来源的全部文档，并校验 doc_id 全局唯一。"""
    documents: list[LoadedDocument] = []
    seen_ids: dict[str, Path] = {}
    for path, source_type in iter_source_files(data_dir, sources):
        document = load_document(path, source_type, data_dir)
        previous = seen_ids.get(document.doc_id)
        if previous is not None:
            raise DocumentLoadError(f"doc_id 重复：{document.doc_id}（{previous} 与 {path}）")
        seen_ids[document.doc_id] = path
        documents.append(document)
    return documents
