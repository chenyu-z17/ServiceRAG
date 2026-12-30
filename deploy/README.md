# ServiceRAG 部署说明

本文说明通过 Docker Compose 部署 ServiceRAG 的完整最小流程，包括依赖构建、初始化账号和首次知识库入库。

## 部署相关结构

```text
.
├── Dockerfile                         # 后端镜像，支持通过 UV_DEFAULT_INDEX 指定 PyPI 镜像源
├── pyproject.toml / uv.lock           # 后端依赖与锁定版本
├── app/ scripts/ data/                # 后端代码、初始化脚本与知识库数据
├── frontend/
│   ├── Dockerfile                     # 前端多阶段构建
│   └── nginx.conf                     # 前端静态资源和 /api、/health 反向代理
└── deploy/
    ├── docker-compose.yml             # PostgreSQL、Milvus、etcd、Silo、Attu、app、frontend
    ├── .env.example                   # 部署环境变量模板
    ├── postgres/init/001_init.sql     # PostgreSQL 首次启动初始化脚本
    ├── milvus/user.yaml.example       # Milvus 用户配置模板
    └── README.md
```

部署需要完整仓库目录，不能只复制 `deploy/`。

## 环境要求

- Docker 与 Docker Compose v2
- 服务器可访问 LLM、Embedding 和 Rerank 模型 API
- 使用 OSS 时服务器可访问对应地域的 OSS Endpoint
- 建议至少 4 CPU、8GB 内存

## 默认端口

| 服务 | 默认端口 | 说明 |
|---|---:|---|
| FastAPI 应用 | 8080 | 健康检查 `/health` |
| 前端 Nginx | 8081 | 前端页面，并代理 `/api`、`/health` |
| Attu | 8000 | Milvus 管理界面 |
| PostgreSQL | 5432 | 调试使用 |
| Milvus | 19530 / 9091 | gRPC 端口 / 健康检查 |

端口均可在 `deploy/.env` 中调整。

## 部署步骤

### 1. 准备代码

将完整仓库放到服务器目录，例如：

```bash
git clone <仓库地址> ServiceRAG
cd ServiceRAG
```

已有代码目录时直接更新代码即可。

### 2. 创建部署配置

```bash
cp deploy/.env.example deploy/.env
cp deploy/milvus/user.yaml.example deploy/milvus/user.yaml
chmod 644 deploy/milvus/user.yaml
```

编辑 `deploy/.env`：

- 修改 `POSTGRES_PASSWORD`、`MINIO_ROOT_PASSWORD`
- 填写 `AUTH__JWT_SECRET`，使用至少 32 位随机字符串
- 填写 LLM、Embedding、Rerank 的模型名称、地址和 API Key
- 确认 `UV_DEFAULT_INDEX`：模板默认使用阿里云 PyPI 镜像；如需切换可改为其他 PyPI 镜像或 `https://pypi.org/simple/`
- 本地部署默认使用 `STORAGE__BACKEND=local`；使用 OSS 时改为 `oss`，填写 `OSS__*` 配置，并确保 `OSS__ENDPOINT` 与 Bucket 所在地域一致
- 不要将数据库或 Milvus 地址填写为 `localhost`，Compose 会自动使用容器内部地址

编辑 `deploy/milvus/user.yaml`：

- 填写 `credential.siliconflow.apikey`
- 不要额外覆盖 `proxy.http` 端口，Milvus 管理端口已占用 `9091`，重复绑定会导致 proxy 组件启动失败
- 文件权限保持 `644`，确保非 root 的 Milvus 容器可读

`deploy/.env` 和 `deploy/milvus/user.yaml` 包含凭据，不要提交到 Git。

### 3. 构建并启动服务

```bash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps
```

首次启动会构建应用和前端镜像，并执行 `deploy/postgres/init/001_init.sql` 初始化 PostgreSQL。

后端镜像构建时，Compose 会把 `deploy/.env` 中的 `UV_DEFAULT_INDEX` 作为 build arg 传给 `Dockerfile`。`Dockerfile` 会先导出 `uv.lock` 中的锁定依赖，再通过指定 PyPI 镜像安装，因此 `uv.lock` 中固定的官方地址不会影响镜像源切换。

如果构建时卡在拉取 `ghcr.io` 等基础镜像，需要给 Docker daemon 配置代理；如果只是 Python 依赖下载慢，修改 `UV_DEFAULT_INDEX` 即可。

### 4. 初始化账号与知识库

全新数据卷启动后，需要执行种子账号和首次入库：

```bash
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/seed_auth.py --password "替换为演示密码"

docker compose -f deploy/docker-compose.yml exec app \
  python scripts/ingest.py --data-dir data
```

`seed_auth.py` 创建演示租户账号和平台管理员账号；`ingest.py` 将 `data/` 下的文档和图片写入 PostgreSQL 与 Milvus。不执行入库时知识库为空。首次入库会调用 Embedding 服务和 OSS（如启用），耗时取决于网络和文档数量。

### 5. 验证服务

```bash
curl -s http://localhost:8080/health
curl -I -s http://localhost:8081
docker compose -f deploy/docker-compose.yml logs --tail=100 app
```

浏览器访问：

- 前端：`http://<服务器地址>:8081`
- 后端健康检查：`http://<服务器地址>:8080/health`
- Attu：`http://<服务器地址>:8000`，Milvus 地址填写 `milvus:19530`

## 常用维护命令

查看日志：

```bash
docker compose -f deploy/docker-compose.yml logs --tail=200 app
docker compose -f deploy/docker-compose.yml logs --tail=200 milvus
```

更新代码并重新构建：

```bash
git pull
docker compose -f deploy/docker-compose.yml up -d --build
```

停止服务：

```bash
docker compose -f deploy/docker-compose.yml down
```

`down` 不会删除数据卷；`down -v` 会删除 PostgreSQL、Milvus 等数据，仅在确认数据可重建时使用。重建后需要重新执行种子账号和知识库入库。

## 常见问题

- **Milvus 启动失败，提示 `9091: address already in use`**：检查 `deploy/milvus/user.yaml` 是否覆盖了 `proxy.http` 端口，删除该覆盖配置后执行 `docker compose -f deploy/docker-compose.yml restart milvus`。
- **OSS 上传返回 403 `AccessDenied`，提示 endpoint 不匹配**：将 `deploy/.env` 的 `OSS__ENDPOINT` 改为 Bucket 实际所在地域，例如北京地域使用 `https://oss-cn-beijing.aliyuncs.com`。
- **应用日志提示 PostgreSQL `authentication failed`**：通常是已有 PostgreSQL 数据卷保留了旧密码，而新的 `deploy/.env` 使用了新密码。同步数据库密码，或在确认数据可重建后执行 `docker compose -f deploy/docker-compose.yml down -v`，再重新启动并初始化。
- **Python 依赖下载很慢**：检查 `deploy/.env` 中的 `UV_DEFAULT_INDEX`，国内部署推荐 `https://mirrors.aliyun.com/pypi/simple/`；修改后重新执行 `docker compose -f deploy/docker-compose.yml up -d --build`。
- **基础镜像拉取失败或很慢**：给 Docker daemon 配置可用代理；基础镜像拉取和 PyPI 依赖下载使用不同代理链路。
- **数据库结构与当前版本不一致**：`deploy/postgres/init/001_init.sql` 只在 PostgreSQL 数据卷为空时自动执行；已有数据卷升级前先备份数据，并按最新初始化脚本同步缺失的字段和约束。
- **安全提示**：不要将真实密码、API Key 写入仓库；如开放到公网，限制 PostgreSQL 5432 和 Milvus 19530 端口的访问来源。
