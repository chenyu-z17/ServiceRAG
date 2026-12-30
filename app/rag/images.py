"""父块关联图片引用的公共组装逻辑。"""

from __future__ import annotations

from urllib.parse import quote

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.search.schemas import ImageRef
from app.rag.models import DocumentImage, ImageAsset
from app.rag.repository import RetrievalRepository


async def load_images_by_parent_order(
    session: AsyncSession,
    parent_ids: list[str],
) -> list[ImageRef]:
    """按父块顺序和图片 order_index 组装并去重受保护图片引用。

    参数:
        session: 当前请求使用的数据库会话。
        parent_ids: 按相关性排序的父块 ID 列表。

    返回值:
        通过 ACL 父块关联的图片引用列表。
    """
    # 1. 没有父块时不查询数据库。
    if not parent_ids:
        return []

    # 2. 批量查询父块图片绑定与可用图片资产。
    bindings = await RetrievalRepository(session).get_image_bindings_by_parent_ids(parent_ids)
    bindings_by_parent: dict[str, list[tuple[DocumentImage, ImageAsset]]] = {}
    for binding, asset in bindings:
        bindings_by_parent.setdefault(binding.parent_id, []).append((binding, asset))

    # 3. 按父块顺序与 order_index 输出图片，并按 (父块, 图片) 去重。
    images: list[ImageRef] = []
    seen_images: set[tuple[str, str]] = set()
    for parent_id in parent_ids:
        ordered = sorted(
            bindings_by_parent.get(parent_id, []),
            key=lambda pair: pair[0].order_index,
        )
        for binding, asset in ordered:
            key = (binding.parent_id, asset.image_id)
            if key in seen_images:
                continue
            seen_images.add(key)
            images.append(
                ImageRef(
                    image_id=asset.image_id,
                    url=f"/api/v1/images/{quote(asset.image_id, safe='')}",
                    alt=binding.alt_text,
                    caption=binding.caption,
                    parent_id=binding.parent_id,
                )
            )
    return images
