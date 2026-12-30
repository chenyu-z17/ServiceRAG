# ServiceRAG 部署说明

本文只说明通过 Docker Compose 启动 ServiceRAG 的最小部署流程。部署需要完整仓库目录，至少包含 `app/`、`scripts/`、`data/`、`frontend/`、根目录 `Dockerfile` 和 `deploy/`。

## 环境要求

- Docker 与 Docker Compose v2
- 服务器可访问 LLM、Embedding 和 Rerank 模型 API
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
```

编辑 `deploy/.env`：

- 修改 `POSTGRES_PASSWORD`、`MINIO_ROOT_PASSWORD`
- 填写 `AUTH__JWT_SECRET`，使用至少 32 位随机字符串
- 填写 LLM、Embedding、Rerank 的模型名称、地址和 API Key
- 本地部署默认使用 `STORAGE__BACKEND=local`；使用 OSS 时改为 `oss` 并填写 `OSS__*` 配置
- 不要将数据库或 Milvus 地址填写为 `localhost`，Compose 会自动使用容器内部地址

编辑 `deploy/milvus/user.yaml`，填写 `credential.siliconflow.apikey`，并确保文件对容器可读：

```bash
chmod 644 deploy/milvus/user.yaml
```

`deploy/.env` 和 `deploy/milvus/user.yaml` 包含凭据，不要提交到 Git。

### 3. 启动服务

```bash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps
```

首次启动会构建应用和前端镜像，并执行 `deploy/postgres/init/001_init.sql` 初始化 PostgreSQL。

### 4. 初始化账号与知识库

全新数据卷启动后，需要执行种子账号和首次入库：

```bash
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/seed_auth.py --password "替换为演示密码"

docker compose -f deploy/docker-compose.yml exec app \
  python scripts/ingest.py --data-dir data
```

`seed_auth.py` 创建演示租户账号和平台管理员账号；`ingest.py` 将 `data/` 下的文档和图片写入 PostgreSQL 与 Milvus。不执行入库时知识库为空。

### 5. 验证服务

```bash
curl -s http://localhost:8080/health
curl -I -s http://localhost:8081
docker compose -f deploy/docker-compose.yml logs --tail=100 app
```

浏览器访问：

- 前端：`http://<服务器地址>:8081`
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

`down` 不会删除数据卷；`down -v` 会删除 PostgreSQL、Milvus 等数据，仅在确认可以重建时使用。

## 注意事项

- `deploy/postgres/init/001_init.sql` 只在 PostgreSQL 数据卷为空时自动执行；已有数据卷升级前先备份数据，并按最新初始化脚本同步缺失的字段和约束。
- 修改 `deploy/milvus/user.yaml` 后执行 `docker compose -f deploy/docker-compose.yml restart milvus` 生效。
- 不要将真实密码、API Key 写入仓库；如开放到公网，限制 PostgreSQL 5432 和 Milvus 19530 端口的访问来源。
