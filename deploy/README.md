# ServiceRAG 部署说明

目标部署目录：VM `192.168.86.129` 上的 **`/opt/servicerag`**（完整仓库结构）。

包含：

- FastAPI 应用容器：从仓库根目录 `Dockerfile` 构建，连接 PostgreSQL 与 Milvus，宿主机默认映射 `8080 -> 8000`
- 前端 Nginx 容器：从 `frontend/Dockerfile` 多阶段构建，提供 Vite 静态文件并将 `/api`、`/health` 代理到 `app:8000`，宿主机默认映射 `8081 -> 80`
- PostgreSQL 16：保存文档、父块、图片、租户、用户、会话摘要、反馈、评测与审计等业务表
- Milvus v3.0.0 standalone + etcd + Silo（S3 兼容对象存储）：保存 `child_chunks`
- Milvus 3.0 模型排名器（Model Ranker）：通过 `deploy/milvus/user.yaml` 配置 SiliconFlow 的 rerank 模型凭据
- PostgreSQL 初始化 SQL、部署环境模板和 Compose 编排文件

> 重排模型不在本地部署，也不使用本地 CrossEncoder 服务。Milvus 在检索阶段直接调用 SiliconFlow 的 rerank API。

## 目录结构

```text
/opt/servicerag/
├── Dockerfile
├── .dockerignore
├── pyproject.toml
├── uv.lock
├── app/                         # FastAPI 后端代码
├── scripts/                     # 初始化与入库脚本
├── data/                        # 挂载到应用容器 /app/data
├── frontend/                    # 前端源码与容器构建文件
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .dockerignore
└── deploy/
    ├── docker-compose.yml       # PostgreSQL + Milvus + etcd + Silo + Attu + FastAPI app + 前端 Nginx
    ├── .env                     # 部署密码、端口与应用配置（不要提交）
    ├── .env.example
    ├── README.md
    ├── postgres/
    │   └── init/001_init.sql    # 首次启动自动创建全部表、索引、触发器和初始租户
    └── milvus/
        ├── user.yaml            # 实际配置，含 SiliconFlow API Key（已被 git 忽略）
        └── user.yaml.example    # 配置模板，apikey 为占位值
```

## 服务与端口

| 服务 | 容器名 | 宿主机端口 | 说明 |
|---|---|---:|---|
| FastAPI 应用 | `servicerag-app` | 8080 | 后端服务，容器内监听 8000；健康检查 `/health` |
| 前端 Nginx | `servicerag-frontend` | 8081 | 前端页面与 `/api`、`/health` 反向代理，容器内监听 80 |
| PostgreSQL | `servicerag-postgres` | 5432 | 应用容器通过内部网络 `postgres:5432` 连接；宿主机端口用于调试 |
| Milvus | `servicerag-milvus` | 19530 / 9091 | gRPC 端口 19530，健康检查 9091 |
| Attu | `servicerag-attu` | 8000 | Milvus Web 管理界面，浏览器访问 `http://192.168.86.129:8000` |
| etcd / Silo | `servicerag-etcd` / `servicerag-minio` | 不暴露 | Silo 兼容 MinIO S3 API，仅供 Milvus 内部使用 |

## Milvus 模型排名器配置

`deploy/milvus/user.yaml` 挂载到容器内 `/milvus/configs/user.yaml`，核心配置如下（实际文件中的 `apikey` 已填入当前 SiliconFlow Key）：

```yaml
# 当前 etcd 未启用鉴权，关闭 Milvus 3.0 默认的 etcd 认证
etcd:
  auth:
    enabled: false

mq:
  type: woodpecker

credential:
  siliconflow:
    apikey: "实际 SiliconFlow API Key"

function:
  model:
    requestTimeout: 30s
  rerank:
    model:
      providers:
        siliconflow:
          credential: siliconflow
          enable: true
          url: https://api.siliconflow.cn/v1/rerank
```

说明：

- `credential.siliconflow` 定义凭据，名称 `siliconflow` 供 `function.rerank.model.providers.siliconflow.credential` 引用。
- `function.rerank.model.providers.siliconflow.url` 指向 SiliconFlow 的 rerank 接口，不是 Embedding 的 `/v1/embeddings`。
- 模型名在检索请求的 Function Chain 中指定，参数名必须是 **`model_name`**（不是 `model`）；缺少时会报 `siliconflow rerank model name is required`。
- 已验证可用的 `pymilvus 3.0.7` 调用示例：

  ```python
  from pymilvus.function_chain import FunctionChain, FunctionChainStage, col, fn

  chain = (
      FunctionChain(FunctionChainStage.L2_RERANK, name="siliconflow_rerank")
      .map(
          "$score",
          fn.rerank_model(
              col("text"),
              queries=[query],
              provider="siliconflow",
              model_name="模型名",
              top_k=8,
          ),
      )
  )
  client.search(
      collection_name="servicerag_child_chunks",
      data=[query_vector],
      anns_field="embedding",
      limit=20,
      output_fields=["text", "parent_id"],
      function_chains=chain,
  )
  ```

