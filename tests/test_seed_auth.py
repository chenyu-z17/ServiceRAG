from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.seed_auth import build_seed_username, load_tenant_seeds

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _write_tenants(tmp_path: Path, tenants: dict[str, Any]) -> Path:
    """写入临时租户配置文件并返回路径。"""
    path = tmp_path / "tenants.json"
    path.write_text(json.dumps({"tenants": tenants}, ensure_ascii=False), encoding="utf-8")
    return path


def test_build_seed_username_uses_admin_platform_for_platform_admin() -> None:
    """验证平台管理员用户名为 admin-platform，普通角色保持 {role}-{tenant_id}。"""
    assert build_seed_username("platform_admin", "platform") == "admin-platform"
    assert build_seed_username("agent", "tenant-a") == "agent-tenant-a"
    assert build_seed_username("admin", "tenant-b") == "admin-tenant-b"


def test_load_tenant_seeds_includes_platform_admin_tenant() -> None:
    """验证项目租户配置包含 platform 运营租户和 platform_admin 角色。"""
    seeds = load_tenant_seeds(PROJECT_ROOT / "data" / "tenants.json")
    by_id = {seed["tenant_id"]: seed for seed in seeds}

    assert by_id["platform"]["roles"] == ["platform_admin"]
    for tenant_id in ("tenant-a", "tenant-b", "tenant-c"):
        assert by_id[tenant_id]["roles"] == ["customer", "agent", "admin"]


def test_load_tenant_seeds_rejects_platform_admin_in_business_tenant(
    tmp_path: Path,
) -> None:
    """验证普通租户不能配置 platform_admin。"""
    path = _write_tenants(
        tmp_path,
        {"tenant-a": {"editions": ["cloud"], "roles": ["platform_admin"]}},
    )

    with pytest.raises(ValueError, match="roles 配置不合法"):
        load_tenant_seeds(path)


def test_load_tenant_seeds_rejects_tenant_roles_in_platform_tenant(
    tmp_path: Path,
) -> None:
    """验证 platform 运营租户不能配置普通租户角色。"""
    path = _write_tenants(
        tmp_path,
        {"platform": {"editions": ["cloud"], "roles": ["admin"]}},
    )

    with pytest.raises(ValueError, match="roles 配置不合法"):
        load_tenant_seeds(path)
