---
sop_id: sop-c-test-retrieval-temp
title: 召回测试调参只临时生效，日志能看到哪些检索
tenant_id: tenant-c
acl_groups:
- agent
- admin
edition: both
topic: evaluation
severity: low
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-knowledge-test-retrieval
- dify-self-host-knowledge-test-retrieval
source_docs:
- doc_id: dify-cloud-knowledge-test-retrieval
  title: 测试检索
  source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/test-retrieval
- doc_id: dify-self-host-knowledge-test-retrieval
  title: 测试检索
  source_url: https://docs.dify.ai/zh/self-host/use-dify/knowledge/test-retrieval
---

# 召回测试调参只临时生效，日志能看到哪些检索

> 内部 SOP · sop-c-test-retrieval-temp · 租户 `tenant-c` · 形态 `both` · 可见角色 `agent, admin`

## 适用症状

- 在召回测试里调好的检索设置，发布后应用效果又变差
- 需要确认测试检索和生产环境是否共用同一套接口/记录

## 排查与处理步骤

1. 在知识库左侧点击 **召回测试** 图标，用真实问题模拟检索。
2. 在召回测试中调整的检索设置只在当前测试会话临时生效；验证有效后，必须回到知识库检索设置中保存。
3. 查看 **记录** 板块：召回测试的检索，以及任何关联应用在测试或生产环境发起的检索，都会记录。
4. 召回测试与常规检索共用同一个 API 接口；排查时可以用记录对比测试与线上差异。
5. 如果测试命中、应用不命中，检查应用侧的召回模式、关联知识库、元数据筛选和 Rerank，而不是反复改分段。

## 升级条件

测试与线上使用相同设置但结果持续不一致，附上测试问题、召回记录和应用配置转技术支持。

## 依据文档

- [测试检索](https://docs.dify.ai/zh/cloud/use-dify/knowledge/test-retrieval)（`dify-cloud-knowledge-test-retrieval`）
- [测试检索](https://docs.dify.ai/zh/self-host/use-dify/knowledge/test-retrieval)（`dify-self-host-knowledge-test-retrieval`）
