---
sop_id: sop-c-index-mode-choice
title: 高质量与经济索引怎么选：切换限制与存储影响
tenant_id: tenant-c
acl_groups:
- agent
- admin
edition: both
topic: knowledge_base
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-create-knowledge-setting-indexing-methods
- dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text
- dify-cloud-knowledge-knowledge-storage-limit
source_docs:
- doc_id: dify-cloud-knowledge-create-knowledge-setting-indexing-methods
  title: 指定索引方式与检索设置
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods
- doc_id: dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text
  title: 指定分段设置
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text
- doc_id: dify-cloud-knowledge-knowledge-storage-limit
  title: 知识库存储与文档配额
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/knowledge-storage-limit
---

# 高质量与经济索引怎么选：切换限制与存储影响

> 内部 SOP · sop-c-index-mode-choice · 租户 `tenant-c` · 形态 `both` · 可见角色 `agent, admin`

## 适用症状

- 客户想从高质量索引切到经济索引节省成本，但界面无法切换
- 不确定经济索引、高质量索引和父子模式是否兼容

## 排查与处理步骤

1. 高质量索引：使用嵌入模型把分段转为向量，支持向量检索、全文检索、混合检索；向量计入知识库数据存储空间。
2. 经济索引：每个区块用 10 个关键词和倒排索引，准确度较低但不需要 Token；不计入知识库数据存储空间。
3. 切换方向：高质量索引创建后不能切换为经济索引；经济索引可以在知识库设置中升级为高质量索引。
4. 父子模式只支持高质量索引；通用模式可配合高质量或经济索引。
5. 如果客户因存储空间不足想换经济索引：只有尚未创建的知识库可选经济索引；已有高质量知识库只能释放空间或升级套餐。
6. 给客户的建议：术语表/简单 FAQ 可评估经济索引；技术手册、上下文密集型文档用高质量+父子模式，但先计算存储配额。

## 升级条件

客户的历史知识库已选高质量且必须降级，转管理员评估重建知识库/迁移方案，不要承诺可直接切换。

## 依据文档

- [指定索引方式与检索设置](https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods)（`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`）
- [指定分段设置](https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text)（`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`）
- [知识库存储与文档配额](https://docs.dify.ai/zh/cloud/use-dify/knowledge/knowledge-storage-limit)（`dify-cloud-knowledge-knowledge-storage-limit`）
