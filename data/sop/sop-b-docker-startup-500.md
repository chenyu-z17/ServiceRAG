---
sop_id: sop-b-docker-startup-500
title: Docker Compose 部署后访问异常或服务未就绪
tenant_id: tenant-b
acl_groups:
- agent
- admin
edition: self-host
topic: deployment
severity: high
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-deploy-quick-start-docker-compose
source_docs:
- doc_id: dify-self-host-deploy-quick-start-docker-compose
  title: 使用 Docker Compose 部署 Dify
  source_url: https://docs.dify.ai/zh/self-host/deploy/quick-start/docker-compose
---

# Docker Compose 部署后访问异常或服务未就绪

> 内部 SOP · sop-b-docker-startup-500 · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 首次部署后浏览器访问 localhost 报错或一直无法打开 /install
- 部分容器没有进入 Up/healthy 状态

## 排查与处理步骤

1. 核对部署前准备：CPU 至少 2 核、内存至少 4 GiB；Docker Compose 2.35.0 或更高；Docker 守护进程正在运行。
2. 在 `dify/docker` 中从 `.env.example` 创建 `.env`；执行 `openssl rand -hex 32` 生成令牌，并设置 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN`。
3. 运行 `docker compose up -d` 后，用 `docker compose ps --all` 检查；持续运行的服务应为 `Up` 或 `healthy`，`init_permissions` 只运行一次并显示 `Exited (0)`。
4. 首次访问 `http://localhost/install` 创建管理员；默认 HTTP 端口为 80。若 80 被占用，在 `docker/.env` 设置 `EXPOSE_NGINX_PORT` 并在访问地址带端口；远程部署把 localhost 换成服务器 IP/域名。
5. 若仍是 500 或容器不断重启，收集 `docker compose ps --all`、失败容器日志和 `.env` 中最近改动，再继续排查。

## 升级条件

存在持续 unhealthy/restarting 的容器或数据库连接错误，转管理员/部署负责人并附上 compose 状态与日志。

## 依据文档

- [使用 Docker Compose 部署 Dify](https://docs.dify.ai/zh/self-host/deploy/quick-start/docker-compose)（`dify-self-host-deploy-quick-start-docker-compose`）
