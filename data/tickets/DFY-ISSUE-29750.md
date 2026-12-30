---
ticket_id: DFY-ISSUE-29750
title: retrieval not working in workflow for more than 100 files
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/29750
topic: knowledge_base
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-12-16T10:05:08Z'
closed_at: '2026-01-05T07:48:32Z'
comments_total: 43
human_comments_total: 42
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-01-05T08:01:35Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# retrieval not working in workflow for more than 100 files

> 脱敏历史工单 · `DFY-ISSUE-29750` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-29750` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/29750> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-12-16T10:05:08Z` |
| closed_at | `2026-01-05T07:48:32Z` |
| comments_total | 43 |
| human_comments_total | 42 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-01-05T08:01:35Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.11.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

I used the API to upload 200 pdfs into a knowledgebase. When all documents are activated, the retrieval works in the knowledge > retrieval testing section but not in the retrieval node of my workflow. I get an empty results as retrieval response:

[图片]

[图片]

however, when I deactivate 100 documents so that there are only 100 documents active in the knowledge base:

[图片]

The retrieval works in the retrieval node in the workflow:

[图片]

the docker compose logs show the following exception:

api-1            | Exception in thread Thread-81 (_retriever):
api-1            | Traceback (most recent call last):
api-1            |   File "/usr/local/lib/python3.12/threading.py", line 1075, in _bootstrap_inner
api-1            |     self.run()
api-1            |   File "/usr/local/lib/python3.12/threading.py", line 1012, in run
api-1            |     self._target(*self._args, **self._kwargs)
api-1            |   File "/app/api/core/rag/retrieval/dataset_retrieval.py", line 653, in _retriever
api-1            |     documents = RetrievalService.retrieve(
api-1            |                 ^^^^^^^^^^^^^^^^^^^^^^^^^^
api-1            |   File "/app/api/core/rag/datasource/retrieval_service.py", line 107, in retrieve
api-1            |     raise ValueError(";\n".join(exceptions))
api-1            | ValueError: Error parsing message;
api-1            | Error parsing message
api-1            | /app/api/.venv/lib/python3.12/site-packages/sqlalchemy/sql/compiler.py:3299: ResourceWarning: unclosed <socket object, fd=26, family=2, type=1, proto=6>
api-1            |   def _literal_execute_expanding_parameter(self, name, parameter, values):

Any Ideas what is going on?

In a different dify installation that we use in production with v1.9.2, we do not have that issue. There, we use over 400 documents successfully in a chatflow.

### ✔️ Expected Behavior

The expected behavior would be a successful retrieval with more than 100 active documents in the knowledgebase

### ❌ Actual Behavior

please see the detailed description in repo steps section.

retrieval node returns empty json in a workflow:

[图片]

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-01-05T08:01:35Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > @用户 I am glad that this issue has been resolved and the test has passed. Thanks!
>
> you are welcome

## 评论（展示 10 / 人工评论 42 / 全部 43，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-12-17T05:18:04Z`

i index the 260 document

[图片]

using knowledge in chatflow

it work ok

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2025-12-18T10:13:48Z`

i have the same problem , hao does resolve it ?

### 评论 3

- 作者角色：`community`
- 时间：`2026-01-04T07:00:39Z`

> @用户
>
> > return_properties=["document_id"]， still not work?
>
> yes，modify return_properties=["document_id"]，it is still the same mistake.

attach api docker，in api directory, uv add "protobuf<5.0.0,>=4.21.0" types-protobuf<5.0.0, then restart the api docker

### 评论 4

- 作者角色：`community`
- 时间：`2026-01-04T12:29:27Z`

@用户 > attach api docker，in api directory, uv add "protobuf<5.0.0,>=4.21.0" types-protobuf<5.0.0, then restart the api docker

The embedding model in my knowledge base has been reselected, allowing filtering by metadata. Thanks!

### 评论 5

- 作者角色：`community`
- 时间：`2026-01-05T04:29:51Z`

@用户 Sorry, I misread it yesterday; the error is still there. I added logs today and found that it throws an error when `doc_ids` contains 101 UUIDs, but outputs normally when it contains 100.

[图片]

### 评论 6

- 作者角色：`community`
- 时间：`2026-01-05T05:50:53Z`

where condition too big ?

### 评论 7

- 作者角色：`community`
- 时间：`2026-01-05T05:53:37Z`

i will dig this error

### 评论 8

- 作者角色：`community`
- 时间：`2026-01-05T06:28:15Z`

> @用户 Sorry, I misread it yesterday; the error is still there. I added logs today and found that it throws an error when `doc_ids` contains 101 UUIDs, but outputs normally when it contains 100.
>
> [图片]

i find this `constructing a filter by chaining | (OR) 101 times can cause issues. While it might not always "fail" with a hard error immediately, it is highly inefficient and can lead to the following problems`

### 评论 9

- 作者角色：`community`
- 时间：`2026-01-05T07:50:14Z`

@用户 I am glad that this issue has been resolved and the test has passed. Thanks!

### 评论 10

- 作者角色：`community`
- 时间：`2026-01-05T08:01:35Z`

> @用户 I am glad that this issue has been resolved and the test has passed. Thanks!

you are welcome
