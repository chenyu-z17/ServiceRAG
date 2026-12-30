---
ticket_id: DFY-ISSUE-8910
title: DifY API is not bringing the conversation/session history
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/8910
topic: api
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2024-09-30T03:34:38Z'
closed_at: '2024-10-01T04:10:37Z'
comments_total: 46
human_comments_total: 42
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-02-12T05:37:31Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# DifY API is not bringing the conversation/session history

> 脱敏历史工单 · `DFY-ISSUE-8910` · 主题 `api` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-8910` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/8910> |
| topic | `api` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2024-09-30T03:34:38Z` |
| closed_at | `2024-10-01T04:10:37Z` |
| comments_total | 46 |
| human_comments_total | 42 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-02-12T05:37:31Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.8.3

### Cloud or Self Hosted

Cloud

### Steps to reproduce

When we click view through DiFy itself, the conversation is complete. The session is being considered in the conversation.

However, when using the API call, this does not happen.

[图片]

[图片]

[图片]

### ✔️ Expected Behavior

API calls working with the conversation session being respected.

### ❌ Actual Behavior

[图片]

All previous conversations do not appear in the session history.

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-02-12T05:37:31Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > 太扯了，宝塔上 装的最新的是0.9 版本， api 没有记忆功能
>
> 实际上我们并没有在宝塔上面发布过。

## 评论（展示 10 / 人工评论 42 / 全部 46，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2024-09-30T03:36:25Z`

Endpoint used:

[图片]
[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2024-09-30T03:37:11Z`

Chatbot:
[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2024-09-30T21:18:09Z`

I am able to reproduce this with a chatflow in both streaming and blocking mode. Dify Cloud v 0.8.3. 
Looks like Dify overwrites the history on every message. The conversation id remains the same when new messages come in, but the last message-answer pair replaces the whole conversation history.

@用户 that's a critical issue, it's breaking a lot of applications right now.

### 评论 4

- 作者角色：`community`
- 时间：`2024-09-30T21:36:17Z`

> See #8749, this is a follow-up pr to display the regenerated things.

@用户 That's another issue. Using the Advanced Chat App API results in conversation history being lost and LLM calls do not contain the history. I assume the breaking change coming with the regeneration feature broke the Advanced Chat App API.

### 评论 5

- 作者角色：`community`
- 时间：`2024-09-30T23:29:58Z`

Same problem here!!!!

### 评论 6

- 作者角色：`community`
- 时间：`2024-09-30T23:55:32Z`

@用户 Once you upgrade from 0.8.3 to 0.9.0, the database contents will be upgraded for 0.9.0, so even if you revert only the Docker image to 0.8.3, it will not start.

You will also need to write back the contents of the `volumes` directory obtained following the steps in the Upgrade Guide at https://github.com/langgenius/dify/releases.

### 评论 7

- 作者角色：`community`
- 时间：`2024-10-01T03:01:46Z`

> @用户 Once you upgrade from 0.8.3 to 0.9.0, the database contents will be upgraded for 0.9.0, so even if you revert only the Docker image to 0.8.3, it will not start.
> 
> You will also need to write back the contents of the `volumes` directory obtained following the steps in the Upgrade Guide at https://github.com/langgenius/dify/releases.

I hadn't installed it on the VPS yet. When I did it, the "latest" version is 0.9.1, and the same bug also happened.

The devs are already working on it. I'll wait for the repair!

Thanks a lot @用户

### 评论 8

- 作者角色：`community`
- 时间：`2025-01-25T15:12:16Z`

I wants to remove last conversation item, and then make api call,
I am maintaining chat history on my side,
So can is there any api, which i can call and pass my edited history
Can i do that using dify, can anyone please help in this

### 评论 9

- 作者角色：`maintainer`
- 时间：`2025-02-12T05:37:31Z`

> 太扯了，宝塔上 装的最新的是0.9 版本， api 没有记忆功能

实际上我们并没有在宝塔上面发布过。

### 评论 10

- 作者角色：`community`
- 时间：`2025-02-26T09:57:48Z`

我也有同样的问题，现在还没有解决是吗？API 依然没有记忆
