---
ticket_id: DFY-ISSUE-27291
title: Knowledge created in versions prior to 1.9.1 is not usable after upgrading
  to 1.9.2
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/27291
topic: knowledge_base
status: closed
state_reason: completed
labels:
- 👻 feat:rag
created_at: '2025-10-22T13:41:56Z'
closed_at: '2025-12-16T06:01:14Z'
comments_total: 113
human_comments_total: 112
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-12-16T06:01:14Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Knowledge created in versions prior to 1.9.1 is not usable after upgrading to 1.9.2

> 脱敏历史工单 · `DFY-ISSUE-27291` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-27291` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/27291> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `completed` |
| labels | `👻 feat:rag` |
| created_at | `2025-10-22T13:41:56Z` |
| closed_at | `2025-12-16T06:01:14Z` |
| comments_total | 113 |
| human_comments_total | 112 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-12-16T06:01:14Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.9.2

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

1. Deploy fresh 1.9.1 (or older) of Dify with default VDB (Weaviate 1.19.0)
2. Create Knowledge and upload document
3. Ensure `Retreival Testing` works
4. Upgrade Dify to 1.9.2
5. Try `Retreival Testing` in the existing Knowledge

### ✔️ Expected Behavior

Retreival Testing works.

### ❌ Actual Behavior

> Query call with protocol GRPC search failed with message extract target vectors: class Vector_index_b7ff402a_fea1_44f5_bed3_c26f5e25a369_Node does not have named vector default configured. Available named vectors map[].

[图片]

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-12-16T06:01:14Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> We have updated the migration guidelines and tools needed in the latest document. Thank you all for your attention to this issue. If you have any questions, please feel free to contact us.
>
> Thanks again to everyone who offered suggestions.
>
> https://github.com/langgenius/dify-docs/pull/616

## 评论（展示 10 / 人工评论 112 / 全部 113，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-10-22T14:03:44Z`

@用户 @用户
Since upgrading Weaviate has been a long-standing issue, this enhancement was highly anticipated, and I’m really grateful for all your hard work.
On the other hand, I’m concerned that this might cause significant confusion.

I assume you tested whether “newly created knowledge” works, but did you also test in advance whether “existing knowledge” continues to work?

