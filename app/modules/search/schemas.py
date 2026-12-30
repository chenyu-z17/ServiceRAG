"""检索接口的请求和响应数据结构。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SearchRequest(BaseModel):
    """混合检索请求；禁止客户端提交 tenant_id、role 等权限字段。"""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=2000, description="查询文本，去首尾空白后非空")
    k: int | None = Field(
        default=None,
        ge=1,
        le=20,
        description="返回父块数量，默认使用 MODEL__RERANK__TOP_N",
    )

    @field_validator("query", mode="before")
    @classmethod
    def strip_query(cls, value: object) -> object:
        """去除查询文本首尾空白。

        参数:
            value: 请求中提交的原始查询字段。

        返回值:
            去除首尾空白后的查询文本；非字符串原样返回交给 Pydantic 报错。
        """
        # 1. 先去除首尾空白，使纯空白查询按空字符串触发长度校验失败。
        return value.strip() if isinstance(value, str) else value


class ImageRef(BaseModel):
    """检索结果关联的受保护图片引用。"""

    image_id: str = Field(description="图片资产 ID")
    url: str = Field(description="受控相对地址，例如 /api/v1/images/img_xxx")
    alt: str | None = Field(default=None, description="图片 alt 文本")
    caption: str | None = Field(default=None, description="图片说明")
    parent_id: str = Field(description="图片来源父块 ID")


class SearchResultItem(BaseModel):
    """单个检索命中的父块结果。"""

    parent_id: str = Field(description="父块 ID")
    doc_id: str = Field(description="文档 ID")
    source_type: str = Field(description="来源类型 product_doc / sop / ticket")
    title: str = Field(description="父块或文档标题")
    heading_path: list[str] = Field(description="标题路径")
    content: str = Field(description="父块完整文本，图片路径已由 images 字段提供")
    score: float = Field(description="重排或 hybrid 原始得分")
    child_id: str = Field(description="命中的子块 ID")
    child_text: str = Field(description="命中的子块文本")
    edition: str = Field(description="适用版本 cloud / self-host / both")
    topic: str = Field(description="知识主题")
    source_url: str | None = Field(default=None, description="来源链接")


class SearchResponse(BaseModel):
    """混合检索成功响应的业务数据。"""

    query: str = Field(description="规范化后的查询文本")
    trace_id: str = Field(description="请求级追踪 ID")
    results: list[SearchResultItem] = Field(description="按相关性排序的父块结果")
    images: list[ImageRef] = Field(description="通过 ACL 的父块关联图片引用")
