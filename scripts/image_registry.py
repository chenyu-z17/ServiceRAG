"""本地图片校验：路径检查、存在性检查和稳定图片 ID。"""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path, PurePosixPath
from typing import Protocol

from scripts.exceptions import ImageValidationError
from scripts.schemas import ImageAsset

IMAGE_ID_PREFIX = "img_"


def normalize_image_reference(raw_path: str) -> str:
    """把 Markdown 图片相对路径规范化为 images 根目录下的相对 key。

    参数:
        raw_path: Markdown 图片引用中的原始路径。

    返回值:
        去掉 ../images/、./images/ 或 images/ 前缀后的 POSIX 相对路径。
    """
    # 1. 清理空白、尖括号和反斜杠，并拒绝远程图片。
    path_text = raw_path.strip().strip("<>").replace("\\", "/")
    if not path_text:
        raise ImageValidationError("图片路径为空")
    if "://" in path_text:
        raise ImageValidationError(f"不支持远程图片引用：{raw_path}")

    # 2. 只接受 images 目录下的相对引用，并去掉固定前缀。
    for prefix in ("../images/", "./images/", "images/"):
        if path_text.startswith(prefix):
            path_text = path_text[len(prefix) :]
            break
    else:
        raise ImageValidationError(f"不支持的图片相对路径：{raw_path}")

    # 3. 拒绝绝对路径、向上越界和空路径。
    posix_path = PurePosixPath(path_text)
    if posix_path.is_absolute() or ".." in posix_path.parts or not posix_path.parts:
        raise ImageValidationError(f"非法图片路径：{raw_path}")
    return posix_path.as_posix()


class ImageResolver(Protocol):
    """图片引用解析接口，离线本地目录和在线已上传图片均可实现。"""

    def resolve(self, raw_path: str) -> ImageAsset:
        """把 Markdown 中的图片相对路径解析为 ImageAsset。"""
        ...


class ImageRegistry:
    """校验 data/images 下的本地图片，并按内容哈希生成稳定图片资产。"""

    def __init__(self, images_dir: Path) -> None:
        self.images_dir = images_dir
        self._cache: dict[str, ImageAsset] = {}

    def resolve(self, raw_path: str) -> ImageAsset:
        """把 Markdown 中的图片相对路径解析为 ImageAsset。"""
        # 1. 规范化路径并解析 images 根目录下的本地文件。
        return self._resolve_key(normalize_image_reference(raw_path))

    def _resolve_key(self, storage_key: str) -> ImageAsset:
        cached = self._cache.get(storage_key)
        if cached is not None:
            return cached

        file_path = self.images_dir / storage_key
        try:
            resolved_file = file_path.resolve()
            resolved_file.relative_to(self.images_dir.resolve())
        except (OSError, ValueError) as exc:
            raise ImageValidationError(f"图片路径越界：{storage_key}") from exc
        if not resolved_file.is_file():
            raise ImageValidationError(f"图片文件不存在：{storage_key}")

        try:
            content = resolved_file.read_bytes()
        except OSError as exc:
            raise ImageValidationError(f"读取图片失败：{storage_key}：{exc}") from exc

        sha256 = hashlib.sha256(content).hexdigest()
        asset = ImageAsset(
            image_id=f"{IMAGE_ID_PREFIX}{sha256[:16]}",
            storage_key=storage_key,
            source_url=None,
            mime_type=mimetypes.guess_type(storage_key)[0] or "application/octet-stream",
            file_size=len(content),
            sha256=sha256,
            status="active",
        )
        self._cache[storage_key] = asset
        return asset
