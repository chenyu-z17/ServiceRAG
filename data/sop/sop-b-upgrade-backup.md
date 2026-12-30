---
sop_id: sop-b-upgrade-backup
title: 升级前备份与升级检查清单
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

# 升级前备份与升级检查清单

> 内部 SOP · sop-b-upgrade-backup · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 计划从旧版本升级到新的 Dify release
- 担心升级后数据卷、.env 或本地修改丢失

## 排查与处理步骤

1. 先阅读目标版本的升级说明，确认破坏性变更和回退条件。
2. 在 `dify/docker` 执行 `docker compose stop`；如果无法停机，改用数据库自带转储工具备份。
3. 备份 `docker/.env`、本地服务 `.env`、自定义 Compose 文件、`docker/volumes/`，以及外部数据库和对象存储。
4. 如果部署包含 `local_sandbox`，额外备份它挂载到 `/home/dify` 和 `/workspace` 的命名卷；保存 `docker compose config` 输出用于升级后对比（其中含密钥，妥善保管）。
5. 有本地修改时先 `git stash`；在仓库根目录执行 `git fetch --tags origin`、`git checkout <version>`，再恢复本地修改并解决冲突。
6. 对比 `.env.example` 与现有 `.env`，更新必要配置但不要用模板直接覆盖；所有 compose 命令保持原有 `-p`、`-f`、`--env-file`、profile 和 `COMPOSE_PROJECT_NAME`，以保留命名卷。
7. 执行 `docker compose up -d`，检查容器状态、登录、知识库检索和一个工作流。

## 升级条件

升级后出现数据丢失迹象、数据库迁移失败或核心服务不可用，停止操作并按备份回退，转部署负责人。

## 依据文档

- [使用 Docker Compose 部署 Dify](https://docs.dify.ai/zh/self-host/deploy/quick-start/docker-compose)（`dify-self-host-deploy-quick-start-docker-compose`）
