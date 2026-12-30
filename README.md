# ServiceRAG

ServiceRAG 是面向 B2B SaaS 售后团队的多租户 RAG 知识库与坐席辅助系统，基于 **FastAPI + LangGraph + PostgreSQL + Milvus** 构建。

核心能力：

- 多租户认证、角色权限与 ACL 过滤
- 文档、图片、父子分块与离线入库
- Hybrid 检索、重排与带引用问答（支持 SSE 流式输出）
- 对话记录、回答反馈、用户头像与受保护图片访问
- 租户/成员管理、账号激活与审计日志
- 离线评测中心与 Langfuse 追踪
- React + Vite 前端工作台

## 快速开始

环境要求：Python 3.12、[uv](https://docs.astral.sh/uv/)、PostgreSQL、Milvus；前端需要 Node.js/npm。也可以直接使用 Docker Compose 启动完整依赖。

```bash
cd path/to/servicerag
cp .env.example .env
# 编辑 .env：填写 PostgreSQL / Milvus / LLM / Embedding / Rerank 配置
# 并替换 AUTH__JWT_SECRET（至少 32 个字符）

uv sync
uv run python scripts/seed_auth.py --password "你的演示密码"
uv run python scripts/ingest.py --data-dir data
uv run servicerag
```

启动后访问：

- 健康检查：`http://127.0.0.1:8000/health`
- 接口文档：`http://127.0.0.1:8000/docs`

### Docker Compose

在仓库根目录执行：

```bash
cp -n deploy/.env.example deploy/.env
# 编辑 deploy/.env：填写部署密码、AUTH__JWT_SECRET、模型 API Key 等
# 并准备 deploy/milvus/user.yaml

docker compose -f deploy/docker-compose.yml up -d --build

# 首次初始化演示账号
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/seed_auth.py --password "你的演示密码"
```

默认访问地址：

- 前端：`http://<服务器地址>:8081`
- 后端健康检查：`http://<服务器地址>:8080/health`
- Attu：`http://<服务器地址>:8000`

容器部署会挂载 `data/` 到 `/app/data`，后端连接 `postgres:5432` 与 `milvus:19530`，前端由 Nginx 提供静态文件并反向代理 `/api`、`/health`。完整部署步骤见 [deploy/README.md](deploy/README.md)。

### 前端本地开发

```bash
cd frontend
npm install
npm run dev
```

开发地址为 `http://127.0.0.1:5173`，Vite 会将 `/api` 和 `/health` 代理到 `http://127.0.0.1:8000`。

## 配置要点

- `.env` 用于本地开发，`deploy/.env` 用于 Compose 部署，均不要提交真实密钥。
- 配置模板：[.env.example](.env.example)、[deploy/.env.example](deploy/.env.example)。
- 数据库初始化脚本为 `deploy/postgres/init/001_init.sql`，全新 PostgreSQL 数据卷会自动执行；应用启动时会自动创建 LangGraph checkpointer 表。
- LLM 默认示例为 OpenCode Go，通过 `MODEL__LLM__SESSION_HEADER` 配置 `x-opencode-session` 请求头；接入普通 OpenAI 兼容接口时将该变量留空即可关闭。
- 图片存储支持本地 `data/images` 和阿里云 OSS 私有 Bucket；代码默认与 `deploy/.env.example` 模板默认是 `local`，可按部署环境切换。
- 完整配置项见模板文件及 `docs/` 下的本地文档。

## 项目结构

```text
app/             FastAPI 应用、认证、业务模块、RAG 与 LangGraph Agent
scripts/         离线入库、种子账号、检索测试与运维脚本
data/            文档、SOP、工单、评测集、图片与租户种子数据
deploy/          Compose、PostgreSQL 初始化脚本、Milvus 配置与部署说明
frontend/        React + Vite 正式前端及 Docker/Nginx 构建文件
tests/           pytest 单元测试
Dockerfile       后端镜像
```

## 常用命令

```bash
uv run pytest -q
uv run ruff check app scripts tests
uv run ruff format --check app scripts tests

npm --prefix frontend run typecheck
npm --prefix frontend run build

# 离线入库
uv run python scripts/dry_run.py --data-dir data
uv run python scripts/ingest.py --data-dir data --force

# 登录态检索测试
uv run python scripts/search.py --username admin-tenant-b \
  --password "你的演示密码" --query "如何排查 429 错误"
```

## 文档

- 部署说明：[deploy/README.md](deploy/README.md)
- 接口与业务文档：`docs/`（本地协作文档，未纳入 Git）
