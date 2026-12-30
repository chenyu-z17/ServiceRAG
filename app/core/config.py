"""从 `.env` 加载应用配置。

环境变量使用双下划线表示嵌套层级，例如：
`POSTGRES__HOST` 对应 `settings.postgres.host`，
`MODEL__LLM__MODEL` 对应 `settings.model.llm.model`。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import quote_plus

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录：app/core/config.py 向上两级。
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# 默认读取的 .env 文件位置。
ENV_FILE = PROJECT_ROOT / ".env"


class AppSettings(BaseModel):
    """HTTP 服务与运行时配置。"""

    name: str = "ServiceRAG"  # 应用名称
    env: str = "development"  # 运行环境：development / production 等
    debug: bool = True  # 是否开启 FastAPI 调试模式
    host: str = "127.0.0.1"  # 服务监听地址
    port: int = 8000  # 服务监听端口
    reload: bool = True  # 本地开发是否自动重载


class LogSettings(BaseModel):
    """日志配置。"""

    level: str = "INFO"  # 日志级别
    format: Literal["text", "json"] = "text"  # 日志输出格式
    file: str | None = "logs/servicerag.log"  # 日志文件路径；None 表示不写文件
    console: bool = True  # 是否输出到控制台


class PostgresSettings(BaseModel):
    """PostgreSQL 连接与 SQLAlchemy 连接池配置。"""

    host: str = "localhost"  # 数据库主机
    port: int = 5432  # 数据库端口
    user: str = "postgres"  # 数据库用户名
    password: SecretStr = SecretStr("postgres")  # 数据库密码
    database: str = "servicerag"  # 数据库名
    pool_size: int = 10  # 连接池常驻连接数
    max_overflow: int = 20  # 连接池最大溢出连接数
    echo: bool = False  # 是否打印 SQL 日志

    @property
    def async_dsn(self) -> str:
        """供 asyncpg 使用的 SQLAlchemy 异步 DSN。

        参数:
            无。

        返回值:
            SQLAlchemy asyncpg 使用的连接字符串。
        """
        # 1. 对用户名和密码做 URL 编码，避免特殊字符破坏 DSN。
        user = quote_plus(self.user)
        password = quote_plus(self.password.get_secret_value())

        # 2. 拼接 asyncpg 驱动前缀的 DSN。
        return f"postgresql+asyncpg://{user}:{password}@{self.host}:{self.port}/{self.database}"

    @property
    def psycopg_dsn(self) -> str:
        """供 psycopg（LangGraph checkpointer）使用的连接 DSN。

        参数:
            无。

        返回值:
            psycopg 使用的 PostgreSQL 连接字符串。
        """
        # 1. 对用户名和密码做 URL 编码，避免特殊字符破坏 DSN。
        user = quote_plus(self.user)
        password = quote_plus(self.password.get_secret_value())

        # 2. 拼接 psycopg 可直接使用的标准 PostgreSQL DSN。
        return f"postgresql://{user}:{password}@{self.host}:{self.port}/{self.database}"


class MilvusSettings(BaseModel):
    """Milvus 连接配置。"""

    uri: str = "http://localhost:19530"  # Milvus 服务地址
    token: SecretStr = SecretStr("root:Milvus")  # Milvus 访问令牌
    db_name: str = "default"  # Milvus 数据库名
    collection_name: str = "servicerag_child_chunks"  # 子块 collection 名


class LLMSettings(BaseModel):
    """对话模型配置，默认使用 OpenAI 兼容接口。"""

    model: str = "deepseek-v4.1-flash"  # 对话模型名称（默认示例为 OpenCode Go）
    base_url: str = "https://opencode.ai/inference/go/openai/v1"  # OpenAI 兼容接口地址
    api_key: SecretStr = SecretStr("replace-me")  # 模型服务 API Key
    session_header: str = "x-opencode-session"  # 会话路由请求头名称；空字符串表示不发送
    max_tokens: int = 2048  # 单次生成最大 token 数
    chitchat_max_tokens: int = Field(default=200, ge=1, le=1024)  # 闲聊 agent 最大输出 token 数
    timeout_seconds: float = 60.0  # 请求超时时间（秒）
    max_retries: int = 2  # 失败最大重试次数


class EmbeddingSettings(BaseModel):
    """向量模型配置，默认使用 SiliconFlow 的 OpenAI 兼容服务。"""

    model: str = "BAAI/bge-m3"  # 向量模型名称
    base_url: str = "https://api.siliconflow.cn/v1"  # 向量服务接口地址
    api_key: SecretStr = SecretStr("replace-me")  # 向量服务 API Key
    dimension: int = 1024  # 向量维度，需与 Milvus collection 一致
    batch_size: int = 16  # 批量向量化条数
    timeout_seconds: float = 60.0  # 请求超时时间（秒）


class RerankSettings(BaseModel):
    """重排模型配置，默认使用 SiliconFlow 的 rerank 服务。"""

    model: str = "BAAI/bge-reranker-v2-m3"  # 重排模型名称
    base_url: str = "https://api.siliconflow.cn/v1"  # 重排服务接口地址
    api_key: SecretStr = SecretStr("replace-me")  # 重排服务 API Key
    top_n: int = 8  # 重排后保留的候选数量
    timeout_seconds: float = 30.0  # 请求超时时间（秒）


class ModelSettings(BaseModel):
    """所有模型相关配置。"""

    llm: LLMSettings = Field(default_factory=LLMSettings)  # 对话模型
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)  # 向量模型
    rerank: RerankSettings = Field(default_factory=RerankSettings)  # 重排模型


class LangfuseSettings(BaseModel):
    """可选的 Langfuse 追踪配置。"""

    enabled: bool = False  # 是否启用 Langfuse 追踪
    host: str = "https://cloud.langfuse.com"  # Langfuse 服务地址
    public_key: SecretStr = SecretStr("")  # Langfuse public key
    secret_key: SecretStr = SecretStr("")  # Langfuse secret key


class AuthSettings(BaseModel):
    """登录认证和公开注册配置。"""

    jwt_secret: SecretStr  # JWT 签名密钥，至少 32 个字符
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"  # JWT 签名算法
    access_token_expire_minutes: int = Field(default=120, ge=1)  # 访问令牌有效期（分钟）
    default_tenant_id: str = Field(default="tenant-a", min_length=1)  # 公开注册固定加入的租户

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        """校验 JWT 签名密钥长度，避免使用过短的弱密钥。

        参数:
            value: 从环境变量加载的 JWT 密钥。

        返回值:
            校验通过的 JWT 密钥。
        """
        # 1. 密钥长度至少为 32 个字符，长度不足时在配置加载阶段直接失败。
        if len(value.get_secret_value()) < 32:
            raise ValueError("AUTH__JWT_SECRET 长度至少为 32 个字符")
        return value


class IngestionSettings(BaseModel):
    """离线入库与分块配置。"""

    data_dir: str = "data"  # 数据根目录
    parent_max_chars: int = 2000  # 单个父块最大字符数
    child_chunk_size: int = 600  # 单个子块最大字符数
    child_chunk_overlap: int = 80  # 子块重叠字符数
    min_child_chars: int = 120  # 触发短片段合并的最小字符数


class StorageSettings(BaseModel):
    """图片等对象资源的存储开关。"""

    backend: Literal["local", "oss"] = "local"  # 存储实现：本地文件或阿里云 OSS
    local_root: str = "data/images"  # 本地存储根目录，相对路径以项目根为基准


class OssSettings(BaseModel):
    """阿里云 OSS 私有 Bucket 配置，仅 STORAGE__BACKEND=oss 时使用。"""

    endpoint: str = ""  # OSS 地域 Endpoint，例如 https://oss-cn-hangzhou.aliyuncs.com
    bucket: str = ""  # 私有 Bucket 名称
    access_key_id: str = ""  # RAM 用户 AccessKey ID
    access_key_secret: SecretStr = SecretStr("")  # RAM 用户 AccessKey Secret
    prefix: str = "servicerag/images"  # 对象 key 统一前缀，不以斜杠开头


class Settings(BaseSettings):
    """根配置对象。"""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)  # 应用配置
    log: LogSettings = Field(default_factory=LogSettings)  # 日志配置
    postgres: PostgresSettings = Field(default_factory=PostgresSettings)  # PostgreSQL 配置
    milvus: MilvusSettings = Field(default_factory=MilvusSettings)  # Milvus 配置
    model: ModelSettings = Field(default_factory=ModelSettings)  # 模型配置
    langfuse: LangfuseSettings = Field(default_factory=LangfuseSettings)  # Langfuse 配置
    auth: AuthSettings  # 认证配置，JWT 密钥必须显式提供
    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)  # 入库与分块配置
    storage: StorageSettings = Field(default_factory=StorageSettings)  # 对象存储开关
    oss: OssSettings = Field(default_factory=OssSettings)  # 阿里云 OSS 配置

    @model_validator(mode="after")
    def validate_oss_settings(self) -> Self:
        """启用 OSS 时校验连接必需配置项。

        参数:
            无。

        返回值:
            校验通过的配置对象。
        """
        # 1. 仅在切换到 OSS 后端时检查必填项，本地开发不要求填写 OSS 凭据。
        if self.storage.backend != "oss":
            return self
        required_values = {
            "OSS__ENDPOINT": self.oss.endpoint.strip(),
            "OSS__BUCKET": self.oss.bucket.strip(),
            "OSS__ACCESS_KEY_ID": self.oss.access_key_id.strip(),
            "OSS__ACCESS_KEY_SECRET": self.oss.access_key_secret.get_secret_value().strip(),
        }
        missing = [name for name, value in required_values.items() if not value]
        if missing:
            raise ValueError(f"STORAGE__BACKEND=oss 时必须配置：{', '.join(missing)}")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """返回进程级缓存的配置实例。

    参数:
        无。

    返回值:
        进程级缓存的配置实例。
    """
    # 1. 创建配置对象，并由 lru_cache 缓存。
    return Settings()


def clear_settings_cache() -> None:
    """清空配置缓存（用于测试或修改 `.env` 后重新加载）。

    参数:
        无。

    返回值:
        无返回值。
    """
    # 1. 清空 get_settings 的进程级缓存。
    get_settings.cache_clear()
