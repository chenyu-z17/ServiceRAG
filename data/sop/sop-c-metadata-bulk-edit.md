---
sop_id: sop-c-metadata-bulk-edit
title: 元数据字段规则与批量编辑注意点
tenant_id: tenant-c
acl_groups:
- agent
- admin
edition: both
topic: retrieval
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-metadata
source_docs:
- doc_id: dify-cloud-knowledge-metadata
  title: 管理文档元数据
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/metadata
---

# 元数据字段规则与批量编辑注意点

> 内部 SOP · sop-c-metadata-bulk-edit · 租户 `tenant-c` · 形态 `both` · 可见角色 `agent, admin`

## 适用症状

- 需要给一批文档批量补元数据，或不确定删除字段会影响哪些文档
- 字段名/值类型报错，或修改字段后文档元数据丢失

## 排查与处理步骤

1. 字段名只支持小写字母、数字和下划线，不能包含空格和大写字母；值类型支持字符串、数字、时间。
2. 字段创建后只能修改名称，不能修改值类型；需要换类型时应新建字段并迁移值。
3. 在知识库管理界面删除字段属于全局操作：字段及所有文档中的字段值都会消失；在批量编辑弹窗或文档详情中删除，只影响选中的/当前文档，字段本身保留。
4. 批量编辑：勾选文档 → 点击底部操作栏的“元数据” → 添加字段/填写值 → 保存；时间类型使用日期选择器。
5. 内置元数据默认禁用，启用后由系统自动生成，生成后字段和值不可修改。
6. 批量修改后回到召回测试/应用验证筛选结果，避免字段有值但条件写错。

## 升级条件

批量编辑后元数据大面积丢失或筛选异常，暂停后续编辑，导出受影响的文档清单转管理员核对。

## 依据文档

- [管理文档元数据](https://docs.dify.ai/zh/cloud/use-dify/knowledge/metadata)（`dify-cloud-knowledge-metadata`）