- 重排必须放在 `FunctionChainStage.L2_RERANK`；`rerank_model` 在 Milvus 3.0 中仅支持 L2 阶段。
- 查询集合必须已执行 `load_collection` 且至少有一条数据；单 shard 空结果命中 Milvus 3.0.0 的 `unsupported ID type` 已知问题（后续 3.0.x 已修复）。
- Milvus 3.0 容器以非 root 用户运行，`user.yaml` 需要对容器内进程可读。当前设置为 `chmod 644`；不要改成 `600`，否则启动时报 `open /milvus/configs/user.yaml: permission denied`。
- `etcd.auth.enabled: false` 用于关闭 Milvus 3.0 默认开启的 etcd 鉴权，与当前未启用鉴权的 etcd 服务匹配；如果后续给 etcd 启用鉴权，需要同步修改此处并配置用户名密码。
- `mq.type: woodpecker` 使用 Milvus 3.0 内嵌的 Woodpecker 消息队列（基于 etcd 与对象存储），不需要额外部署 Kafka；否则默认可能退化为连接 `localhost:9092` 并反复报错。
- 不再覆盖 `proxy.http` 端口：Milvus 3.0 的管理端口默认就是 `9091`，再设置 `proxy.http.port: 9091` 会因端口冲突导致启动失败。
- 更换 API Key 后执行 `docker compose -f deploy/docker-compose.yml restart milvus` 生效。

## 部署步骤

`deploy/docker-compose.yml` 中的 `app` 服务以仓库根目录为构建上下文（`context: ..`），`frontend` 服务以 `frontend/` 为构建上下文（`context: ../frontend`），因此 VM 上需要保留完整仓库目录（包含 `frontend/`），而不是只复制 `deploy/`。

```bash
# 在本地仓库根目录执行：同步后端运行所需文件到 VM
rsync -av \
  --exclude '.venv' \
  --exclude 'node_modules' \
  --exclude '.git' \
  --exclude '.env' \
  ./ <user>@192.168.86.129:/opt/servicerag/

# 在 VM 上执行
cd /opt/servicerag
cp -n deploy/.env.example deploy/.env
# 编辑 deploy/.env：填写 POSTGRES_PASSWORD、MINIO_ROOT_PASSWORD、AUTH__JWT_SECRET、模型 API Key 等
# 准备 deploy/milvus/user.yaml（参考 user.yaml.example）
sudo docker compose -f deploy/docker-compose.yml up -d --build
sudo docker compose -f deploy/docker-compose.yml ps
```

Windows 本地没有 `rsync` 时，可用 `scp` 或 SSH 工具上传同样文件，排除 `.venv`、`node_modules`、`.git` 和真实 `.env`。

已有 VM 如果之前只部署了 `deploy/` 目录下的文件，需要整理为上述完整仓库结构；同时把旧 `.env` 中的 `POSTGRES_PASSWORD`、`MINIO_ROOT_PASSWORD` 等迁移到 `deploy/.env`，保持原值不变，才能继续使用已有的 PostgreSQL/MinIO 数据卷。

`deploy/.env` 是容器部署配置，`POSTGRES_PASSWORD` 会由 Compose 同时用于 PostgreSQL 初始化并注入应用容器的 `POSTGRES__PASSWORD`；如果在宿主机直接运行应用，根目录 `.env` 的 `POSTGRES__PASSWORD` 仍需与 `deploy/.env` 保持一致。

### 首次启动说明

