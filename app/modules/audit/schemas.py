"""审计日志请求与响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AuditAction = Literal[
    "tenant.created",
    "tenant.status_updated",
    "member.created",
    "member.updated",
    "member.activation_resent",
    "member.activated",
]


class AuditLogItem(BaseModel):
    """审计日志列表项，只包含公开的非敏感字段。"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="审计日志主键")
    tenant_id: str = Field(description="被操作的目标租户 ID")
    actor_user_id: int | None = Field(description="操作人用户主键")
    actor_username: str = Field(description="操作人用户名快照")
    actor_role: str = Field(description="操作人角色快照")
    action: AuditAction = Field(description="审计事件名")
    target_type: Literal["tenant", "member"] = Field(description="操作对象类型")
    target_id: str = Field(description="操作对象 ID")
    details: dict[str, Any] = Field(description="变更明细，不包含密码、令牌等敏感信息")
    created_at: datetime = Field(description="事件时间（UTC）")
