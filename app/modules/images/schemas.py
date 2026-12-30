"""图片上传接口的响应数据结构。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class UploadedImageItem(BaseModel):
    """单张上传图片的结果。"""

    image_id: str = Field(description="图片稳定 ID")
    file_name: str = Field(description="图片文件名")
    mime_type: str = Field(description="图片 MIME 类型")
    file_size: int = Field(description="文件字节数")
    sha256: str = Field(description="内容 SHA-256")
    width: int | None = Field(description="图片宽度，当前未探测时为 null")
    height: int | None = Field(description="图片高度，当前未探测时为 null")
    url: str = Field(description="受保护图片访问地址")
    duplicate: bool = Field(description="是否复用已有图片资产")


class UploadImagesResponse(BaseModel):
    """图片上传响应。"""

    items: list[UploadedImageItem] = Field(description="逐张图片上传结果")
