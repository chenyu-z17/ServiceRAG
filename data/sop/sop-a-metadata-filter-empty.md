---
sop_id: sop-a-metadata-filter-empty
title: 元数据筛选没有结果：检查字段、条件和多知识库共有字段
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: retrieval
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-metadata
- dify-cloud-knowledge-integrate-knowledge-within-application
source_docs:
- doc_id: dify-cloud-knowledge-metadata
  title: 管理文档元数据
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/metadata
- doc_id: dify-cloud-knowledge-integrate-knowledge-within-application
  title: 在应用内集成知识库
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/integrate-knowledge-within-application
---

# 元数据筛选没有结果：检查字段、条件和多知识库共有字段

> 内部 SOP · sop-a-metadata-filter-empty · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 知识检索节点启用了元数据筛选后，返回为空或明显少于预期
- 更换筛选条件后好一些，但不确定是字段没值还是条件写错

## 排查与处理步骤

1. 确认知识检索节点的筛选模式：禁用、自动或手动；自动模式还需要选择用于执行检索任务的大模型。
2. 同时选择多个知识库时，筛选字段下拉只显示这些知识库共有的元数据字段；私有字段可能导致无法配置或筛选不到。
3. 核对运算符：字符串 `is` 是完全匹配，`contains` 才是包含；`is empty`/`is not empty` 用于空值判断；数字和时间按对应类型比较。
4. 核对文档是否真的设置了该元数据值；可在知识库管理界面使用批量编辑为文档补充元数据。
5. 检查字段管理规则：字段名只能包含小写字母、数字和下划线；创建后不能修改值类型；删除字段会把所有文档里的该字段值一并删除；内置字段默认禁用且生成后不可修改。
6. 临时禁用元数据筛选再测试；如果禁用后能检索到，说明问题在筛选条件或文档元数据，而不是分段或索引。

## 升级条件

字段、值、运算符都正确且单知识库能命中、多知识库仍为空，转技术支持的排查组合召回逻辑。

## 依据文档

- [管理文档元数据](https://docs.dify.ai/zh/cloud/use-dify/knowledge/metadata)（`dify-cloud-knowledge-metadata`）
- [在应用内集成知识库](https://docs.dify.ai/zh/cloud/use-dify/knowledge/integrate-knowledge-within-application)（`dify-cloud-knowledge-integrate-knowledge-within-application`）
