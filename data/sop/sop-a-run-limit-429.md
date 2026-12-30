---
sop_id: sop-a-run-limit-429
title: 应用无法运行或 API 返回 429：区分月度运行次数与每分钟请求数
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: workspace
severity: high
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-workspace-app-run-limits
source_docs:
- doc_id: dify-cloud-workspace-app-run-limits
  title: 应用运行限额
  source_url: https://docs.dify.ai/zh/cloud/use-dify/workspace/app-run-limits
---

# 应用无法运行或 API 返回 429：区分月度运行次数与每分钟请求数

> 内部 SOP · sop-a-run-limit-429 · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 应用突然无法启动运行，或 API 返回 429
- 当月运行次数看起来还有剩余，但短时间内连续失败

## 排查与处理步骤

1. 进入 **设置 > 账单** 查看 **应用运行次数**；月度限额在每月 1 日 00:00（UTC）重置，另有每分钟请求数限制。
2. 核对哪些运行计入：Web 应用、服务 API、MCP、通过 Dify CLI 运行已发布应用、已发布应用、Agents、工作室测试运行都计入；对话类应用每条消息算一次，工作流一次运行只算一次。
3. 提醒客户：请求一到达就计入，失败和中途停止的运行也算；即使使用自己的模型 API Key，运行仍计入。触发器运行、单独测试节点、CLI 运行未发布草稿、管理会话/上传文件/操作知识库等 API 不计入。
4. 区分错误：API 调用方收到的 429 在两种限额下错误码不同，按“处理错误与速率限制”文档判断是月度耗尽还是每分钟超限。
5. 月度耗尽：等待下月 1 日（UTC）重置或升级套餐；每分钟超限：把请求分散开，等待较早请求移出过去 60 秒，或升级套餐。
6. 已在进行的运行会正常完成，不需要强制重启；必要时让客户把批量任务错峰。

## 升级条件

确认账单页和 429 错误码后仍无法判断，转管理员核对工作空间套餐与调用日志。

## 依据文档

- [应用运行限额](https://docs.dify.ai/zh/cloud/use-dify/workspace/app-run-limits)（`dify-cloud-workspace-app-run-limits`）
