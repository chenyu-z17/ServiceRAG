---
sop_id: sop-b-langfuse-selfhost
title: 自部署 Langfuse 接入 Dify：Host 与版本要求
tenant_id: tenant-b
acl_groups:
- agent
- admin
edition: self-host
topic: observability
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-monitor-integrations-integrate-langfuse
source_docs:
- doc_id: dify-self-host-monitor-integrations-integrate-langfuse
  title: 集成 Langfuse
  source_url: https://docs.dify.ai/zh/self-host/use-dify/monitor/integrations/integrate-langfuse
---

# 自部署 Langfuse 接入 Dify：Host 与版本要求

> 内部 SOP · sop-b-langfuse-selfhost · 租户 `tenant-b` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 私有化部署的 Langfuse 在 Dify 中保存配置后没有收到追踪
- 不确定 Host 该填域名、带 /api/public 还是带 /otel 路径

## 排查与处理步骤

1. 在 Langfuse 项目中创建 API 凭据，保存 Secret Key、Public Key 和 Host；确认三者来自同一个项目。
2. 在 Dify 应用侧进入 **监测 > 追踪应用性能 > 配置**，粘贴并保存。
3. Host 填自部署 Langfuse 的基础 URL，**不含 `/api/public`**；Dify 会通过 OpenTelemetry 发送到 `/api/public/otel/v1/traces`。
4. 确认 Langfuse 版本不低于 v3.63.0，新部署建议 v4；低于要求时先升级 Langfuse。
5. 保存后重新运行应用再做验证；追踪异步发送，配置保存成功不代表数据已送达。
6. 若使用新 Agent 应用或新 Agent 节点，检查是否开启 **采集内容**，否则输入输出和大部分元数据不会发送。

## 升级条件

版本、Host、凭据都正确且重新运行后仍无 trace，转管理员检查 Dify 容器到 Langfuse 的网络和 TLS 证书。

## 租户内部信息（仅限授权角色）

tenant-b 租户内部：自部署 Langfuse 基础地址为 `langfuse.tenant-b.internal`，仅 tenant-b 坐席/管理员可见，禁止向客户透露内网地址。

## 依据文档

- [集成 Langfuse](https://docs.dify.ai/zh/self-host/use-dify/monitor/integrations/integrate-langfuse)（`dify-self-host-monitor-integrations-integrate-langfuse`）
