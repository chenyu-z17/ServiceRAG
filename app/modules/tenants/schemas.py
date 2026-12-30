"""平台租户管理请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.auth.schemas import ActivationInfo, UserProfileInput

TenantStatus = Literal["active", "disabled"]
TenantEdition = Literal["cloud", "self-host"]
TenantAdminActivationStatus = Literal["active", "pending_activation", "disabled", "none"]


class TenantInfo(BaseModel):
    """租户基础信息。"""

    model_config = ConfigDict(from_attributes=True)

    tenant_id: str = Field(description="租户唯一标识")
    display_name: str = Field(description="租户展示名称")
    editions: list[TenantEdition] = Field(description="租户可用产品版本")
    status: TenantStatus = Field(description="租户状态")


class TenantSummary(TenantInfo):
    """租户列表项，包含成员数量、管理员激活状态与时间信息。"""

    member_count: int = Field(description="租户内成员总数，包含待激活与已停用成员")
    admin_activation_status: TenantAdminActivationStatus = Field(
        description=(
            "租户管理员激活状态：active 已激活 / pending_activation 待激活 / "
            "disabled 已停用 / none 无管理员"
        )
    )
    created_at: datetime = Field(description="创建时间（UTC）")
    updated_at: datetime = Field(description="最近更新时间（UTC）")


class CreateTenantAdminInput(UserProfileInput):
    """开通租户时创建的首个租户管理员资料。"""


class CreateTenantRequest(BaseModel):
    """平台管理员开通租户并创建首个管理员的请求。"""

    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[a-z0-9-]{3,64}$",
        description="租户唯一标识，3~64 位小写字母、数字或连字符",
    )
    display_name: str = Field(min_length=1, max_length=100, description="租户展示名称")
    editions: list[TenantEdition] = Field(min_length=1, description="可用产品版本，非空")
    admin: CreateTenantAdminInput = Field(description="首个租户管理员资料")
    activation_ttl_minutes: int = Field(
        default=1440,
        ge=15,
        le=1440,
        strict=True,
        description="一次性激活令牌有效期（分钟）",
    )

    @field_validator("tenant_id", mode="before")
    @classmethod
    def normalize_tenant_id(cls, value: object) -> object:
        """去除租户 ID 首尾空白并转为小写。

        参数:
            value: 请求中提交的原始租户 ID。

        返回值:
            规范化后的租户 ID；非字符串原样交给 Pydantic 报错。
        """
        # 1. 与前端和 Mock 一致，允许输入大写后统一转为小写校验。
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_display_name(cls, value: object) -> object:
        """去除租户展示名称首尾空白。

        参数:
            value: 请求中提交的原始展示名称。

        返回值:
            去除首尾空白后的展示名称；非字符串原样交给 Pydantic 报错。
        """
        # 1. 空白名称在后续 min_length 校验中返回 422。
        return value.strip() if isinstance(value, str) else value

    @field_validator("editions", mode="after")
    @classmethod
    def deduplicate_editions(cls, value: list[TenantEdition]) -> list[TenantEdition]:
        """去除重复的产品版本并保持首次出现顺序。

        参数:
            value: 已校验的产品版本列表。

        返回值:
            去重后的产品版本列表。
        """
        # 1. 使用 dict.fromkeys 保序去重，与 Mock 行为一致。
        return list(dict.fromkeys(value))


class UpdateTenantRequest(BaseModel):
    """启用或停用租户请求；禁止提交额外字段。"""

    model_config = ConfigDict(extra="forbid")

    status: TenantStatus = Field(description="目标状态：active / disabled")


class CreatedTenantAdmin(BaseModel):
    """开通租户后返回的首个管理员摘要。"""

    id: int = Field(description="管理员用户主键")
    username: str = Field(description="登录用户名")
    email: str = Field(description="登录邮箱")
    role: Literal["admin"] = Field(default="admin", description="角色固定为 admin")
    status: Literal["pending_activation"] = Field(
        default="pending_activation",
        description="新建管理员默认待激活",
    )


class CreateTenantResponse(BaseModel):
    """开通租户响应，包含租户、首个管理员和一次性激活信息。"""

    tenant: TenantInfo = Field(description="已创建的租户")
    admin: CreatedTenantAdmin = Field(description="已创建的首个管理员")
    activation: ActivationInfo = Field(description="一次性激活令牌信息")
