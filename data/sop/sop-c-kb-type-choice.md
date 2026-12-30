---
sop_id: sop-c-kb-type-choice
title: Agent 知识库与经典知识库怎么选
tenant_id: tenant-c
acl_groups:
- agent
- admin
edition: cloud
topic: overview
severity: low
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-overview
source_docs:
- doc_id: dify-cloud-knowledge-overview
  title: 知识库
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/overview
---

# Agent 知识库与经典知识库怎么选

> 内部 SOP · sop-c-kb-type-choice · 租户 `tenant-c` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 客户不知道该新建 Agent 知识库还是经典知识库
- 客户提到需要更强检索、自动同步，或需要精细控制分段和知识流水线

## 排查与处理步骤

1. 先确认应用类型：Workflow、Chatflow 和新 Agent 两类知识库都能用；聊天助手、文本生成应用和旧版 Agent 应用只能使用经典知识库。
2. 需要快速接入、自动整理索引、自动同步网站/在线文档/云盘、内置质量检查和重复/冲突检查：优先考虑 Agent 知识库，新项目可从它开始。
3. 需要精细控制分段/索引、使用知识流水线、接入外部知识库，或上传更大文件：选择经典知识库；单文件超过 15MB 时，仅 Professional/Team 套餐在经典知识库中支持最大 50MB。
4. 升级关系：大多数经典知识库日后可升级为 Agent 知识库，但 Agent 知识库不能转换为经典知识库。
5. 帮客户用 2～3 个真实问题做小范围验证后再定；如果后续需要完全自定义处理流程，一开始就选经典知识库更安全。

## 升级条件

客户需求同时要求 Agent 知识库自动能力和不可替代的经典知识库能力，转解决方案负责人确认取舍。

## 依据文档

- [知识库](https://docs.dify.ai/zh/cloud/use-dify/knowledge/overview)（`dify-cloud-knowledge-overview`）
