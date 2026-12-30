"""Markdown 公共处理：代码围栏识别与图片占位替换。"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 代码围栏起始行：最多 3 个前导空白，后跟至少 3 个反引号或波浪号。
_FENCE_OPEN_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
# 行内代码片段，用于避免替换代码示例中的图片语法。
_INLINE_CODE_RE = re.compile(r"(`+[^`]*`+)")
# Markdown 图片语法，兼容尖括号路径和可选 title。
_MD_IMAGE_RE = re.compile(
    r"!\[(?P<alt>[^\]]*)\]\((?P<dest><[^>]+>|[^)\s]+)(?:\s+(?P<title>\"[^\"]*\"|'[^']*'))?\)"
)


@dataclass(frozen=True, slots=True)
class ImageReference:
    """Markdown 正文中的一个本地图片引用。"""

    raw_path: str  # 正文原始相对路径，如 ../images/xxx.png
    alt_text: str | None  # 图片 alt 文本
    caption: str | None  # Markdown 图片 title
    placeholder: str  # 子块检索文本中的 [图片：...] 占位文本


def match_fence_open(line: str) -> tuple[str, int] | None:
    """识别代码围栏起始行，返回 (围栏字符, 长度)。"""
    match = _FENCE_OPEN_RE.match(line)
    if match is None:
        return None
    marker = match.group(1)
    if marker[0] == "`" and "`" in match.group(2):
        return None
    return marker[0], len(marker)


def is_fence_close(line: str, char: str, length: int) -> bool:
    """判断一行是否关闭当前代码围栏。"""
    stripped = line.strip()
    return bool(stripped) and len(stripped) >= length and set(stripped) == {char}


def _replace_images_in_prose(line: str, references: list[ImageReference]) -> str:
    """替换一行正文中的 Markdown 图片，跳过行内代码。"""
    parts = _INLINE_CODE_RE.split(line)
    output_parts: list[str] = []

    def replace_match(match: re.Match[str]) -> str:
        raw_path = match.group("dest").strip().strip("<>")
        alt = match.group("alt") or ""
        title = match.group("title")
        if title:
            title = title[1:-1]

        alt_text = alt.strip() or None
        caption = title.strip() if title else None
        label = alt_text or caption
        placeholder = f"[图片：{label}]" if label else "[图片]"
        references.append(
            ImageReference(
                raw_path=raw_path,
                alt_text=alt_text,
                caption=caption,
                placeholder=placeholder,
            )
        )
        return placeholder

    for index, part in enumerate(parts):
        if index % 2 == 1:
            output_parts.append(part)
        else:
            output_parts.append(_MD_IMAGE_RE.sub(replace_match, part))
    return "".join(output_parts)


def replace_images_with_placeholders(text: str) -> tuple[str, list[ImageReference]]:
    """把正文图片替换为占位文本，忽略代码围栏和行内代码中的图片语法。"""
    output_lines: list[str] = []
    references: list[ImageReference] = []
    fence_char: str | None = None
    fence_len = 0

    for line in text.splitlines():
        if fence_char is not None:
            output_lines.append(line)
            if is_fence_close(line, fence_char, fence_len):
                fence_char = None
                fence_len = 0
            continue

        opened = match_fence_open(line)
        if opened is not None:
            fence_char, fence_len = opened
            output_lines.append(line)
            continue

        output_lines.append(_replace_images_in_prose(line, references))

    trailing_newline = "\n" if text.endswith("\n") else ""
    return "\n".join(output_lines) + trailing_newline, references
