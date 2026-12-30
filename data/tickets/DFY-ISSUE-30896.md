---
ticket_id: DFY-ISSUE-30896
title: Problem with uploading documents through the knowledge base API interface
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/30896
topic: knowledge_base
status: closed
state_reason: not_planned
labels:
- 🐞 bug
created_at: '2026-01-13T07:21:03Z'
closed_at: '2026-03-01T16:07:20Z'
comments_total: 24
human_comments_total: 21
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-01-14T07:47:35Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Problem with uploading documents through the knowledge base API interface

> 脱敏历史工单 · `DFY-ISSUE-30896` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-30896` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/30896> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `not_planned` |
| labels | `🐞 bug` |
| created_at | `2026-01-13T07:21:03Z` |
| closed_at | `2026-03-01T16:07:20Z` |
| comments_total | 24 |
| human_comments_total | 21 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-01-14T07:47:35Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.11.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

The same document can be uploaded on the knowledge base page, but an error occurs when uploading via the interface.

[图片]

[图片]

### ✔️ Expected Behavior

The interface and the page have the same functionality

### ❌ Actual Behavior

The same document can be uploaded on the knowledge base page, but an error occurs when uploading via the interface.

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-01-14T07:47:35Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Will this function be optimized in the future?

## 评论（展示 10 / 人工评论 21 / 全部 24，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-01-13T07:40:30Z`

Uploading small documents through the API is possible, but uploading large documents (<100M) is not

### 评论 2

- 作者角色：`community`
- 时间：`2026-01-13T07:49:58Z`

> Uploading small documents through the API is possible, but uploading large documents (<100M) is not

please submit the chrome response

### 评论 3

- 作者角色：`community`
- 时间：`2026-01-14T02:02:01Z`

[图片]

unable to complete request

### 评论 4

- 作者角色：`community`
- 时间：`2026-01-14T02:02:23Z`

check the chrome network tab response

### 评论 5

- 作者角色：`community`
- 时间：`2026-01-14T02:04:08Z`

[图片]

### 评论 6

- 作者角色：`community`
- 时间：`2026-01-14T03:16:33Z`

> [图片]

visit static resource has error

### 评论 7

- 作者角色：`community`
- 时间：`2026-01-14T03:23:27Z`

> > [图片]
>
> visit static resource has error

413 mean request body too large，decrease you file size

### 评论 8

- 作者角色：`community`
- 时间：`2026-01-14T05:36:55Z`

[图片]

Why can the same document be uploaded here? Is there any solution?

### 评论 9

- 作者角色：`community`
- 时间：`2026-01-14T05:42:41Z`

> [图片]
> Why can the same document be uploaded here? Is there any solution?

they are different backend

### 评论 10

- 作者角色：`community`
- 时间：`2026-01-14T07:47:35Z`

Will this function be optimized in the future?
