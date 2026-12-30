---
sop_id: sop-b-reset-admin-password
title: 重置自部署管理员密码
tenant_id: tenant-b
acl_groups:
- agent
- admin
edition: self-host
topic: troubleshooting
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-deploy-troubleshooting-common-issues
source_docs:
- doc_id: dify-self-host-deploy-troubleshooting-common-issues
  title: 常见问题
  source_url: https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues
---

# 重置自部署管理员密码

> 内部 SOP · sop-b-reset-admin-password · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 管理员忘记密码，无法登录控制台
- 密码重置邮件未配置或收不到

## 排查与处理步骤

1. 确认客户是 Docker Compose 部署还是源代码部署，并确认操作人有管理员权限。
2. Docker Compose 部署：在服务器执行 `docker exec -it docker-api-1 flask reset-password`。
3. 源代码部署：进入 `api` 目录执行 `flask reset-password`。
4. 按提示输入账户邮箱和新密码；完成后让用户用新密码登录，并确认旧会话是否需要退出。
5. 如果同时收不到密码重置邮件：检查 `.env` 的 SMTP 配置并重启服务，同时让用户检查垃圾邮件目录。
6. 提醒客户不要在聊天中发送明文密码；必要时重置后立即修改为强密码。

## 升级条件

命令提示找不到账户或容器名不一致，先让部署负责人确认容器/环境，不要反复尝试导致锁号。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
