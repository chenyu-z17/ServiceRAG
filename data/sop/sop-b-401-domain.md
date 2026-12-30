---
sop_id: sop-b-401-domain
title: 修改域名后登录 401：检查公开 URL、CORS 与 APP_WEB_URL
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
- dify-self-host-deploy-troubleshooting-common-issues
source_docs:
- doc_id: dify-self-host-deploy-troubleshooting-common-issues
  title: 常见问题
  source_url: https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues
---

# 修改域名后登录 401：检查公开 URL、CORS 与 APP_WEB_URL

> 内部 SOP · sop-b-401-domain · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 更换域名或反向代理后，用户登录后立即出现 401
- 控制台或 Web API 跨域失败，应用访问地址仍指向旧域名

## 排查与处理步骤

1. 检查公开 URL 是否与新域名一致（通用变量中的公开 URL 配置）；域名变化后旧 URL 不能再继续使用。
2. 检查 CORS 配置：`CONSOLE_CORS_ALLOW_ORIGINS` 和 `WEB_API_CORS_ALLOW_ORIGINS` 包含新域名。
3. 检查 `APP_WEB_URL` 是否设置为新的公开基础 URL，避免应用访问域名仍指向旧地址。
4. 在 `dify/docker` 中沿用现有 Compose 项目与选项（`-p`、`-f`、`--env-file`、profile 等），先执行 `docker compose config --quiet` 校验，再执行 `docker compose up -d` 应用修改。
5. 让用户清除旧站点缓存/重新登录后复测；若仍 401，继续检查代理转发头与 HTTPS 配置。

## 升级条件

URL、CORS 均正确仍 401，转部署负责人检查反向代理、证书与认证日志。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
