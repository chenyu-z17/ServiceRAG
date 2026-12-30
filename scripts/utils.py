"""入库流水线通用的小工具。"""

from __future__ import annotations

import hashlib
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any


def normalize_newlines(text: str) -> str:
    """统一文本换行符，并去掉 UTF-8 BOM。

    参数:
        text: 待处理的 Markdown 文本。

    返回值:
        统一换行符后的文本。
    """
    # 1. 去掉 BOM，并统一为 LF 换行。
    return text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def sha256_text(text: str) -> str:
    """计算文本规范化后的 SHA-256。

    参数:
        text: 待处理的 Markdown 文本。

    返回值:
        文本的 SHA-256 十六进制摘要。
    """
    # 1. 先统一换行符，避免不同平台的同一内容得到不同哈希。
    normalized = normalize_newlines(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def json_safe(value: Any) -> Any:
    """把 PyYAML 解析出的值转换为可写入 JSONB 的结构。

    参数:
        value: 待处理的值。

    返回值:
        可 JSON 序列化后的值。
    """
    # 1. 递归转换容器类型。
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    # 2. 转换 YAML 常见标量类型为 JSON 兼容值。
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value
