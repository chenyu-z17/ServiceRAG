---
sop_id: sop-a-retrieval-quality
title: 知识库召回效果差：先做召回测试，再调分段和检索设置
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: retrieval
severity: high
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text
- dify-cloud-knowledge-create-knowledge-setting-indexing-methods
- dify-cloud-knowledge-test-retrieval
source_docs:
- doc_id: dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text
  title: 指定分段设置
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text
- doc_id: dify-cloud-knowledge-create-knowledge-setting-indexing-methods
  title: 指定索引方式与检索设置
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods
- doc_id: dify-cloud-knowledge-test-retrieval
  title: 测试检索
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/test-retrieval
---

# 知识库召回效果差：先做召回测试，再调分段和检索设置

> 内部 SOP · sop-a-retrieval-quality · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 应用回答不引用知识库，或找不到文档中明确写过的段落
- Top K 返回的内容与问题无关，或同一问题在不同时间召回差异大

## 排查与处理步骤

1. 在知识库左侧点击 **召回测试**，用真实用户问题测试，确认目标文档/分段是否出现在结果中。
2. 若目标分段是长文档的一部分：检查分段分隔符、最大长度和重叠；父子模式只支持高质量索引，父分段选“全文”时仅处理前 10,000 个 token，长文档优先用“段落”父分段。
3. 检查索引与检索方式：高质量索引支持向量检索、全文检索、混合检索；经济索引只有倒排索引，准确度较低但不需要 Token。
4. 检查 Top K、Score 阈值和 Rerank 模型；按文档说明，Top K 和 Score 在 Rerank 阶段生效，未启用 Rerank 时不要只调这两个值。
5. 在召回测试中调整的设置仅在当前测试会话临时生效；确认效果后，要回到知识库检索设置中保存配置。
6. 确认文档没有被禁用、归档或索引失败；如果召回测试命中但应用不命中，继续检查应用侧的召回模式、关联知识库和元数据筛选。

## 升级条件

如果文档正常、召回测试命中、应用侧仍无结果，转技术支持排查应用编排或查询改写。

## 租户内部信息（仅限授权角色）

tenant-a 租户内部：召回评估使用 `tenant-a-eval-v2` 问题集，最终阈值由 `KB-OWNER` 维护，坐席不得自行承诺调参结果。

## 依据文档

- [指定分段设置](https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text)（`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`）
- [指定索引方式与检索设置](https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods)（`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`）
- [测试检索](https://docs.dify.ai/zh/cloud/use-dify/knowledge/test-retrieval)（`dify-cloud-knowledge-test-retrieval`）