- PostgreSQL 只在 `postgres_data` 数据卷为空时执行 `deploy/postgres/init/001_init.sql`。该脚本是唯一的初始化入口，已合并历史增量迁移，自动创建业务表、认证表、会话摘要表、反馈表、评测表、审计日志表，并写入 `tenant-a` / `tenant-b` / `tenant-c` 三个业务租户和 `platform` 运营租户（不创建用户）。
- 如果数据卷已经存在，修改 `deploy/postgres/init/001_init.sql` 不会自动生效；当前部署不再维护单独的迁移脚本。已有数据库如已是最新结构无需操作；旧数据卷缺少新字段或约束时，请按本文“常见问题”中的“已有 PostgreSQL 数据卷需要同步结构更新”执行升级 SQL；如需重建，请先备份数据，再删除 `servicerag_postgres_data` 数据卷并重新执行 `docker compose -f deploy/docker-compose.yml up -d postgres`（会清空 PostgreSQL 数据）。
- `001_init.sql` 已包含 `platform` 运营租户、`platform_admin` 角色约束、`pending_activation` 用户状态、`activation_tokens` 激活令牌表、`eval_runs` / `eval_results` 离线评测表、只追加的 `audit_logs` 审计日志表，以及图片多租户隔离字段 `image_assets.tenant_scope`、`(tenant_scope, sha256)` 唯一约束和 `users.email VARCHAR(254)`；平台管理员账号由 `scripts/seed_auth.py` 创建。
- `app` 容器等待 `postgres` 与 `milvus` 健康后启动，启动时自动初始化 checkpointer 表并提供 `/health`；默认宿主机端口 `8080` 映射容器 `8000`，可在 `deploy/.env` 通过 `APP_PORT` 修改。
- 应用容器挂载仓库根目录 `data/` 到 `/app/data`：本地图片、上传文件和头像在容器重启后保留；如果使用 OSS，请在 `deploy/.env` 设置 `STORAGE__BACKEND=oss` 并填写 `OSS__*` 配置。
- `frontend` 容器等待 `app` 健康后启动，Nginx 将 `/api`、`/health` 代理到 `app:8000`，并关闭 `/api` 的代理缓冲以支持 SSE；默认通过 `APP_PORT`/`FRONTEND_PORT` 访问 `http://192.168.86.129:8080` 和 `http://192.168.86.129:8081`。
- 当前环境已完成空表重建与全量验证：`documents` 80、`parent_chunks` 417、`image_assets` 79、`document_images` 129、`tenants` 4（含 `platform`）；Milvus `servicerag_child_chunks` 881 条向量。

- 数据库初始化完成后，在容器内执行种子脚本创建演示账号（密码由执行者指定，仅以 Argon2 哈希入库）：

  ```bash
  docker compose -f deploy/docker-compose.yml exec app \
    python scripts/seed_auth.py --password "你的演示密码"
  ```

- 如果需要完全重建知识库表但保留租户/用户，可先确认数据可重建，再依次删除 `document_images`、`image_assets`、`parent_chunks`、`documents`，然后重新执行 `deploy/postgres/init/001_init.sql` 并重新运行入库脚本；如果需要连同认证数据一起清空，再删除 `servicerag_postgres_data` 数据卷并重新 `up -d postgres`。
- Milvus 首次启动需要拉取 `milvusdb/milvus:v3.0.0`、etcd 和 Silo 镜像；VM 上已有这些镜像缓存。
- 确认 `deploy/milvus/user.yaml` 已上传且包含有效的 SiliconFlow API Key；`user.yaml.example` 只是模板。

## 验证命令

```bash
# FastAPI 健康检查
curl -s http://192.168.86.129:8080/health

# 前端页面与日志
curl -I -s http://192.168.86.129:8081 | head -1
docker compose -f deploy/docker-compose.yml logs --tail=100 frontend

# 应用日志
docker compose -f deploy/docker-compose.yml logs --tail=100 app

# PostgreSQL 表
docker compose -f deploy/docker-compose.yml exec postgres psql -U postgres -d servicerag -c '\dt'

# Milvus 健康检查
curl -s http://192.168.86.129:9091/healthz

# Attu 管理界面
# 浏览器访问 http://192.168.86.129:8000 ，连接地址填 milvus:19530
curl -I -s http://192.168.86.129:8000 | head -1

# 查看 Milvus 启动日志
docker compose -f deploy/docker-compose.yml logs --tail=100 milvus
```

## 应用配置说明

- **容器部署**：应用配置统一写在 `deploy/.env`，Compose 会注入 `app` 容器，并用容器网络地址覆盖 `POSTGRES__HOST=postgres`、`POSTGRES__PORT=5432`、`MILVUS__URI=http://milvus:19530`。不要在 `deploy/.env` 中把数据库或 Milvus 地址写成 `localhost`。前端默认以空 `VITE_API_BASE_URL` 构建并使用同源 `/api`；如需前端独立域名直连后端，需要设置构建参数 `VITE_API_BASE_URL` 并为后端配置 CORS。
- **宿主机直接运行**：如果应用在 Windows 本机直接运行，根目录 `.env` 至少需要确认：

