"""在线 Markdown 上传的内容解析、frontmatter 校验和图片引用解析。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.access import AccessScope
from app.core.markdown import replace_images_with_placeholders
from app.modules.documents.exceptions import (
    DocumentManageForbiddenError,
    IngestionDataInvalidError,
)
from scripts.exceptions import DocumentLoadError, ImageValidationError
from scripts.image_registry import normalize_image_reference
from scripts.loader import split_frontmatter
from scripts.schemas import ImageAsset, LoadedDocument, SourceType
from scripts.utils import json_safe, normalize_newlines, sha256_text

# 上传文档允许的版本和 ACL 角色，与产品文档契约保持一致。
VALID_EDITIONS = ("cloud", "self-host", "both")
TENANT_ACL_ROLES = ("customer", "agent", "admin")
TICKET_ACL_ROLES = ("agent", "admin")
DEFAULT_PRODUCT_ACL = list(TENANT_ACL_ROLES)


def _required_text(frontmatter: dict[str, Any], key: str) -> str:
    """读取必填非空字符串字段。"""
    value = frontmatter.get(key)
    if value is None or not str(value).strip():
        raise IngestionDataInvalidError(f"frontmatter 缺少必填字段 {key}")
    return str(value).strip()


def _optional_text(frontmatter: dict[str, Any], key: str) -> str | None:
    """读取可选字符串字段，空值归一化为 None。"""
    value = frontmatter.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_acl(value: Any, allowed_roles: tuple[str, ...], key: str) -> list[str]:
    """校验 ACL 只能是允许角色的非空子集并保持顺序去重。"""
    # 1. 兼容单个字符串和数组写法，拒绝空值及不允许的角色。
    if isinstance(value, str):
        raw_items = [value]
    elif isinstance(value, (list, tuple)):
        raw_items = list(value)
    else:
        raise IngestionDataInvalidError(f"{key} 必须是字符串数组")
    items = [str(item).strip() for item in raw_items if str(item).strip()]
    if not items or any(item not in allowed_roles for item in items):
        allowed_text = " / ".join(allowed_roles)
        raise IngestionDataInvalidError(f"{key} 只能是 {allowed_text} 的非空子集")
    return list(dict.fromkeys(items))


def _parse_edition(
    frontmatter: dict[str, Any],
    *,
    required: bool,
    default: str | None = None,
) -> str:
    """校验 edition 合法且命中当前租户可用版本（非 product_doc）。"""
    # 1. 读取版本并校验允许值。
    raw_value = frontmatter.get("edition")
    if raw_value is None or not str(raw_value).strip():
        if required:
            raise IngestionDataInvalidError("frontmatter 缺少必填字段 edition")
        edition = default or "both"
    else:
        edition = str(raw_value).strip()
    if edition not in VALID_EDITIONS:
        raise IngestionDataInvalidError("edition 只能是 cloud / self-host / both")
    return edition


def parse_uploaded_document(
    text: str,
    source_type: SourceType,
    scope: AccessScope,
    *,
    source_path: str,
    original_file_name: str,
) -> LoadedDocument:
    """解析在线上传的 Markdown 并按 source_type 强制归属与 ACL 规则。

    参数:
        text: UTF-8 Markdown 原文。
        source_type: 产品文档、SOP 或工单。
        scope: 服务端构造的当前请求访问范围。
        source_path: 服务端生成的原文存储 key。
        original_file_name: 客户端上传文件的 basename，仅作元数据保存。

    返回值:
        规范化后的 LoadedDocument。

    异常:
        IngestionDataInvalidError: frontmatter、ACL、版本或正文不合法。
        DocumentManageForbiddenError: SOP frontmatter.tenant_id 与当前租户不一致。
    """
    # 1. 统一换行并拆分 frontmatter 与正文。
    normalized = normalize_newlines(text)
    if not normalized.strip():
        raise IngestionDataInvalidError("Markdown 内容不能为空")
    try:
        frontmatter, body = split_frontmatter(normalized)
    except DocumentLoadError as exc:
        raise IngestionDataInvalidError("Markdown 缺少或包含非法 YAML frontmatter") from exc
    if not body.strip():
        raise IngestionDataInvalidError("Markdown 正文不能为空")

    # 2. 按来源类型校验必填字段、版本和 ACL，并强制服务端租户归属。
    title = _required_text(frontmatter, "title")
    topic = _required_text(frontmatter, "topic")
    source_url: str | None = None
    source_commit: str | None = None

    if source_type == "product_doc":
        doc_id = _required_text(frontmatter, "doc_id")
        edition = _parse_edition(frontmatter, required=True)
        tenant_scope = "*"
        raw_acl = frontmatter.get("acl_groups", DEFAULT_PRODUCT_ACL)
        acl_groups = _parse_acl(raw_acl, TENANT_ACL_ROLES, "acl_groups")
        source_url = _optional_text(frontmatter, "source_url")
        source_commit = _optional_text(frontmatter, "source_commit")
        consumed_fields = {
            "doc_id",
            "title",
            "edition",
            "topic",
            "acl_groups",
            "source_url",
            "source_commit",
        }
    elif source_type == "sop":
        doc_id = _required_text(frontmatter, "sop_id")
        frontmatter_tenant = _required_text(frontmatter, "tenant_id")
        if frontmatter_tenant != scope.tenant_id:
            raise DocumentManageForbiddenError("frontmatter.tenant_id 与当前账号租户不一致")
        edition = _parse_edition(frontmatter, required=True)
        if edition != "both" and edition not in scope.editions:
            raise IngestionDataInvalidError("SOP 的 edition 必须在当前租户可用版本范围内或为 both")
        tenant_scope = scope.tenant_id
        acl_groups = _parse_acl(frontmatter.get("acl_groups"), TENANT_ACL_ROLES, "acl_groups")
        consumed_fields = {
            "sop_id",
            "title",
            "edition",
            "topic",
            "tenant_id",
            "acl_groups",
        }
    else:
        doc_id = _required_text(frontmatter, "ticket_id")
        default_edition = scope.editions[0] if scope.editions else "both"
        edition = _parse_edition(
            frontmatter,
            required=False,
            default=default_edition,
        )
        if edition != "both" and edition not in scope.editions:
            raise IngestionDataInvalidError("edition 必须在当前租户可用版本范围内或为 both")
        tenant_scope = scope.tenant_id
        acl_groups = _parse_acl(
            frontmatter.get("suggested_acl_groups"),
            TICKET_ACL_ROLES,
            "suggested_acl_groups",
        )
        source_url = _optional_text(frontmatter, "source_url")
        consumed_fields = {
            "ticket_id",
            "title",
            "topic",
            "edition",
            "suggested_acl_groups",
            "source_url",
        }

    # 3. 保留未映射的 frontmatter 扩展字段，并标记为在线接口上传。
    metadata = json_safe(
        {key: value for key, value in frontmatter.items() if key not in consumed_fields}
    )
    metadata["uploaded_via_api"] = True
    metadata["original_file_name"] = original_file_name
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
        content_hash=sha256_text(normalized),
        body=body,
        frontmatter=json_safe(frontmatter),
        metadata=metadata,
        file_path=Path(source_path or doc_id),
    )


def extract_image_keys(body: str) -> list[str]:
    """从 Markdown 正文提取规范化后的图片引用 key，按首次出现去重。"""
    # 1. 复用 Markdown 解析跳过代码块和行内代码，逐条规范化图片相对路径。
    _processed, references = replace_images_with_placeholders(body)
    keys: list[str] = []
    try:
        for reference in references:
            key = normalize_image_reference(reference.raw_path)
            if key not in keys:
                keys.append(key)
    except ImageValidationError as exc:
        raise IngestionDataInvalidError(str(exc)) from exc
    return keys


class UploadedImageRegistry:
    """把 Markdown 图片引用解析为数据库中已上传的图片资产。"""

    def __init__(self, assets: dict[str, ImageAsset]) -> None:
        self._assets = assets

    def resolve(self, raw_path: str) -> ImageAsset:
        """按规范化 key 查找已上传图片，缺失时抛出图片校验异常。"""
        # 1. 校验路径格式并在本次文档引用的图片集合中查找。
        key = normalize_image_reference(raw_path)
        asset = self._assets.get(key)
        if asset is None:
            raise ImageValidationError(f"图片文件不存在：{key}")
        return asset
