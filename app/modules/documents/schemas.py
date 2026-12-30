"""文档管理接口的请求和响应数据结构。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# 文档来源类型允许值。
DocumentSourceType = Literal["product_doc", "sop", "ticket"]
# 文档状态允许值；indexing / failed 预留给后续入库任务能力。
DocumentStatus = Literal["active", "indexing", "failed", "archived"]


class DocumentSummary(BaseModel):
    """文档列表项摘要，仅包含列表展示所需字段。"""

    model_config = ConfigDict(from_attributes=True)

    doc_id: str = Field(description="文档唯一 ID")
    source_type: DocumentSourceType = Field(description="来源类型")
    title: str = Field(description="文档标题")
    edition: str = Field(description="适用版本")
    topic: str = Field(description="知识主题")
    tenant_scope: str = Field(description="租户范围")
    acl_groups: list[str] = Field(description="可见角色列表")
    status: DocumentStatus = Field(description="文档状态")
    created_at: datetime = Field(description="创建时间")
    updated_at: datetime = Field(description="更新时间")


class DocumentDetailDocument(DocumentSummary):
    """文档详情中的文档元数据，仅比列表项多来源链接。"""

    source_url: str | None = Field(description="来源链接")


class DocumentDetailResponse(BaseModel):
    """文档详情响应：文档元数据与父块、子块、图片数量。"""

    document: DocumentDetailDocument = Field(description="文档元数据")
    parent_count: int = Field(description="父块数量")
    child_count: int = Field(description="Milvus 子块数量")
    image_count: int = Field(description="去重后的图片数量")


class UpdateDocumentStatusRequest(BaseModel):
    """归档或恢复文档请求：只允许切换 active 与 archived。"""

    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "archived"] = Field(
        description="目标状态：archived 归档；active 恢复"
    )


class IngestStats(BaseModel):
    """文档入库统计：父块、子块和去重图片数量。"""

    parent_count: int = Field(description="父块数量")
    child_count: int = Field(description="子块数量")
    image_count: int = Field(description="去重图片数量")


class UploadDocumentResponse(BaseModel):
    """上传 Markdown 并入库的响应。"""

    doc_id: str = Field(description="文档唯一 ID")
    source_type: DocumentSourceType = Field(description="来源类型")
    tenant_scope: str = Field(description="服务端强制设置的租户范围")
    status: Literal["indexed", "skipped"] = Field(description="入库结果")
    stats: IngestStats = Field(description="入库统计")


class TriggerIngestRequest(BaseModel):
    """触发已有文档重新入库的请求。"""

    model_config = ConfigDict(extra="forbid")

    doc_ids: list[str] = Field(
        min_length=1,
        max_length=50,
        description="需要重新入库的文档 ID，1~50 个且不能重复",
    )
    force: bool = Field(default=False, description="是否忽略内容哈希强制重建")

    @field_validator("doc_ids")
    @classmethod
    def normalize_doc_ids(cls, value: list[str]) -> list[str]:
        """去除首尾空白并拒绝空值和重复文档 ID。"""
        # 1. 逐个清理文档 ID，并检查空值、重复值。
        normalized = [item.strip() for item in value]
        if any(not item for item in normalized):
            raise ValueError("doc_ids 不能包含空值")
        if len(set(normalized)) != len(normalized):
            raise ValueError("doc_ids 不能重复")
        return normalized


class IngestResultItem(BaseModel):
    """单篇文档的重新入库结果。"""

    doc_id: str = Field(description="文档唯一 ID")
    status: Literal["indexed", "skipped", "failed"] = Field(description="入库结果")
    parent_count: int = Field(description="父块数量")
    child_count: int = Field(description="子块数量")
    image_count: int = Field(description="去重图片数量")
    error_message: str | None = Field(description="脱敏后的失败或跳过原因")


class TriggerIngestResponse(BaseModel):
    """批量重新入库的汇总响应。"""

    total: int = Field(description="本次处理的文档总数")
    indexed: int = Field(description="重建索引的文档数")
    skipped: int = Field(description="跳过的文档数")
    failed: int = Field(description="失败的文档数")
    results: list[IngestResultItem] = Field(description="逐篇入库结果")
