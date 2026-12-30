"""租户和用户的 PostgreSQL 数据访问。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import ActivationToken, RevokedToken, Tenant, User


class AuthRepository:
    """封装认证服务需要的用户和租户查询。"""

    def __init__(self, session: AsyncSession) -> None:
        # 1. 保存会话，后续查询复用同一个请求级事务。
        self._session = session

    async def get_tenant(self, tenant_id: str) -> Tenant | None:
        """按租户 ID 查询租户。

        参数:
            tenant_id: 租户唯一标识。

        返回值:
            租户 ORM 对象；不存在时返回 None。
        """
        return await self._session.get(Tenant, tenant_id)

    async def find_user_by_account(self, account: str) -> User | None:
        """按用户名或邮箱查询用户。

        参数:
            account: 登录用户名或邮箱。

        返回值:
            匹配的用户 ORM 对象；不存在时返回 None。
        """
        # 1. 用户名和邮箱统一按小写保存，查询时使用相同规范化规则。
        normalized = account.strip().lower()
        stmt = (
            select(User).where(or_(User.username == normalized, User.email == normalized)).limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def exists_by_username_or_email(self, username: str, email: str) -> bool:
        """判断用户名或邮箱是否已被注册。

        参数:
            username: 规范化后的用户名。
            email: 规范化后的邮箱。

        返回值:
            已存在返回 True，否则返回 False。
        """
        # 1. 只查询主键，避免读取密码哈希等无关字段。
        stmt = select(User.id).where(or_(User.username == username, User.email == email)).limit(1)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_with_tenant(self, user_id: int) -> tuple[User, Tenant] | None:
        """按用户主键联表查询用户及所属租户。

        参数:
            user_id: 用户主键。

        返回值:
            (User, Tenant) 元组；用户或租户不存在时返回 None。
        """
        # 1. 通过 tenant_id 内连接租户，确保用户必须有合法归属租户。
        stmt = (
            select(User, Tenant)
            .join(Tenant, Tenant.tenant_id == User.tenant_id)
            .where(User.id == user_id)
        )
        result = await self._session.execute(stmt)
        row = result.first()
        if row is None:
            return None
        return row[0], row[1]

    async def email_exists_for_other_user(self, email: str, exclude_user_id: int) -> bool:
        """判断邮箱是否已被其他用户占用。

        参数:
            email: 规范化后的目标邮箱。
            exclude_user_id: 当前用户主键，允许保持自己原有邮箱。

        返回值:
            已被其他用户占用返回 True，否则返回 False。
        """
        # 1. 排除当前用户后只查询主键，避免读取无关敏感字段。
        stmt = select(User.id).where(User.email == email, User.id != exclude_user_id).limit(1)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def is_token_revoked(self, jti: str) -> bool:
        """判断访问令牌 jti 是否已被撤销。

        参数:
            jti: JWT 中的令牌唯一标识。

        返回值:
            已撤销返回 True，否则返回 False。
        """
        # 1. 只查询主键列判断黑名单中是否存在该 jti。
        stmt = select(RevokedToken.jti).where(RevokedToken.jti == jti).limit(1)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def purge_expired_revoked_tokens(self) -> None:
        """清理已过期的令牌撤销记录，避免黑名单无限增长。

        参数:
            无。

        返回值:
            无返回值。
        """
        # 1. 删除过期时间早于或等于数据库当前时间的撤销记录。
        stmt = delete(RevokedToken).where(RevokedToken.expires_at <= func.now())
        await self._session.execute(stmt)

    def add_revoked_token(self, *, jti: str, user_id: int, expires_at: datetime) -> None:
        """把当前访问令牌加入撤销黑名单会话。

        参数:
            jti: 令牌唯一标识。
            user_id: 令牌对应的用户主键。
            expires_at: 令牌过期时间，过期后可清理该记录。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由认证服务在同一事务内 flush 和提交。
        self._session.add(RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at))

    async def get_activation_token(
        self,
        token_hash: str,
        *,
        for_update: bool = False,
    ) -> ActivationToken | None:
        """按令牌哈希查询一次性激活令牌。

        参数:
            token_hash: 激活令牌的 SHA-256 哈希。
            for_update: 是否使用行锁，防止并发重复激活。

        返回值:
            匹配的 ActivationToken 对象；不存在时返回 None。
        """
        # 1. 激活时加行锁，保证同一令牌只能成功使用一次。
        stmt = select(ActivationToken).where(ActivationToken.token_hash == token_hash)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    def add_activation_token(self, activation_token: ActivationToken) -> None:
        """把新建激活令牌加入当前数据库会话。

        参数:
            activation_token: 待写入的 ActivationToken ORM 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由业务服务在事务内 flush 和提交。
        self._session.add(activation_token)

    def add_user(self, user: User) -> None:
        """把新建用户加入当前数据库会话。

        参数:
            user: 待写入的 User ORM 对象。

        返回值:
            无返回值。
        """
        # 1. 只加入会话，由认证服务在事务内 flush 和 commit。
        self._session.add(user)
