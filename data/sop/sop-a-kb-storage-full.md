---
sop_id: sop-a-kb-storage-full
title: 知识库新增文档失败：文档配额或存储空间已满
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: knowledge_base
severity: high
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-knowledge-storage-limit
source_docs:
- doc_id: dify-cloud-knowledge-knowledge-storage-limit
  title: 知识库存储与文档配额
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/knowledge-storage-limit
---

# 知识库新增文档失败：文档配额或存储空间已满

> 内部 SOP · sop-a-kb-storage-full · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 上传或导入文档失败，文档列表出现“错误”状态
- 存储空间达到套餐上限后，无法新增文档或编辑分段

## 排查与处理步骤

1. 进入 **设置 > 账单**，分别查看 **知识库文档数** 和 **知识库数据存储空间**；文档配额统计所有文档，已禁用、已归档和处理失败的文档也计入。
2. 确认限制类型：存储空间按索引后的分段文本和向量计算，不是原始文件大小；经典知识库的高质量索引计存储，经济索引不计入存储空间。
3. 若是文档配额或存储空间已满：删除不再需要的文档或知识库；Agent 知识库删除在后台进行，空间可能几分钟后才释放。
4. 确认账单页用量已低于上限后，再重试失败文档；如仍不够，升级套餐。
5. 临时调大分段长度可能减少分段数量，但会让每次检索返回的段落更长、更不精确，不建议作为长期方案。
6. 若因降级或订阅到期导致超限：数据会保留、检索仍可用，但在用量降回上限内或重新升级前无法新增内容。

## 升级条件

如果删除文档超过 10 分钟空间仍未释放，或升级套餐后仍无法重试，转管理员核对工作空间用量。

## 租户内部信息（仅限授权角色）

tenant-a 租户内部：知识库配额释放需由 tenant-a 管理员在内部工单系统提交 `KB-QUOTA` 审批，审批角色为 `tenant-a-admin`；客户角色不可见此流程。

## 依据文档

- [知识库存储与文档配额](https://docs.dify.ai/zh/cloud/use-dify/knowledge/knowledge-storage-limit)（`dify-cloud-knowledge-knowledge-storage-limit`）
