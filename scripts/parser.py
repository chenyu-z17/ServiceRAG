"""Markdown 解析：H2 章节和递归字符切分。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.markdown import is_fence_close, match_fence_open

# ATX 标题：1~6 个 # 后跟标题文本。
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
# Mintlify 标题末尾锚点，如 {#choose}。
_ANCHOR_RE = re.compile(r"[ \t]*\{#[^}]*\}[ \t]*$")
# Markdown 普通链接，只保留链接文字。
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
# 优先按段落、换行和中文标点切分，尽量保持语义完整。
_MARKDOWN_SEPARATORS = ["\n\n", "\n", "。", "；", "！", "？", "，", ". ", " ", ""]


@dataclass(frozen=True, slots=True)
class MarkdownSection:
    """一个 H2 章节。"""

    title: str  # 清理后的标题文本
    raw: str  # 包含 H2 标题行的完整章节 Markdown


def _parse_heading(line: str) -> tuple[int, str] | None:
    """解析单行 ATX 标题，返回 (层级, 清理后的标题)。"""
    match = _HEADING_RE.match(line)
    if match is None:
        return None
    raw_text = match.group(2).strip()
    if not raw_text:
        return None
    text = _ANCHOR_RE.sub("", raw_text).strip()
    text = _MD_LINK_RE.sub(r"\1", text).replace("`", "").strip()
    return len(match.group(1)), text or raw_text


def split_h2_sections(text: str) -> tuple[str, list[MarkdownSection]]:
    """按 H2 切分章节；标题前的导语作为 preamble 返回，代码围栏内的 ## 不算章节。"""
    preamble_lines: list[str] = []
    sections: list[MarkdownSection] = []
    current_title: str | None = None
    current_lines: list[str] = []
    fence_char: str | None = None
    fence_len = 0

    def flush() -> None:
        nonlocal current_title, current_lines
        if current_title is not None:
            sections.append(
                MarkdownSection(title=current_title, raw="\n".join(current_lines).strip())
            )
        current_title = None
        current_lines = []

    for line in text.splitlines():
        if fence_char is not None:
            current_lines.append(line)
            if is_fence_close(line, fence_char, fence_len):
                fence_char = None
                fence_len = 0
            continue

        opened = match_fence_open(line)
        if opened is not None:
            fence_char, fence_len = opened
            current_lines.append(line)
            continue

        heading = _parse_heading(line)
        if heading is not None and heading[0] == 2:
            flush()
            current_title = heading[1]
            current_lines = [line]
        elif current_title is None:
            preamble_lines.append(line)
        else:
            current_lines.append(line)

    flush()
    return "\n".join(preamble_lines).strip(), sections


def split_markdown_text(
    text: str,
    max_chars: int,
    overlap_chars: int = 0,
    min_chars: int = 0,
) -> list[str]:
    """按中文标点和换行递归切分文本，并按需合并相邻短片段。"""
    if max_chars <= 0:
        raise ValueError("max_chars 必须大于 0")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars 必须满足 0 <= overlap < max_chars")
    if not text.strip():
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=overlap_chars,
        separators=_MARKDOWN_SEPARATORS,
        keep_separator=True,
    )
    pieces = [piece.strip() for piece in splitter.split_text(text) if piece.strip()]
    if min_chars <= 0 or len(pieces) <= 1:
        return pieces

    merged: list[str] = []
    for piece in pieces:
        if (
            merged
            and (len(merged[-1]) < min_chars or len(piece) < min_chars)
            and len(merged[-1]) + 2 + len(piece) <= max_chars
        ):
            merged[-1] = f"{merged[-1]}\n\n{piece}"
        else:
            merged.append(piece)
    return merged
