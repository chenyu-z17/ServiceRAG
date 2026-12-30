---
sop_id: sop-c-reset-encrypt-key
title: 加密密钥文件未找到：重置密钥对的不可逆操作
tenant_id: tenant-c
acl_groups:
- admin
edition: self-host
topic: troubleshooting
severity: critical
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-deploy-troubleshooting-common-issues
source_docs:
- doc_id: dify-self-host-deploy-troubleshooting-common-issues
  title: 常见问题
  source_url: https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues
---

# 加密密钥文件未找到：重置密钥对的不可逆操作

> 内部 SOP · sop-c-reset-encrypt-key · 租户 `tenant-c` · 形态 `self-host` · 可见角色 `admin`

## 适用症状

- 报错 `FileNotFoundError: File not found`，堆栈指向 `api/libs/rsa.py` 的 `decrypt`
- 更改部署方式或删除 `api/storage/privkeys` 后，模型凭据无法解密

## 排查与处理步骤

1. 确认是加密密钥对丢失；该操作**不可逆**，执行前先备份数据库并通知管理员。
2. Docker Compose：执行 `docker exec -it docker-api-1 flask reset-encrypt-key-pair`。
3. 源代码部署：进入 `api` 目录执行 `flask reset-encrypt-key-pair`。
4. 执行后所有工作区的 LLM 凭据和工具凭据（内置、自定义、MCP 工具）会被清除，需要重新录入；提前准备凭据清单。
5. 重置后检查模型供应商、工具、MCP 集成是否恢复，并做一次应用运行验证。
6. 提醒：只允许管理员执行，不在公开频道粘贴命令输出或凭据。

## 升级条件

客户无法接受凭据全部重置时，先暂停并让管理员评估从备份恢复密钥/数据库的方案。

## 租户内部信息（仅限授权角色）

tenant-c 租户内部：重置加密密钥需由 `tenant-c-admin` 在变更窗口提交 `SEC-KEY-RESET` 审批；坐席只能协助准备凭据清单，不能执行命令。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
