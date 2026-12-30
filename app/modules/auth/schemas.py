"""认证接口的请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError


class UserProfileInput(BaseModel):
    """创建租户管理员或成员时共用的账号资料字段。"""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9_.-]*$",
        description="用户名，仅允许小写字母、数字、下划线、点和连字符",
    )
    email: EmailStr = Field(max_length=254, description="登录邮箱")
    display_name: str | None = Field(default=None, max_length=100, description="展示名称")

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        """去除用户名首尾空白并转为小写。

        参数:
            value: 请求中提交的原始用户名。

        返回值:
            规范化后的用户名；非字符串原样交给 Pydantic 报错。
        """
        # 1. 与注册接口保持相同的大小写规范化规则。
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """去除邮箱首尾空白并转为小写。

        参数:
            value: 请求中提交的原始邮箱。

        返回值:
            规范化后的邮箱；非字符串原样交给 EmailStr 校验。
        """
        # 1. 与注册接口保持相同的大小写规范化规则。
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_display_name(cls, value: object) -> object:
        """去除展示名称首尾空白，空字符串按未设置处理。

        参数:
            value: 请求中提交的原始展示名称。

        返回值:
            规范化后的展示名称；未提供时返回 None。
        """
        # 1. 空字符串不覆盖默认展示名称，保持与 Mock 行为一致。
        if isinstance(value, str):
            return value.strip() or None
        return value


class RegisterRequest(BaseModel):
    """公开注册请求；禁止客户端提交 role、tenant_id 等权限字段。"""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9_.-]*$",
        description="登录用户名，仅允许小写字母、数字、下划线、点和连字符",
    )
    email: EmailStr = Field(max_length=254, description="登录邮箱")
    password: str = Field(min_length=8, max_length=128, description="明文密码，注册时哈希后保存")

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        """去除用户名首尾空白并转为小写。

        参数:
            value: 请求中提交的原始用户名字段。

        返回值:
            规范化后的用户名；非字符串原样返回交给 Pydantic 报错。
        """
        # 1. 统一小写，使注册和登录的用户名不区分大小写。
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """去除邮箱首尾空白并转为小写。

        参数:
            value: 请求中提交的原始邮箱字段。

        返回值:
            规范化后的邮箱；非字符串原样返回交给 EmailStr 校验。
        """
        # 1. 统一小写，避免同一邮箱因大小写不同绕过唯一约束。
        return value.strip().lower() if isinstance(value, str) else value


class LoginRequest(BaseModel):
    """用户名或邮箱登录请求。"""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=254, description="用户名或邮箱")
    password: str = Field(min_length=1, max_length=128, description="登录密码")

    @field_validator("username", mode="before")
    @classmethod
    def normalize_account(cls, value: object) -> object:
        """去除登录账号首尾空白并转为小写。

        参数:
            value: 请求中提交的原始账号字段。

        返回值:
            规范化后的账号；非字符串原样返回交给 Pydantic 报错。
        """
        # 1. 与注册时保存的小写用户名和邮箱保持一致。
        return value.strip().lower() if isinstance(value, str) else value


class ChangePasswordRequest(BaseModel):
    """修改当前用户密码请求；禁止提交角色、租户等额外字段。"""

    model_config = ConfigDict(extra="forbid")

    old_password: str = Field(min_length=1, max_length=128, description="当前密码")
    new_password: str = Field(min_length=8, max_length=128, description="新密码")

    @field_validator("new_password", mode="after")
    @classmethod
    def reject_same_password(cls, value: str, info: ValidationInfo) -> str:
        """校验新密码不能与当前密码相同。

        参数:
            value: 校验通过的新密码。
            info: 已校验字段上下文，包含 old_password。

        返回值:
            校验通过的新密码。
        """
        # 1. 旧密码已先完成字段校验，可直接比较两次提交的明文。
        if value == info.data.get("old_password"):
            raise PydanticCustomError("password_unchanged", "新密码不能与当前密码相同")
        return value


class UpdateProfileRequest(BaseModel):
    """修改当前用户个人资料请求；禁止提交角色、租户、用户名等权限字段。"""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(
        default=None,
        max_length=100,
        description="展示名称；null 或空字符串表示清除",
    )
    email: EmailStr | None = Field(
        default=None,
        max_length=254,
        description="登录邮箱，自动去空白并小写",
    )

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_display_name(cls, value: object) -> object:
        """将展示名称去除首尾空白，空字符串按清除处理。

        参数:
            value: 请求中提交的展示名称字段。

        返回值:
            规范化后的展示名称；非字符串原样返回交给 Pydantic 报错。
        """
        # 1. null 保持清除语义，空字符串也转换为 None。
        if value is None:
            return None
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        """拒绝显式 null 邮箱并统一去除空白和小写。

        参数:
            value: 请求中提交的邮箱字段。

        返回值:
            规范化后的邮箱；非字符串原样返回交给 Pydantic 报错。
        """
        # 1. 字段缺省时不会进入校验器，显式传入 null 视为非法邮箱。
        if value is None:
            raise PydanticCustomError("email_not_null", "邮箱不能为空")
        # 2. 与注册和登录保持一致，去除首尾空白并统一小写。
        return value.strip().lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        """校验至少提交 display_name 或 email 中的一项。

        参数:
            无。

        返回值:
            校验通过的当前请求对象。
        """
        # 1. 通过已提交字段集合区分“未提交”与“显式提交空值”。
        if not self.model_fields_set.intersection({"display_name", "email"}):
            raise PydanticCustomError(
                "profile_field_required",
                "至少提供 display_name 或 email 一项",
            )
        return self


class UserInfo(BaseModel):
    """当前登录用户的业务身份与权限信息。"""

    id: int = Field(description="用户主键")
    username: str = Field(description="用户名")
    email: str = Field(description="邮箱")
    display_name: str | None = Field(default=None, description="展示名称")
    avatar_url: str | None = Field(default=None, description="受保护头像地址；未设置头像时为 null")
    tenant_id: str = Field(description="所属租户 ID")
    role: str = Field(description="租户内角色")
    editions: list[str] = Field(description="所属租户允许访问的产品版本")


class ActivateRequest(BaseModel):
    """激活账号并设置密码请求；禁止提交角色、租户等额外字段。"""

    model_config = ConfigDict(extra="forbid")

    activation_token: str = Field(max_length=256, description="一次性激活令牌明文")
    new_password: str = Field(min_length=8, max_length=128, description="新密码，8~128 位")

    @field_validator("activation_token", mode="before")
    @classmethod
    def normalize_activation_token(cls, value: object) -> object:
        """去除激活令牌首尾空白并拒绝空令牌。

        参数:
            value: 请求中提交的原始激活令牌字段。

        返回值:
            去除首尾空白后的激活令牌；非字符串原样交给 Pydantic 报错。
        """
        # 1. 令牌只做去空白，空字符串按缺少令牌返回 422。
        if isinstance(value, str):
            normalized = value.strip()
            if not normalized:
                raise PydanticCustomError("activation_token_empty", "激活令牌不能为空")
            return normalized
        return value


class ActivationInfo(BaseModel):
    """一次性激活令牌响应，明文令牌只在创建或重发时返回。"""

    activation_token: str = Field(description="一次性激活令牌明文，仅本次响应返回")
    expires_at: datetime = Field(description="激活令牌过期时间（UTC）")


class AuthResponse(BaseModel):
    """注册或登录成功后的认证响应。"""

    access_token: str = Field(description="JWT 访问令牌")
    token_type: str = Field(default="Bearer", description="令牌类型")
    expires_in: int = Field(description="访问令牌有效秒数")
    user: UserInfo = Field(description="当前登录用户信息")
