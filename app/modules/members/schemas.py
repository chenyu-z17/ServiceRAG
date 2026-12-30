"""租户成员管理请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError

from app.modules.auth.schemas import ActivationInfo, UserProfileInput

MemberRole = Literal["customer", "agent", "admin"]
MemberStatus = Literal["active", "disabled", "pending_activation"]
MemberStatusFilter = Literal["active", "disabled"]


class MemberInfo(BaseModel):
    """租户成员公开信息，不包含密码哈希和激活令牌。"""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="成员用户主键")
    username: str = Field(description="登录用户名")
    email: str = Field(description="登录邮箱")
    display_name: str | None = Field(default=None, description="展示名称")
    role: MemberRole = Field(description="租户内角色")
    status: MemberStatus = Field(description="成员状态")
    created_at: datetime = Field(description="创建时间（UTC）")


class CreateMemberRequest(UserProfileInput):
    """租户管理员创建或邀请成员的请求，复用账号资料字段校验。"""

    role: MemberRole = Field(description="成员角色：customer / agent / admin")


class CreateMemberResponse(BaseModel):
    """创建成员响应，包含成员信息和一次性激活令牌。"""

    member: MemberInfo = Field(description="已创建的待激活成员")
    activation: ActivationInfo = Field(description="一次性激活令牌信息")


class UpdateMemberRequest(BaseModel):
    """调整成员角色或状态请求；至少提供一项且禁止额外字段。"""

    model_config = ConfigDict(extra="forbid")

    role: MemberRole | None = Field(default=None, description="目标角色")
    status: MemberStatusFilter | None = Field(default=None, description="目标状态")

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        """校验至少提交 role 或 status 中的一项。

        参数:
            无。

        返回值:
            校验通过的当前请求对象。
        """
        # 1. 显式提交 null 按非法值处理，避免被当成未提供字段。
        for field in ("role", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise PydanticCustomError("member_update_null", f"{field} 不能为空")
        # 2. 通过已提交字段集合区分未提交与显式提交空值。
        if self.model_fields_set.isdisjoint({"role", "status"}):
            raise PydanticCustomError(
                "member_update_required",
                "至少提供 role 或 status 一项",
            )
        return self
