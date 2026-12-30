"""平台租户管理 PostgreSQL 数据访问。"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import ActivationToken, Tenant, User
from app.modules.tenants.schemas import TenantAdminActivationStatus, TenantStatus

# 租户管理员角色：普通租户为 admin，平台运营租户为 platform_admin。
TENANT_ADMIN_ROLES = ("admin", "platform_admin")


def _resolve_admin_activation_status(
    active_count: int,
    pending_count: int,
    disabled_count: int,
) -> TenantAdminActivationStatus:
    """按管理员状态优先级汇总租户管理员激活状态。

    参数:
        active_count: 有效管理员数量。
        pending_count: 待激活管理员数量。
        disabled_count: 已停用管理员数量。

    返回值:
        active / pending_activation / disabled / none。
    """
    # 1. 任一有效管理员即视为已激活；否则依次判断待激活、已停用和无管理员。
    if active_count > 0:
        return "active"
    if pending_count > 0:
        return "pending_activation"
    if disabled_count > 0:
        return "disabled"
    return "none"


def _escape_like(keyword: str) -> str:
    """转义 LIKE 通配符并拼成包含匹配模式。"""
    # 1. 先转义反斜杠，再转义 % 和 _，避免用户输入被当成通配符。
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class TenantRepository:
    """封装租户列表、创建和状态更新的数据库操作。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_tenants(
        self,
        *,
        page: int,
        page_size: int,
        status: TenantStatus | None = None,
        q: str | None = None,
    ) -> tuple[list[tuple[Tenant, int, TenantAdminActivationStatus]], int]:
        """按筛选条件分页查询租户、成员数和管理员激活状态。

        参数:
            page: 页码，从 1 开始。
            page_size: 每页条数。
            status: 可选的租户状态筛选。
            q: 可选的租户 ID 或展示名称关键字。

        返回值:
            (当前页 (租户, 成员数, 管理员激活状态) 列表, 过滤后的总条数)。
        """
        # 1. 拼接状态和关键字条件，总数和列表使用同一组条件。
        conditions = []
        if status is not None:
            conditions.append(Tenant.status == status)
        keyword = q.strip() if q else ""
        if keyword:
            pattern = _escape_like(keyword)
            conditions.append(
                or_(
                    Tenant.tenant_id.ilike(pattern, escape="\\"),
                    Tenant.display_name.ilike(pattern, escape="\\"),
                )
            )

        # 2. 先查询过滤后的租户总数，空结果不再执行分页查询。
        total_result = await self._session.scalar(
            select(func.count()).select_from(Tenant).where(*conditions)
        )
        total = int(total_result or 0)
        if total == 0:
            return [], 0

        # 3. 左连接用户统计成员数，并按管理员状态分别计数，按创建时间倒序稳定分页。
        member_count = func.count(User.id).label("member_count")
        active_admin_count = (
            func.count(User.id)
            .filter(User.role.in_(TENANT_ADMIN_ROLES), User.status == "active")
            .label("active_admin_count")
        )
        pending_admin_count = (
            func.count(User.id)
            .filter(User.role.in_(TENANT_ADMIN_ROLES), User.status == "pending_activation")
            .label("pending_admin_count")
        )
        disabled_admin_count = (
            func.count(User.id)
            .filter(User.role.in_(TENANT_ADMIN_ROLES), User.status == "disabled")
            .label("disabled_admin_count")
        )
        stmt = (
            select(
                Tenant,
                member_count,
                active_admin_count,
                pending_admin_count,
                disabled_admin_count,
            )
            .outerjoin(User, User.tenant_id == Tenant.tenant_id)
            .where(*conditions)
            .group_by(
                Tenant.tenant_id,
                Tenant.display_name,
                Tenant.editions,
                Tenant.status,
                Tenant.created_at,
                Tenant.updated_at,
            )
            .order_by(Tenant.created_at.desc(), Tenant.tenant_id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self._session.execute(stmt)
        rows = [
            (
                row[0],
                int(row[1]),
                _resolve_admin_activation_status(int(row[2]), int(row[3]), int(row[4])),
            )
            for row in result.all()
        ]
        return rows, total

    async def get_tenant(self, tenant_id: str, *, for_update: bool = False) -> Tenant | None:
        """按租户 ID 查询租户。

        参数:
            tenant_id: 租户唯一标识。
            for_update: 是否加行锁，供状态更新事务使用。

        返回值:
            租户 ORM 对象；不存在时返回 None。
        """
        # 1. 按主键查询，更新状态时加行锁避免并发覆盖。
        stmt = select(Tenant).where(Tenant.tenant_id == tenant_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def tenant_exists(self, tenant_id: str) -> bool:
        """判断租户 ID 是否已存在。

        参数:
            tenant_id: 待检查的租户 ID。

        返回值:
            已存在返回 True，否则返回 False。
        """
        # 1. 只查询主键列，避免读取无关字段。
        stmt = select(Tenant.tenant_id).where(Tenant.tenant_id == tenant_id).limit(1)
        return await self._session.scalar(stmt) is not None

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

    async def count_members(self, tenant_id: str) -> int:
        """统计租户内全部成员数量。

        参数:
            tenant_id: 租户唯一标识。

        返回值:
            包含待激活与已停用成员的总人数。
        """
        # 1. 直接统计 users 表中属于该租户的全部记录。
        result = await self._session.scalar(
            select(func.count()).select_from(User).where(User.tenant_id == tenant_id)
        )
        return int(result or 0)

    async def get_admin_activation_status(
        self,
        tenant_id: str,
    ) -> TenantAdminActivationStatus:
        """查询单个租户的管理员激活状态。

        参数:
            tenant_id: 租户唯一标识。

        返回值:
            active / pending_activation / disabled / none。
        """
        # 1. 按管理员状态分别计数，再按优先级汇总为单个状态。
        stmt = (
            select(
                func.count(User.id).filter(
                    User.role.in_(TENANT_ADMIN_ROLES),
                    User.status == "active",
                ),
                func.count(User.id).filter(
                    User.role.in_(TENANT_ADMIN_ROLES),
                    User.status == "pending_activation",
                ),
                func.count(User.id).filter(
                    User.role.in_(TENANT_ADMIN_ROLES),
                    User.status == "disabled",
                ),
            )
            .select_from(User)
            .where(User.tenant_id == tenant_id)
        )
        row = (await self._session.execute(stmt)).one()
        return _resolve_admin_activation_status(
            int(row[0] or 0),
            int(row[1] or 0),
            int(row[2] or 0),
        )

    def add_tenant(self, tenant: Tenant) -> None:
        """把新建租户加入当前数据库会话。

        参数:
            tenant: 待写入的 Tenant ORM 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由业务服务在事务内 flush 和提交。
        self._session.add(tenant)

    def add_user(self, user: User) -> None:
        """把新建管理员加入当前数据库会话。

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
