---
sop_id: sop-a-langfuse-no-traces
title: Langfuse 保存配置后看不到追踪记录
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: observability
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-monitor-integrations-integrate-langfuse
source_docs:
- doc_id: dify-cloud-monitor-integrations-integrate-langfuse
  title: 集成 Langfuse
  source_url: https://docs.dify.ai/zh/cloud/use-dify/monitor/integrations/integrate-langfuse
---

# Langfuse 保存配置后看不到追踪记录

> 内部 SOP · sop-a-langfuse-no-traces · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 在 Dify 应用监测页保存了 Langfuse 公钥、密钥和 Host，但 Langfuse 没有新 trace
- 能收到 trace，但输入输出、元数据或 Agent 内部过程缺失

## 排查与处理步骤

1. 确认 **Host** 是 Langfuse 项目所在区域或自部署实例的基础 URL，**不要包含 `/api/public`**；Dify 通过 OpenTelemetry 发送到 `/api/public/otel/v1/traces`。
2. 确认 Langfuse 版本：自部署实例需 v3.63.0 或更高，新部署建议 v4。
3. 保存配置后重新运行应用；追踪数据异步发送，仅保存配置不能证明数据已送达。
4. 新 Agent 应用和包含新 Agent 节点的工作流默认关闭 **采集内容**，工作流输入输出和大部分元数据会被移除，错误文本也会脱敏；需要排查内容时再开启。
5. 旧版 Agent 应用和使用经典 Agent 节点的工作流使用常规追踪；确认客户使用的是哪一种应用形态。
6. 若仍无数据，让管理员检查 Dify 到 Langfuse 的网络连通性、公钥/密钥是否属于同一项目。

## 升级条件

确认 Host、版本、重新运行后仍无 trace，转管理员检查网络出口和 Langfuse 服务端日志。

## 依据文档

- [集成 Langfuse](https://docs.dify.ai/zh/cloud/use-dify/monitor/integrations/integrate-langfuse)（`dify-cloud-monitor-integrations-integrate-langfuse`）
