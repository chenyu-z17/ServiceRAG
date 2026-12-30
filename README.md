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

## 项目结构

```text
.
├── app/                              # FastAPI 后端
│   ├── __main__.py                   # 后端启动入口
│   ├── main.py                       # 应用创建、生命周期与路由注册
│   ├── agent/                        # LangGraph 对话 Agent、提示词、消息与闲聊节点
│   ├── core/                         # 配置、异常处理、统一响应、权限上下文与安全工具
│   ├── infra/                        # 数据库、checkpointer、对象存储等基础设施
│   ├── modules/                      # 业务模块：auth/chat/search/documents/images/
│   │                                 # feedback/eval/tenants/members/audit
│   ├── observability/                # Langfuse 追踪
│   └── rag/                          # 检索、重排、查询改写、ACL、图片与向量存储
├── scripts/                          # 运维与离线脚本
│   ├── ingest.py                     # 知识库入库入口
│   ├── seed_auth.py                  # 演示租户与账号初始化
│   ├── loader.py / parser.py / chunker.py / pipeline.py / repository.py
│   ├── search.py / dry_run.py        # 登录态检索测试与入库预演
│   └── sync_images_to_oss.py         # 本地图片同步到 OSS
├── data/                             # 数据与素材
│   ├── docs/ sop/ tickets/           # 产品文档、SOP、工单
│   ├── eval/                         # 离线评测数据
│   ├── images/                       # 本地图片存储
│   └── tenants.json                  # 演示租户配置
├── deploy/                           # Docker Compose 部署
│   ├── docker-compose.yml            # PostgreSQL、Milvus、etcd、Silo、Attu、app、frontend
│   ├── .env.example                  # 部署环境变量模板
│   ├── postgres/init/001_init.sql    # 数据库初始化脚本
│   ├── milvus/user.yaml.example      # Milvus 用户配置模板
│   └── README.md                     # 部署说明
├── frontend/                         # React + TypeScript + Vite 前端
│   ├── src/
│   │   ├── api/                      # 后端接口封装、SSE、上传与类型定义
│   │   ├── components/               # auth/knowledge/search/workspace/audit/layout/ui
│   │   ├── pages/                    # 登录、工作台、知识库、检索、评测、成员、审计等页面
│   │   ├── hooks/ lib/ stores/       # 自定义 hooks、工具函数与状态管理
│   │   └── App.tsx                   # 前端路由入口
│   ├── Dockerfile                    # 前端多阶段构建
│   └── nginx.conf                    # 静态资源与 API 反向代理
├── tests/                            # pytest 测试
├── Dockerfile                        # 后端镜像构建
├── pyproject.toml / uv.lock          # Python 依赖与锁定版本
├── .env.example                      # 本地开发环境变量模板
└── README.md
```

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
cp -n deploy/milvus/user.yaml.example deploy/milvus/user.yaml
chmod 644 deploy/milvus/user.yaml

# 编辑 deploy/.env：填写部署密码、AUTH__JWT_SECRET、模型 API Key 等
# deploy/.env.example 默认使用阿里云 PyPI 镜像，国内部署可直接使用
# 编辑 deploy/milvus/user.yaml：填写 credential.siliconflow.apikey

docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps

# 首次初始化演示账号
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/seed_auth.py --password "你的演示密码"

# 首次入库知识库
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/ingest.py --data-dir data
```

默认访问地址：

- 前端：`http://<服务器地址>:8081`
- 后端健康检查：`http://<服务器地址>:8080/health`
- Attu：`http://<服务器地址>:8000`

容器部署会挂载 `data/` 到 `/app/data`，后端连接 `postgres:5432` 与 `milvus:19530`，前端由 Nginx 提供静态文件并反向代理 `/api`、`/health`。完整部署步骤和故障排查见 [deploy/README.md](deploy/README.md)。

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
- 后端 Docker 构建通过 `deploy/.env` 中的 `UV_DEFAULT_INDEX` 选择 PyPI 镜像源；模板默认使用阿里云镜像，Compose 会将其作为 build arg 传给 `Dockerfile`。镜像构建较慢时优先修改该配置。
- 如果 `ghcr.io` / Docker Hub 拉取基础镜像较慢，需要给 Docker daemon 配置代理，这与 PyPI 镜像源是两个独立设置。
- 数据库初始化脚本为 `deploy/postgres/init/001_init.sql`，全新 PostgreSQL 数据卷会自动执行；应用启动时会自动创建 LangGraph checkpointer 表。
- LLM 默认示例为 OpenCode Go，通过 `MODEL__LLM__SESSION_HEADER` 配置 `x-opencode-session` 请求头；接入普通 OpenAI 兼容接口时将该变量留空即可关闭。
- 图片存储支持本地 `data/images` 和阿里云 OSS 私有 Bucket；使用 OSS 时 `OSS__ENDPOINT` 必须与 Bucket 所在地域一致，否则上传会返回 403。
- Milvus 重排凭据位于 `deploy/milvus/user.yaml` 的 `credential.siliconflow.apikey`，不要在该文件中覆盖 `proxy.http` 端口，避免与 Milvus 管理端口 `9091` 冲突。
- 完整配置项见模板文件及 `docs/` 下的本地文档。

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
