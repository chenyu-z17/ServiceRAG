"""图片文件魔数识别，供头像与知识库图片上传复用。"""

from __future__ import annotations


def detect_image_type(content: bytes) -> tuple[str, str] | None:
    """按文件魔数识别受支持的图片格式。

    参数:
        content: 上传文件的字节内容。

    返回值:
        (MIME 类型, 扩展名) 元组；不支持或内容为空时返回 None。
    """
    # 1. 依次检查 PNG、JPEG 和 WebP 的固定魔数，不依赖扩展名或客户端 Content-Type。
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None