I’ve already reviewed [the documentation about migrating Weaviate](https://docs.dify.ai/en/development/migration/weaviate-v4-migration#manual-migration-if-automatic-fails). While there are appealing descriptions such as the following, unfortunately, in practice the **Automatic Migration** didn’t allow us to use knowledge created before the upgrade.

> Path A: Docker Compose Users (Recommended)
> If you’re using Dify’s standard Docker Compose setup, the Weaviate version is automatically updated when you upgrade Dify. No manual configuration is required.

> Data Migration for Legacy Versions
> Automatic Migration
> In most cases, Weaviate 1.27.0 will automatically migrate data from 1.19.0:

Therefore, users need to follow the **Manual Migration** steps, but even then there are issues:

- The `backup-filesystem` module isn’t loaded in Weaviate by default, so we can’t create a backup in the first place
- By default, `localhost:8080` isn’t exposed, so the suggested commands in docs don’t work as written. Also, `curl` is not available in Weaviate container.
- There’s no mention of the required `Authorization` header either

Here’s what I think should be done—what are your thoughts?

- Implement some automatic migration feature to migrate existing knowledges

Or,

- Clearly state that manual data migration for Weaviate is required when upgrading Dify
- The procedure should be: **(EDIT: This might not be entirely accurate. See [my follow-up comments](https://github.com/langgenius/dify/issues/27291#issuecomment-3432977028).)**
    - Add `ENABLE_MODULES` and `BACKUP_FILESYSTEM_PATH` configurations to the old version of Weaviate (so that backups are saved to a directory mounted via `volumes`)
    - Trigger the backup from the `worker` container (this is straightforward since `WEAVIATE_ENDPOINT` and `WEAVIATE_API_KEY` environment variables are available)
    - Upgrade Dify to 1.9.2
    - Add `ENABLE_MODULES` and `BACKUP_FILESYSTEM_PATH` configurations to the new version of Weaviate (so you can restore from the mounted backup directory)
    - Trigger the restore from the `worker` container

### 评论 2

- 作者角色：`community`
- 时间：`2025-10-22T15:19:53Z`

> - The procedure should be:
>     - Add `ENABLE_MODULES` and `BACKUP_FILESYSTEM_PATH` configurations to the old version of Weaviate (so that backups are saved to a directory mounted via `volumes`)
>     - Trigger the backup from the `worker` container (this is straightforward since `WEAVIATE_ENDPOINT` and `WEAVIATE_API_KEY` environment variables are available)
>     - Upgrade Dify to 1.9.2
>     - Add `ENABLE_MODULES` and `BACKUP_FILESYSTEM_PATH` configurations to the new version of Weaviate (so you can restore from the mounted backup directory)
>     - Trigger the restore from the `worker` container

Since this was just an idea I wrote before thoroughly testing it to follow **Manual Migration**, I actually tried it out, but the error wasn't resolved after all 🤔

I'm not a Weaviate expert, so I'm not sure about the details, but it might be related to changes in [`api/core/rag/datasource/vdb/weaviate/weaviate_vector.py`](https://github.com/langgenius/dify/pull/25447/files#diff-83a33e90f62245c6a6ffe3b5921ca189df99ddc48ae44f1ae096c7d88a856e47) ?

### 评论 3

- 作者角色：`community`
- 时间：`2025-12-09T15:31:31Z`

Any update ?

### 评论 4

- 作者角色：`community`
- 时间：`2025-12-09T15:35:49Z`

@用户 bro，When will the official migration script be released? This is so frustrating...

### 评论 5

- 作者角色：`community`
- 时间：`2025-12-09T15:45:04Z`

Here’s the current situation:

- **The official migration guide has been updated with the latest procedure using the migration script.**
  - Here’s the page: https://docs.dify.ai/en/self-host/troubleshooting/weaviate-v4-migration
  - ~~However, the guide doesn’t mention how to obtain the migration script, so no one can actually follow these steps.~~
    **_UPDATE: [The official migrate script](https://github.com/langgenius/dify-docs/blob/main/assets/migrate_weaviate_collections.py) has been released._**
  - ~~There might be a bug in the official script where some data gets dropped when there are too many chunks. See [my comment above](https://github.com/langgenius/dify/issues/27291#issuecomment-3612652591).~~
    **_UPDATE: The all fixes made in my Gist had been backported to [the official migrate script](https://github.com/langgenius/dify-docs/blob/main/assets/migrate_weaviate_collections.py)._**
- **I’ve published an unofficial migration guide and the migration script (based on the official draft version) in my Gist.**
  - I've simplified and streamlined the steps to minimize environmental dependencies as much as possible. Also, I've fixed any bugs I found in the scripts.
    **_UPDATE: The all fixes made in my Gist had been backported to [the official migrate script](https://github.com/langgenius/dify-docs/blob/main/assets/migrate_weaviate_collections.py)._**
  - Using these steps and this script, I successfully upgraded my Dify environment—which manages about 200 of knowledge—from version 1.7.1 to 1.10.1-fix.1.
  - Guide: https://gist.github.com/kurokobo/51fbe7f92f4526957e12dacfa7783cdf#file-weaviate_migration_guide-md
  - Script: https://gist.github.com/kurokobo/51fbe7f92f4526957e12dacfa7783cdf#file-migrate_weaviate_collections_ce-py

### 评论 6

- 作者角色：`community`
- 时间：`2025-12-10T02:09:50Z`

> Here’s the current situation:这是当前情况：
>
> * **The official migration guide has been updated with the latest procedure using the migration script.官方迁移指南已更新，包含使用迁移脚本的最新流程。**
>
>   * Here’s the page: https://docs.dify.ai/en/self-host/troubleshooting/weaviate-v4-migration
>   * However, the guide doesn’t mention how to obtain the migration script, so no one can actually follow these steps.然而，指南并未提及如何获取迁移脚本，因此实际上没有人能按照这些步骤操作。
>   * Also, there might be a bug in the official script where some data gets dropped when there are too many chunks. See [my comment above](https://github.com/langgenius/dify/issues/27291#issuecomment-3612652591).此外，官方脚本中可能存在一个 bug，当数据块过多时，某些数据可能会丢失。参见我上面的评论。
> * **I’ve published an unofficial migration guide and the migration script (based on the official draft version) in my Gist.**
>
>   * I've simplified and streamlined the steps to minimize environmental dependencies as much as possible. Also, I've fixed any bugs I found in the scripts.我已经简化并优化了步骤，以最大程度地减少环境依赖。此外，我还修复了脚本中发现的任何错误。
>   * Using these steps and this script, I successfully upgraded my Dify environment—which manages about 200 of knowledge—from version 1.7.1 to 1.10.1-fix.1.使用这些步骤和这个脚本，我成功将我的 Dify 环境——管理大约 200 份知识——从版本 1.7.1 升级到 1.10.1-fix.1。
>   * Guide: https://gist.github.com/kurokobo/51fbe7f92f4526957e12dacfa7783cdf#file-weaviate_migration_guide-md指南：https://gist.github.com/kurokobo/51fbe7f92f4526957e12dacfa7783cdf#file-weaviate_migration_guide-md
>   * Script: https://gist.github.com/kurokobo/51fbe7f92f4526957e12dacfa7783cdf#file-migrate_weaviate_collections_ce-py

@用户  Thanks bro, I will follow your solution to perform the migration test

### 评论 7

- 作者角色：`community`
- 时间：`2025-12-10T08:21:43Z`

same issue

### 评论 8

- 作者角色：`community`
- 时间：`2025-12-12T02:58:18Z`

I'd like to work on this issue.
I've investigated the root cause and have a fix ready.
Could I be assigned to this?

### 评论 9

- 作者角色：`community`
- 时间：`2025-12-12T02:58:52Z`

Thank you for your email !您好，你的邮件我已收到，我会尽快给你回复。

### 评论 10

- 作者角色：`maintainer`
- 时间：`2025-12-16T06:01:14Z`

We have updated the migration guidelines and tools needed in the latest document. Thank you all for your attention to this issue. If you have any questions, please feel free to contact us.

Thanks again to everyone who offered suggestions.

https://github.com/langgenius/dify-docs/pull/616