```env
POSTGRES__HOST=192.168.86.129
POSTGRES__PORT=5432
POSTGRES__DATABASE=servicerag
POSTGRES__PASSWORD=与 deploy/.env 中 POSTGRES_PASSWORD 一致

MILVUS__URI=http://192.168.86.129:19530

# 认证配置：生成至少 32 字符的随机密钥后填入，不要提交到 git
AUTH__JWT_SECRET=<至少 32 字符的随机字符串>
AUTH__ACCESS_TOKEN_EXPIRE_MINUTES=120
AUTH__DEFAULT_TENANT_ID=tenant-a
```

认证依赖 PostgreSQL 的 `tenants` / `users` 表，退出登录令牌撤销依赖 `revoked_tokens` 表；请确认 PostgreSQL 已执行 `deploy/postgres/init/001_init.sql` 初始化并完成 `scripts/seed_auth.py`。公开注册固定加入默认租户的 `customer` 角色；`platform_admin` 仅属于 `platform` 运营租户并由种子脚本创建，新增租户通过平台管理员的 `POST /api/v1/admin/tenants` 接口开通。

重排由 Milvus 模型排名器负责，应用侧不需要把 `MODEL__RERANK__BASE_URL` 指向本地 9998 端口。  
如果应用侧还保留直接调用 SiliconFlow rerank 的逻辑，应使用 `BAAI/bge-reranker-v2-m3` 和 `https://api.siliconflow.cn/v1/rerank`，不要填 Embedding 的 `/v1/embeddings` 地址。

## 常见问题

- **已有 PostgreSQL 数据卷需要同步结构更新**：如果旧数据库是在图片租户隔离和邮箱长度扩展前创建的，需在升级应用镜像前执行以下幂等 SQL（全新空卷初始化无需执行）：

  ```bash
  docker compose -f deploy/docker-compose.yml exec -T postgres psql -U postgres -d servicerag <<'SQL'
  ALTER TABLE users ALTER COLUMN email TYPE VARCHAR(254);
  ALTER TABLE image_assets ADD COLUMN IF NOT EXISTS tenant_scope TEXT NOT NULL DEFAULT '*';
  ALTER TABLE image_assets DROP CONSTRAINT IF EXISTS image_assets_sha256_key;
  DO $$
  BEGIN
      IF NOT EXISTS (
          SELECT 1 FROM pg_constraint
          WHERE conname = 'uq_image_assets_scope_sha256'
            AND conrelid = 'public.image_assets'::regclass
      ) THEN
          ALTER TABLE image_assets
              ADD CONSTRAINT uq_image_assets_scope_sha256 UNIQUE (tenant_scope, sha256);
      END IF;
  END $$;
  CREATE INDEX IF NOT EXISTS idx_image_assets_scope_status ON image_assets (tenant_scope, status);
  COMMENT ON COLUMN image_assets.tenant_scope IS '* 表示全局产品图片，或具体租户 ID（如 tenant-a）';
  SQL
  ```

  执行后可用以下命令确认列、约束和数量：

  ```bash
  docker compose -f deploy/docker-compose.yml exec -T postgres psql -U postgres -d servicerag -c "\d image_assets"
  ```

- **PostgreSQL 已有数据卷但表不存在**：初始化脚本只会在空数据卷自动执行，可手动执行补建（不会修改已存在表的列和约束）：

  ```bash
  docker compose -f deploy/docker-compose.yml exec -T postgres psql -U postgres -d servicerag < deploy/postgres/init/001_init.sql
  ```

- **Milvus 启动失败**：查看 `docker compose -f deploy/docker-compose.yml logs --tail=200 milvus`，重点检查 `user.yaml` 格式、etcd/MinIO 健康状态和端口占用。
- **模型排名器调用失败**：检查 `credential.siliconflow.apikey` 是否有效、`url` 是否为 `https://api.siliconflow.cn/v1/rerank`，以及 VM 是否能访问 SiliconFlow。
- **应用容器启动失败**：查看 `docker compose -f deploy/docker-compose.yml logs --tail=200 app`，优先检查 `deploy/.env` 中的 `AUTH__JWT_SECRET`、模型配置、`POSTGRES_PASSWORD` 是否齐全，以及 `postgres` / `milvus` 是否健康。
- **端口被占用**：修改 `deploy/.env` 中的 `APP_PORT`、`FRONTEND_PORT`、`ATTU_PORT`、`POSTGRES_PORT` 等宿主机端口后重新执行 `docker compose -f deploy/docker-compose.yml up -d`。
- **安全提示**：生产环境请修改 `POSTGRES_PASSWORD`、`MINIO_ROOT_PASSWORD`，并通过防火墙限制 5432 / 19530 的访问来源。
