"""租户、角色和版本的检索 ACL 过滤规则，platform_admin 可访问全部文档。"""

from __future__ import annotations

import json

from sqlalchemy import any_
from sqlalchemy.sql.elements import ColumnElement

from app.core.access import AccessScope
from app.rag.models import Document

PLATFORM_ADMIN_ROLE = "platform_admin"


def build_acl_expression(scope: AccessScope) -> str:
    """构造 Milvus 检索使用的 ACL 过滤表达式。

    参数:
        scope: 服务端构造的当前请求访问范围。

    返回值:
        Milvus expr 字符串；platform_admin 返回匹配全部有效文档的表达式。
    """
    # 1. 平台管理员不受租户、角色和版本限制，使用非空表达式匹配全部子块。
    if scope.role == PLATFORM_ADMIN_ROLE:
        return 'tenant_scope != ""'

    # 2. 租户范围允许公开文档和当前租户自己的内部文档。
    tenant_values = ", ".join(
        json.dumps(value, ensure_ascii=False) for value in ("*", scope.tenant_id)
    )

    # 3. 版本允许当前租户配置的版本以及通用版本 both。
    edition_values = ", ".join(
        json.dumps(value, ensure_ascii=False) for value in dict.fromkeys((*scope.editions, "both"))
    )

    # 4. 组合租户、角色和版本三个过滤条件。
    return (
        f"tenant_scope in [{tenant_values}] "
        f"and ARRAY_CONTAINS(acl_groups, {json.dumps(scope.role, ensure_ascii=False)}) "
        f"and edition in [{edition_values}]"
    )


def build_document_acl_conditions(scope: AccessScope) -> list[ColumnElement[bool]]:
    """构造 PostgreSQL 文档查询使用的 ACL 过滤条件。

    参数:
        scope: 服务端构造的当前请求访问范围。

    返回值:
        可直接传给 SQLAlchemy where 的过滤条件列表。
    """
    # 1. 平台管理员不附加租户、角色和版本 ACL 条件，可查询全部文档。
    if scope.role == PLATFORM_ADMIN_ROLE:
        return []

    # 2. 租户允许公开和当前租户，角色命中 ACL 列表，版本允许当前版本和 both。
    return [
        Document.tenant_scope.in_(("*", scope.tenant_id)),
        scope.role == any_(Document.acl_groups),
        Document.edition.in_((*scope.editions, "both")),
    ]


def is_accessible(
    *,
    tenant_scope: str,
    acl_groups: list[str],
    edition: str,
    scope: AccessScope,
) -> bool:
    """在 PostgreSQL 父块回查后再次校验 ACL。

    参数:
        tenant_scope: 父块租户范围。
        acl_groups: 父块可见角色列表。
        edition: 父块适用版本。
        scope: 服务端构造的当前请求访问范围。

    返回值:
        当前请求是否有权访问该父块。
    """
    # 1. 平台管理员通过 ACL 二次校验，归档和文档状态过滤仍由上层业务单独处理。
    if scope.role == PLATFORM_ADMIN_ROLE:
        return True

    # 2. 同时校验租户范围、角色和版本。
    return (
        tenant_scope in ("*", scope.tenant_id)
        and scope.role in acl_groups
        and edition in (*scope.editions, "both")
    )
