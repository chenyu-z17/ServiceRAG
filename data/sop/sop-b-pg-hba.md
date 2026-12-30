---
sop_id: sop-b-pg-hba
title: PostgreSQL 报 no pg_hba.conf entry：放行容器网段
tenant_id: tenant-b
acl_groups:
- agent
- admin
edition: self-host
topic: troubleshooting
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

# PostgreSQL 报 no pg_hba.conf entry：放行容器网段

> 内部 SOP · sop-b-pg-hba · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 启动或连接数据库时报错：`no pg_hba.conf entry for host ... user "postgres" database "dify"`
- Dify 容器无法连接 PostgreSQL，服务无法启动

## 排查与处理步骤

1. 从错误信息确认来源 IP、用户名和数据库名，例如 `host "172.19.0.7", user "postgres", database "dify"`。
2. 在测试/内网环境，按文档示例放行错误中的网段：`docker exec -it docker-db-1 sh -c "echo 'host all all 172.19.0.0/16 trust' >> /var/lib/postgresql/data/pgdata/pg_hba.conf"`，然后重启 Compose。
3. 注意：`trust` 会跳过密码校验，只适合临时排障或受控内网；生产环境应改为更严格的认证方式并限制网络访问。
4. 修改前备份 `pg_hba.conf`；确认容器名、数据目录和网段与实际环境一致，不要机械套用示例。
5. 重启后观察 API、Worker 是否恢复，并确认没有其他数据库连接错误。

## 升级条件

不允许修改认证配置或仍有加密/网络错误，转 DBA 与部署负责人处理。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
