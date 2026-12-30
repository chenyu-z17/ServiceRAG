---
sop_id: sop-c-invite-no-smtp
title: 自部署环境没有邮件服务时邀请成员
tenant_id: tenant-c
acl_groups:
- agent
- admin
edition: self-host
topic: workspace
severity: low
synthetic: true
created_at: '2026-12-25'
source_doc_ids:
- dify-self-host-deploy-troubleshooting-common-issues
- dify-cloud-workspace-team-members-management
source_docs:
- doc_id: dify-self-host-deploy-troubleshooting-common-issues
  title: 常见问题
  source_url: https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues
- doc_id: dify-cloud-workspace-team-members-management
  title: 管理成员
  source_url: https://docs.dify.ai/zh/cloud/use-dify/workspace/team-members-management
---

# 自部署环境没有邮件服务时邀请成员

> 内部 SOP · sop-c-invite-no-smtp · 租户 `tenant-c` · 形态 `self-host` · 可见角色 `agent, admin`

## 适用症状

- 客户私有化环境未配置 SMTP，邀请成员后对方收不到邮件
- 不知道邀请链接在哪里获取

## 排查与处理步骤

1. 在有邀请权限的账户中进入成员管理，按正常流程添加成员并选择角色。
2. 没有邮件服务时，邀请页面在发送后会显示一个链接；手动复制该链接并安全地转发给受邀成员。
3. 不要将链接发到公开群聊或工单评论中；链接有时效，过期后由管理员重新发送邀请。
4. 如果后续需要自动发邮件：在 `.env` 配置 SMTP，然后执行 `docker compose down` 和 `docker compose up -d`。
5. 受邀成员接受邀请后，让管理员在成员列表确认状态，并核对角色和知识库权限。

## 升级条件

成员接受邀请仍无法登录或看不到应用，转管理员检查工作空间成员状态与角色。

## 租户内部信息（仅限授权角色）

tenant-c 租户内部：邀请链接由 `it-onboarding` 队列转发，禁止粘贴到公开工单或群聊。

## 依据文档

- [常见问题](https://docs.dify.ai/zh/self-host/deploy/troubleshooting/common-issues)（`dify-self-host-deploy-troubleshooting-common-issues`）
- [管理成员](https://docs.dify.ai/zh/cloud/use-dify/workspace/team-members-management)（`dify-cloud-workspace-team-members-management`）
