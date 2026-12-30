from __future__ import annotations

from app.core.access import AccessScope
from app.rag.acl import (
    build_acl_expression,
    build_document_acl_conditions,
    is_accessible,
)


def test_build_acl_expression_for_customer_cloud_scope() -> None:
    """验证 customer 的 Cloud 租户 ACL 表达式。

    参数:
        无。

    返回值:
        无返回值。
    """
    scope = AccessScope(tenant_id="tenant-a", role="customer", editions=("cloud",))
    expression = build_acl_expression(scope)
    assert 'tenant_scope in ["*", "tenant-a"]' in expression
    assert 'ARRAY_CONTAINS(acl_groups, "customer")' in expression
    assert 'edition in ["cloud", "both"]' in expression


def test_build_acl_expression_reflects_tenant_role_and_editions() -> None:
    """验证租户、角色和版本变化都会进入 Milvus 过滤表达式。

    参数:
        无。

    返回值:
        无返回值。
    """
    agent_scope = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))
    other_tenant_scope = AccessScope(tenant_id="tenant-b", role="admin", editions=("self-host",))
    dual_edition_scope = AccessScope(
        tenant_id="tenant-c",
        role="customer",
        editions=("cloud", "self-host"),
    )

    agent_expression = build_acl_expression(agent_scope)
    other_expression = build_acl_expression(other_tenant_scope)
    dual_expression = build_acl_expression(dual_edition_scope)

    assert 'ARRAY_CONTAINS(acl_groups, "agent")' in agent_expression
    assert 'tenant_scope in ["*", "tenant-b"]' in other_expression
    assert 'ARRAY_CONTAINS(acl_groups, "admin")' in other_expression
    assert 'edition in ["self-host", "both"]' in other_expression
    assert 'edition in ["cloud", "self-host", "both"]' in dual_expression


def test_is_accessible_blocks_customer_sop_and_ticket() -> None:
    """验证 customer 不能访问 SOP 和内部工单。

    参数:
        无。

    返回值:
        无返回值。
    """
    scope = AccessScope(tenant_id="tenant-a", role="customer", editions=("cloud",))
    assert is_accessible(
        tenant_scope="tenant-a",
        acl_groups=["customer", "agent", "admin"],
        edition="cloud",
        scope=scope,
    )
    assert not is_accessible(
        tenant_scope="tenant-a",
        acl_groups=["agent", "admin"],
        edition="cloud",
        scope=scope,
    )
    assert not is_accessible(
        tenant_scope="*",
        acl_groups=["agent", "admin"],
        edition="cloud",
        scope=scope,
    )


def test_is_accessible_checks_tenant_role_and_edition() -> None:
    """验证 PostgreSQL 父块回查阶段的二次 ACL 校验。

    参数:
        无。

    返回值:
        无返回值。
    """
    scope = AccessScope(tenant_id="tenant-a", role="agent", editions=("cloud",))
    assert is_accessible(
        tenant_scope="tenant-a",
        acl_groups=["agent", "admin"],
        edition="cloud",
        scope=scope,
    )
    assert is_accessible(
        tenant_scope="*",
        acl_groups=["agent"],
        edition="both",
        scope=scope,
    )
    assert not is_accessible(
        tenant_scope="tenant-b",
        acl_groups=["agent"],
        edition="cloud",
        scope=scope,
    )
    assert not is_accessible(
        tenant_scope="*",
        acl_groups=["admin"],
        edition="cloud",
        scope=scope,
    )
    assert not is_accessible(
        tenant_scope="*",
        acl_groups=["agent"],
        edition="self-host",
        scope=scope,
    )

    admin_scope = AccessScope(tenant_id="tenant-b", role="admin", editions=("self-host",))
    assert not is_accessible(
        tenant_scope="tenant-a",
        acl_groups=["admin"],
        edition="self-host",
        scope=admin_scope,
    )


def test_platform_admin_bypasses_tenant_role_and_edition_acl() -> None:
    """验证 platform_admin 可检索和访问全部租户、角色和版本的文档。"""
    scope = AccessScope(
        tenant_id="platform",
        role="platform_admin",
        editions=("cloud",),
    )

    assert build_acl_expression(scope) == 'tenant_scope != ""'
    assert build_document_acl_conditions(scope) == []
    assert is_accessible(
        tenant_scope="tenant-b",
        acl_groups=["admin"],
        edition="self-host",
        scope=scope,
    )
    assert is_accessible(
        tenant_scope="tenant-a",
        acl_groups=["agent", "admin"],
        edition="cloud",
        scope=scope,
    )
