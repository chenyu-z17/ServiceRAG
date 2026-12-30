---
sop_id: sop-a-team-invite
title: 成员邀请链接失效或成员看不到知识库
tenant_id: tenant-a
acl_groups:
- agent
- admin
edition: cloud
topic: workspace
severity: medium
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-cloud-workspace-team-members-management
source_docs:
- doc_id: dify-cloud-workspace-team-members-management
  title: 管理成员
  source_url: https://docs.dify.ai/zh/cloud/use-dify/workspace/team-members-management
---

# 成员邀请链接失效或成员看不到知识库

> 内部 SOP · sop-a-team-invite · 租户 `tenant-a` · 形态 `cloud` · 可见角色 `agent, admin`

## 适用症状

- 受邀成员点击邀请链接提示失效，或成员列表中一直显示“已邀请”
- 成员已加入工作空间，但看不到某个知识库

## 排查与处理步骤

1. 确认邀请链接是否超过 72 小时；过期邀请会从列表中消失，需由所有者或管理员重新邀请。
2. 在 **设置 > 成员** 中打开受邀者的 **…** 菜单，选择 **重新发送邀请** 或 **撤回邀请**；只有最新链接有效。
3. 核对角色：所有者、管理员、编辑者、普通成员；普通成员仅可使用已发布应用；所有者/管理员/编辑者可创建知识库。
4. 注意：谁能查看和使用某个已有知识库由该知识库自身的权限设置决定，不能只看工作空间角色；让知识库创建者或管理员检查知识库权限。
5. 角色变更和移除成员会作用于其个人访问令牌，从令牌下次使用时生效；移除成员后其创建的应用和知识库仍保留在工作空间。
6. 若团队人数达到上限：Sandbox 1 人、Professional 3 人、Team 50 人；需要更多成员时升级套餐。

## 升级条件

成员已加入、角色正确、知识库权限也正确但仍无法访问，转管理员核对工作空间与知识库权限配置。

## 依据文档

- [管理成员](https://docs.dify.ai/zh/cloud/use-dify/workspace/team-members-management)（`dify-cloud-workspace-team-members-management`）
