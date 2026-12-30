---
sop_id: sop-b-upload-limit
title: 修改上传文件大小限制后不生效
tenant_id: tenant-b
acl_groups:
- agent
- admin
edition: self-host
topic: deployment
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-deploy-troubleshooting-common-issues
- dify-self-host-deploy-quick-start-docker-compose
source_docs:
- doc_id: dify-self-host-deploy-troubleshooting-common-issues
  title: 常见问题
  source_url: https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues
- doc_id: dify-self-host-deploy-quick-start-docker-compose
  title: 使用 Docker Compose 部署 Dify
  source_url: https://docs.dify.ai/zh/self-host/deploy/quick-start/docker-compose
---

# 修改上传文件大小限制后不生效

> 内部 SOP · sop-b-upload-limit · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 已经在 .env 中调大上传限制，但上传仍然失败
- Nginx 返回请求体过大或文件上传在网关层被拦截

## 排查与处理步骤

1. 同时检查 `UPLOAD_FILE_SIZE_LIMIT` 和 `NGINX_CLIENT_MAX_BODY_SIZE`，两者需要匹配，避免只改其中一个。
2. 在 `docker/.env` 或对应服务级覆盖文件中设置；以当前版本的优先级为准，先检查 `docker/.env` 是否覆盖了服务级配置。例如 Nginx 覆盖值可写在 `docker/envs/infrastructure/nginx.env` 的 `NGINX_CLIENT_MAX_BODY_SIZE=200M`。
3. 用 `docker compose config --quiet` 验证配置，再执行 `docker compose up -d` 重建受影响的容器；不要用 `docker compose restart`，它会沿用容器原有的环境变量。
4. 检查 Nginx 生效值：`docker compose exec -T nginx nginx -T 2>&1 | grep client_max_body_size`，应看到新值；如果还是旧值，继续检查其他覆盖文件。
5. 确认修改后重新测试上传，并观察 Nginx、API、Worker 日志是否有新的限制或超时错误。

## 升级条件

配置已生效但大文件仍失败，转部署负责人检查代理、存储和 API 超时配置。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
- [使用 Docker Compose 部署 Dify](https://docs.dify.ai/zh/self-host/deploy/quick-start/docker-compose)（`dify-self-host-deploy-quick-start-docker-compose`）
