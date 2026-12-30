---
ticket_id: DFY-ISSUE-19357
title: Variable Aggregator not working after Iteration node.
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/19357
topic: workflow
status: closed
state_reason: not_planned
labels:
- 🐞 bug
created_at: '2025-05-08T01:51:16Z'
closed_at: '2026-02-10T16:06:38Z'
comments_total: 25
human_comments_total: 22
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-05-08T03:46:38Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Variable Aggregator not working after Iteration node.

> 脱敏历史工单 · `DFY-ISSUE-19357` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-19357` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/19357> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `not_planned` |
| labels | `🐞 bug` |
| created_at | `2025-05-08T01:51:16Z` |
| closed_at | `2026-02-10T16:06:38Z` |
| comments_total | 25 |
| human_comments_total | 22 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-05-08T03:46:38Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.3.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

When using Variable Aggregator after Iteration node of two branch, only the above branch can run into Aggregator node, the below branch stop after Iteration.

[图片]

### ✔️ Expected Behavior

either branch should run into aggregator node.

### ❌ Actual Behavior

the above branch works well:

[图片]

the below branch stopped:

[图片]

delete the link of above branch, also works:

[图片]

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-05-08T03:46:38Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Sorry, I have misunderstood the description. I will forward this to our backend dev to see it.

## 评论（展示 10 / 人工评论 22 / 全部 25，已截断）

### 评论 1

- 作者角色：`maintainer`
- 时间：`2025-05-08T02:18:51Z`

See docs https://docs.dify.ai/en/guides/workflow/node/variable-aggregator#variable-aggregator

TL;DR

It only aggregates the variables, not the results.

### 评论 2

- 作者角色：`community`
- 时间：`2025-05-08T02:21:59Z`

> See docs https://docs.dify.ai/en/guides/workflow/node/variable-aggregator#variable-aggregator
>
> TL;DR
>
> It only aggregates the variables, not the results.

Iteration outputs(array of string) are not variables?They are results?

### 评论 3

- 作者角色：`community`
- 时间：`2025-05-13T07:12:42Z`

This question appears to be the same as #18233 #15012 #18647

### 评论 4

- 作者角色：`community`
- 时间：`2025-05-17T18:38:49Z`

I have the same problem in version 1.3.1
I use the Variable Aggregator to get 2 branches of string together.
When the first branch is active, the Variable Aggregator will never works.
When the second path is active, the Variable Aggregator works as expected.
And it worked well in version 1.0.0

### 评论 5

- 作者角色：`community`
- 时间：`2025-05-23T09:01:55Z`

Same problem.

### 评论 6

- 作者角色：`community`
- 时间：`2025-07-10T07:54:51Z`

still unfixed in version 1.5.1

### 评论 7

- 作者角色：`community`
- 时间：`2025-07-10T08:01:07Z`

It seems that it has nothing to do with the Iteration node. When I aggregate the output content of the LLM nodes from two branches, the first branch does not reach this point, while the second branch can execute as expected.

### 评论 8

- 作者角色：`community`
- 时间：`2025-07-11T01:41:03Z`

The same situation also occurs at the if node.

### 评论 9

- 作者角色：`community`
- 时间：`2025-09-03T01:33:45Z`

> Hi, @用户. I'm [Dosu](https://dosu.dev), and I'm helping the Dify team manage their backlog and am marking this issue as stale.
>
> **Issue Summary:**
>
> * You reported that in version 1.3.1, the Variable Aggregator node only processes one branch after an Iteration node with two branches, causing the other branch to stop prematurely.
> * Clarifications from maintainers and users explained the Variable Aggregator is designed to select one branch, not aggregate multiple branches, suggesting alternative nodes for merging.
> * You emphasized the problem is that one branch never reaches the aggregator, not just about combining results, and provided screenshots to reproduce the issue.
> * A maintainer confirmed reproduction and linked this issue to similar ones, with reports that the problem persists in versions up to 1.5.1.
> * The issue remains unresolved with no current fix or workaround.
>
> **Next Steps:**
>
> * Please let me know if this issue is still relevant with the latest version of Dify by commenting here to keep the discussion open.
> * Otherwise, this issue will be automatically closed in 15 days.
>
> Thank you for your understanding and contribution!

still unfixed in latest version.

### 评论 10

- 作者角色：`community`
- 时间：`2026-02-11T01:12:03Z`

6, 解决bug靠拖版本
