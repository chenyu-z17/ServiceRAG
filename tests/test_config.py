import os

import pytest
from pydantic import ValidationError

from app.core.config import Settings

# 单元测试使用的 JWT 密钥，长度满足配置校验要求。
TEST_JWT_SECRET = "unit-test-jwt-secret-must-be-at-least-32-chars"
# 其他模块导入时可能把 .env 写入进程环境，配置默认值测试需清理这些前缀变量。
CONFIG_ENV_PREFIXES = (
    "APP__",
    "LOG__",
    "POSTGRES__",
    "MILVUS__",
    "MODEL__",
    "LANGFUSE__",
    "AUTH__",
    "INGESTION__",
    "STORAGE__",
    "OSS__",
)


@pytest.fixture(autouse=True)
def clean_config_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """清理进程环境中可能被其他依赖加载的 .env 配置项。

    参数:
        monkeypatch: pytest 环境变量修改工具。

    返回值:
        无返回值。
    """
    # 1. 删除配置相关的环境变量，保证默认值测试只依赖 Settings 定义。
    for key in list(os.environ):
        if key.upper().startswith(CONFIG_ENV_PREFIXES):
            monkeypatch.delenv(key, raising=False)


def test_nested_defaults_load() -> None:
    """验证嵌套配置默认值。

    参数:
        无。

    返回值:
        无返回值。
    """
    settings = Settings(_env_file=None, auth={"jwt_secret": TEST_JWT_SECRET})
    assert settings.app.name == "ServiceRAG"
    assert settings.postgres.port == 5432
    assert settings.milvus.collection_name == "servicerag_child_chunks"
    assert settings.model.llm.model == "deepseek-v4.1-flash"
    assert settings.model.llm.base_url == "https://opencode.ai/inference/go/openai/v1"
    assert settings.model.llm.session_header == "x-opencode-session"
    assert settings.model.llm.chitchat_max_tokens == 200
    assert settings.model.embedding.dimension == 1024
    assert settings.model.rerank.top_n == 8
    assert settings.auth.jwt_algorithm == "HS256"
    assert settings.auth.access_token_expire_minutes == 120
    assert settings.auth.default_tenant_id == "tenant-a"
    assert settings.ingestion.parent_max_chars == 2000
    assert settings.ingestion.child_chunk_size == 600
    assert settings.storage.backend == "local"
    assert settings.storage.local_root == "data/images"
    assert settings.oss.prefix == "servicerag/images"


def test_auth_jwt_secret_must_be_long_enough() -> None:
    """验证过短的 JWT 密钥会在配置加载阶段被拒绝。

    参数:
        无。

    返回值:
        无返回值。
    """
    with pytest.raises(ValidationError, match="至少为 32 个字符"):
        Settings(_env_file=None, auth={"jwt_secret": "too-short"})


def test_oss_backend_requires_connection_settings() -> None:
    """验证启用 OSS 后端时缺少必填配置会在加载阶段失败。

    参数:
        无。

    返回值:
        无返回值。
    """
    with pytest.raises(ValidationError, match="OSS__ENDPOINT"):
        Settings(
            _env_file=None,
            auth={"jwt_secret": TEST_JWT_SECRET},
            storage={"backend": "oss"},
        )


def test_oss_backend_accepts_complete_settings() -> None:
    """验证完整的 OSS 配置可以加载且密钥使用 SecretStr 保存。

    参数:
        无。

    返回值:
        无返回值。
    """
    settings = Settings(
        _env_file=None,
        auth={"jwt_secret": TEST_JWT_SECRET},
        storage={"backend": "oss"},
        oss={
            "endpoint": "https://oss-cn-hangzhou.aliyuncs.com",
            "bucket": "servicerag-private",
            "access_key_id": "test-access-key-id",
            "access_key_secret": "test-access-key-secret",
            "prefix": "servicerag/images",
        },
    )
    assert settings.storage.backend == "oss"
    assert settings.oss.bucket == "servicerag-private"
    assert settings.oss.access_key_secret.get_secret_value() == "test-access-key-secret"
    assert "test-access-key-secret" not in repr(settings.oss)


def test_postgres_async_dsn_is_sqlalchemy_asyncpg() -> None:
    """验证 PostgreSQL 异步 DSN 格式。

    参数:
        无。

    返回值:
        无返回值。
    """
    settings = Settings(_env_file=None, auth={"jwt_secret": TEST_JWT_SECRET})
    assert settings.postgres.async_dsn.startswith("postgresql+asyncpg://")
    assert settings.postgres.async_dsn.endswith("/servicerag")


def test_env_file_is_loaded() -> None:
    """验证项目 .env 配置可加载。

    参数:
        无。

    返回值:
        无返回值。
    """
    settings = Settings()
    # 具体值可能在 .env 中修改；这里只断言各配置分区已成功加载。
    assert settings.app.name
    assert settings.log.level
    assert settings.postgres.host
    assert settings.milvus.uri
    assert settings.model.llm.base_url
    assert len(settings.auth.jwt_secret.get_secret_value()) >= 32
    assert settings.auth.default_tenant_id
