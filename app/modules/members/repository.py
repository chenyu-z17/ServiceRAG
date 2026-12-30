"""租户成员管理 PostgreSQL 数据访问。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import ActivationToken, User
from app.modules.members.schemas import MemberRole, MemberStatusFilter


class MemberRepository:
    """封装当前租户成员查询、创建和状态更新的数据库操作。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def member_exists(self, username: str, email: str) -> bool:
        """判断用户名或邮箱是否已被任意用户占用。

        参数:
            username: 规范化后的用户名。
            email: 规范化后的邮箱。

        返回值:
            已存在返回 True，否则返回 False。
        """
        # 1. 用户名和邮箱全局唯一，只查询主键列。
        stmt = select(User.id).where(or_(User.username == username, User.email == email)).limit(1)
        return await self._session.scalar(stmt) is not None

    async def list_members(
        self,
        tenant_id: str,
        *,
        page: int,
        page_size: int,
        role: MemberRole | None = None,
        status: MemberStatusFilter | None = None,
    ) -> tuple[list[User], int]:
        """按当前租户和筛选条件分页查询成员。

        参数:
            tenant_id: 当前登录租户 ID。
            page: 页码，从 1 开始。
            page_size: 每页条数。
            role: 可选的成员角色筛选。
            status: 可选的成员状态筛选。

        返回值:
            (当前页成员列表, 过滤后的总条数)。
        """
        # 1. 租户条件始终来自服务端登录态，再拼接角色和状态筛选。
        conditions = [User.tenant_id == tenant_id]
        if role is not None:
            conditions.append(User.role == role)
        if status is not None:
            conditions.append(User.status == status)

        # 2. 先查询过滤后的总数，空结果不再执行分页查询。
        total_result = await self._session.scalar(
            select(func.count()).select_from(User).where(*conditions)
        )
        total = int(total_result or 0)
        if total == 0:
            return [], 0

        # 3. 按创建时间倒序、主键倒序稳定分页。
        stmt = (
            select(User)
            .where(*conditions)
            .order_by(User.created_at.desc(), User.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all()), total

    async def get_member(
        self,
        tenant_id: str,
        user_id: int,
        *,
        for_update: bool = False,
    ) -> User | None:
        """按当前租户和用户主键查询成员。

        参数:
            tenant_id: 当前登录租户 ID。
            user_id: 目标成员主键。
            for_update: 是否加行锁，供角色/状态更新和重发令牌使用。

        返回值:
            成员 ORM 对象；不存在或不属于当前租户时返回 None。
        """
        # 1. 同时限制租户和主键，跨租户访问统一按不存在处理。
        stmt = select(User).where(User.tenant_id == tenant_id, User.id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_active_admins(self, tenant_id: str) -> int:
        """统计租户内有效管理员数量。

        参数:
            tenant_id: 租户唯一标识。

        返回值:
            角色为 admin 且状态为 active 的成员数量。
        """
        # 1. 只统计 active 管理员，待激活和已停用管理员不计入保护数量。
        result = await self._session.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.tenant_id == tenant_id,
                User.role == "admin",
                User.status == "active",
            )
        )
        return int(result or 0)

    async def invalidate_unused_activation_tokens(
        self,
        user_id: int,
        used_at: datetime,
    ) -> None:
        """把指定用户此前未使用的激活令牌全部标记为已失效。

        参数:
            user_id: 成员用户主键。
            used_at: 失效时间。

        返回值:
            无返回值。
        """
        # 1. 只更新 used_at 为空的旧令牌，新令牌在同一事务内随后写入。
        stmt = (
            update(ActivationToken)
            .where(
                ActivationToken.user_id == user_id,
                ActivationToken.used_at.is_(None),
            )
            .values(used_at=used_at)
        )
        await self._session.execute(stmt)

    def add_user(self, user: User) -> None:
        """把新建成员加入当前数据库会话。

        参数:
            user: 待写入的 User ORM 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由业务服务在事务内 flush 和提交。
        self._session.add(user)

    def add_activation_token(self, activation_token: ActivationToken) -> None:
        """把新建激活令牌加入当前数据库会话。

        参数:
            activation_token: 待写入的 ActivationToken ORM 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由业务服务在事务内 flush 和提交。
        self._session.add(activation_token)
