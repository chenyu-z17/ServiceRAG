"""初始化租户和演示用户：读取 data/tenants.json，写入 tenants 与 users。

运行方式：
    uv run python scripts/seed_auth.py --password "你的演示密码"
    uv run python scripts/seed_auth.py --password "新的演示密码" --reset-password

说明：
    1. 脚本可重复执行；已存在的用户默认跳过，加 --reset-password 会重置其密码哈希并使旧令牌失效。
    2. tenant-a / tenant-b / tenant-c 各创建 customer / agent / admin 三个演示账号；
       platform 运营租户创建 admin-platform（platform_admin）账号。
       用户名形如 agent-tenant-a、admin-platform。
    3. 生产环境不要使用演示账号；独立租户开通流程见 README 与 docs/project-plan.md。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

# 保证直接运行脚本时能导入项目根目录下的 app 包。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.infra.database import close_database, get_session_factory, init_database  # noqa: E402
from app.modules.auth.models import Tenant, User  # noqa: E402

logger = logging.getLogger(__name__)

# 与数据库 CHECK 约束保持一致的允许值。
ALLOWED_EDITIONS = ("cloud", "self-host")
PLATFORM_TENANT_ID = "platform"
PLATFORM_ADMIN_ROLE = "platform_admin"
TENANT_ROLES = ("customer", "agent", "admin")
PLATFORM_ROLES = (PLATFORM_ADMIN_ROLE,)
# 演示账号密码长度与注册接口保持一致。
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def _build_parser() -> argparse.ArgumentParser:
    """构建认证种子脚本的命令行参数解析器。

    参数:
        无。

    返回值:
        构建完成的 argparse 解析器。
    """
    # 1. 注册数据目录、演示密码和重置密码参数，密码不设默认值。
    parser = argparse.ArgumentParser(
        prog="servicerag-seed-auth",
        description="ServiceRAG 初始化租户和演示用户（密码使用 Argon2 哈希保存）",
    )
    parser.add_argument(
        "--data-dir",
        help="数据目录，默认读取 INGESTION__DATA_DIR 或 data",
    )
    parser.add_argument("--password", required=True, help="演示账号密码，至少 8 个字符")
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="已存在的演示用户也重置为当前密码",
    )
    return parser


def build_seed_username(role: str, tenant_id: str) -> str:
    """生成演示账号用户名。

    参数:
        role: 用户角色。
        tenant_id: 租户 ID。

    返回值:
        平台管理员固定为 ``admin-platform``，其他角色为 ``{role}-{tenant_id}``。
    """
    # 1. 平台管理员使用 admin-platform，普通租户角色保持 {role}-{tenant_id}。
    if role == PLATFORM_ADMIN_ROLE:
        return f"admin-{tenant_id}"
    return f"{role}-{tenant_id}"


def load_tenant_seeds(tenants_file: Path) -> list[dict[str, Any]]:
    """读取并校验 tenants.json 中的租户、版本和演示角色配置。

    参数:
        tenants_file: tenants.json 文件路径。

    返回值:
        规范化后的租户配置列表，每项包含 tenant_id、display_name、editions、roles。
    """
    # 1. 读取 JSON 并取得 tenants 字典。
    try:
        payload = json.loads(tenants_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"读取租户配置失败：{tenants_file}：{exc}") from exc
    tenants = payload.get("tenants") if isinstance(payload, dict) else None
    if not isinstance(tenants, dict) or not tenants:
        raise ValueError(f"租户配置缺少 tenants：{tenants_file}")

    # 2. 逐项校验租户 ID、版本和角色，去重并保持原始顺序。
    seeds: list[dict[str, Any]] = []
    for raw_tenant_id, raw_config in tenants.items():
        tenant_id = str(raw_tenant_id).strip()
        if not tenant_id or not isinstance(raw_config, dict):
            raise ValueError(f"租户配置格式错误：{raw_tenant_id}")
        raw_editions = raw_config.get("editions", [])
        editions = list(
            dict.fromkeys(str(item).strip() for item in raw_editions if str(item).strip())
        )
        if not editions or any(item not in ALLOWED_EDITIONS for item in editions):
            raise ValueError(f"租户 {tenant_id} 的 editions 配置不合法")
        allowed_roles = PLATFORM_ROLES if tenant_id == PLATFORM_TENANT_ID else TENANT_ROLES
        raw_roles = raw_config.get("roles", list(allowed_roles))
        roles = list(dict.fromkeys(str(item).strip() for item in raw_roles if str(item).strip()))
        if not roles or any(item not in allowed_roles for item in roles):
            raise ValueError(f"租户 {tenant_id} 的 roles 配置不合法")
        display_name = str(raw_config.get("display_name") or tenant_id).strip()
        seeds.append(
            {
                "tenant_id": tenant_id,
                "display_name": display_name,
                "editions": editions,
                "roles": roles,
            }
        )
    return seeds


async def seed_auth(
    password: str,
    tenants_file: Path,
    reset_password: bool = False,
) -> dict[str, int]:
    """把租户配置和演示用户写入 PostgreSQL。

    参数:
        password: 演示账号使用的明文密码，仅在内存中用于 Argon2 哈希。
        tenants_file: tenants.json 文件路径。
        reset_password: 是否重置已存在演示用户的密码哈希。

    返回值:
        包含 tenants、created、reset、skipped 数量的统计字典。
    """
    # 1. 校验密码长度并加载租户配置，配置错误时不连接数据库。
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"演示密码长度必须在 {MIN_PASSWORD_LENGTH} 到 {MAX_PASSWORD_LENGTH} 个字符之间"
        )
    seeds = load_tenant_seeds(tenants_file)
    stats = {"tenants": len(seeds), "created": 0, "reset": 0, "skipped": 0}

    # 2. 初始化数据库连接池，在一个事务内 upsert 租户并创建演示用户。
    init_database()
    try:
        async with get_session_factory()() as session:
            async with session.begin():
                for seed in seeds:
                    tenant_id = seed["tenant_id"]
                    tenant = await session.get(Tenant, tenant_id)
                    if tenant is None:
                        tenant = Tenant(
                            tenant_id=tenant_id,
                            display_name=seed["display_name"],
                            editions=seed["editions"],
                            status="active",
                        )
                        session.add(tenant)
                    else:
                        tenant.display_name = seed["display_name"]
                        tenant.editions = seed["editions"]
                    await session.flush()

                    # 3. 为租户的每个角色创建固定用户名的演示账号。
                    for role in seed["roles"]:
                        username = build_seed_username(role, tenant_id)
                        existing = await session.scalar(
                            select(User).where(User.username == username).limit(1)
                        )
                        if existing is None:
                            user = User(
                                tenant_id=tenant_id,
                                username=username,
                                email=f"{username}@example.com",
                                password_hash=hash_password(password),
                                token_version=0,
                                display_name=(
                                    "平台管理员"
                                    if role == PLATFORM_ADMIN_ROLE
                                    else f"{tenant_id} {role}"
                                ),
                                role=role,
                                status="active",
                            )
                            session.add(user)
                            stats["created"] += 1
                            continue

                        # 4. 已存在用户默认跳过；显式重置时更新密码哈希并递增令牌版本。
                        if reset_password:
                            existing.password_hash = hash_password(password)
                            existing.token_version += 1
                            stats["reset"] += 1
                        else:
                            stats["skipped"] += 1
                    await session.flush()
    finally:
        # 5. 无论事务是否成功都释放数据库连接池。
        await close_database()
    return stats


def main(argv: list[str] | None = None) -> int:
    """认证种子脚本入口。

    参数:
        argv: 命令行参数列表；None 表示使用 sys.argv。

    返回值:
        进程退出码：0 表示成功，1 表示失败。
    """
    # 1. 解析命令行参数并初始化日志。
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log)

    # 2. 解析数据目录，定位 tenants.json。
    data_dir = Path(args.data_dir or settings.ingestion.data_dir)
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    tenants_file = data_dir / "tenants.json"

    # 3. 执行初始化并输出不含密码的摘要。
    try:
        stats = asyncio.run(
            seed_auth(
                args.password,
                tenants_file,
                reset_password=args.reset_password,
            )
        )
    except Exception:
        logger.exception("认证种子初始化失败")
        return 1
    print(
        f"认证初始化完成：租户={stats['tenants']} 新建用户={stats['created']} "
        f"重置密码={stats['reset']} 跳过={stats['skipped']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
