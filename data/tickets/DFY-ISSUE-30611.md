---
ticket_id: DFY-ISSUE-30611
title: Failed to invoke model qwen-flash, status code:401
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/30611
topic: model_providers
status: closed
state_reason: not_planned
labels:
- 🐞 bug
- cloud
created_at: '2026-01-06T06:45:29Z'
closed_at: '2026-03-11T16:08:54Z'
comments_total: 39
human_comments_total: 37
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2026-01-23T07:33:49Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Failed to invoke model qwen-flash, status code:401

> 脱敏历史工单 · `DFY-ISSUE-30611` · 主题 `model_providers` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-30611` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/30611> |
| topic | `model_providers` |
| status | `closed` |
| state_reason | `not_planned` |
| labels | `🐞 bug`、`cloud` |
| created_at | `2026-01-06T06:45:29Z` |
| closed_at | `2026-03-11T16:08:54Z` |
| comments_total | 39 |
| human_comments_total | 37 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2026-01-23T07:33:49Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.11.2

### Cloud or Self Hosted

Cloud

### Steps to reproduce

I set up a workflow and called qwen3 flash. After running it for a while, it prompted me that the apikey was incorrect. However, the apikey can be run on the Tongyi Qianwen official website with a certain quota and no problem with permissions.

### ✔️ Expected Behavior

api-key is working.

[图片]

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2026-01-23T07:33:49Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Hi @用户
>
> Please click your avatar in Dify Cloud, and select `Support` then `Contact Us` to reach our customer support team.
>
> This will allow us to access your account details and provide you with better service.

## 评论（展示 10 / 人工评论 37 / 全部 39，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-01-06T06:52:50Z`

you api key is wrong, please check it

### 评论 2

- 作者角色：`community`
- 时间：`2026-01-07T06:30:24Z`

I haven't changed anything, the configuration is ready again today, bro

### 评论 3

- 作者角色：`community`
- 时间：`2026-01-22T10:08:14Z`

> 可能相关：[langgenius/dify-official-plugins#2182](https://github.com/langgenius/dify-official-plugins/issues/2182)

[图片]

I did not use the international node  @用户

### 评论 4

- 作者角色：`maintainer`
- 时间：`2026-01-22T10:34:10Z`

@用户 Thank you for the information. We need some time to investigate the cause of this issue. In the meantime, you are welcome to use OpenAI-compatible models to access Qwen if needed.

### 评论 5

- 作者角色：`community`
- 时间：`2026-01-22T10:35:15Z`

@用户  Please give me an approximate time to solve the problem, as it has seriously affected the customer

### 评论 6

- 作者角色：`maintainer`
- 时间：`2026-01-23T07:33:49Z`

Hi @用户

Please click your avatar in Dify Cloud, and select `Support` then `Contact Us` to reach our customer support team.

This will allow us to access your account details and provide you with better service.

### 评论 7

- 作者角色：`community`
- 时间：`2026-01-23T09:23:59Z`

[图片]   This ?   @用户

### 评论 8

- 作者角色：`community`
- 时间：`2026-01-23T09:42:16Z`

> @用户 Thank you for the information. We need some time to investigate the cause of this issue. In the meantime, you are welcome to use OpenAI-compatible models to access Qwen if needed.

How should I use it? I used the qwen flash from Tongyi Qianwen to configure the apiKey and baseURL of GPT, but received an error message

@用户

### 评论 9

- 作者角色：`community`
- 时间：`2026-01-23T12:39:12Z`

This issue should be fixed with: https://github.com/langgenius/dify-official-plugins/pull/2473.

### 评论 10

- 作者角色：`community`
- 时间：`2026-01-24T02:21:33Z`

> This issue should be fixed with: [langgenius/dify-official-plugins#2473](https://github.com/langgenius/dify-official-plugins/pull/2473).

Copy that, thank you, sir. @用户  @用户  @用户
