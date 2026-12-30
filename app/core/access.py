"""服务端权限范围数据模型。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AccessScope:
    """服务端根据登录用户和租户构造的检索访问范围。"""

    tenant_id: str  # 当前租户 ID
    role: str  # 当前用户角色
    editions: tuple[str, ...]  # 当前租户允许访问的产品形态
