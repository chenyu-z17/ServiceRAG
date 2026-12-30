---
ticket_id: DFY-ISSUE-20555
title: The knowledge base retrieval speed was noticeably slower
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/20555
topic: knowledge_base
status: closed
state_reason: completed
labels: []
created_at: '2025-06-03T01:18:32Z'
closed_at: '2025-09-06T15:10:57Z'
comments_total: 25
human_comments_total: 23
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-09-03T02:32:39Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# The knowledge base retrieval speed was noticeably slower

> 脱敏历史工单 · `DFY-ISSUE-20555` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-20555` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/20555> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `completed` |
| labels | 无 |
| created_at | `2025-06-03T01:18:32Z` |
| closed_at | `2025-09-06T15:10:57Z` |
| comments_total | 25 |
| human_comments_total | 23 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-09-03T02:32:39Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.4.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

Upgrading from version 1.3.1 to 1.4.1, the knowledge base retrieval speed becomes significantly slower when asking the same question with the same knowledge base content.

[图片]

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-09-03T02:32:39Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> 1.8 the same

## 评论（展示 10 / 人工评论 23 / 全部 25，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-06-05T01:36:31Z`

+1

### 评论 2

- 作者角色：`community`
- 时间：`2025-06-05T02:09:27Z`

+1

### 评论 3

- 作者角色：`community`
- 时间：`2025-07-05T08:50:06Z`

> I've fixed this issue through the following steps, as detailed in this issue: [#21549](https://github.com/langgenius/dify/issues/21549).
>
> I upgraded the Weaviate version in the Docker container to weaviate-client~=3.26.7, rebuilt the Docker image with this change, and then started the container using the updated image. This resolved the issue.
>
> 我修复了这个问题，通过这个 issue： [#21549](https://github.com/langgenius/dify/issues/21549) 我修改了 docker 容器中的 weaviate 版本为 weaviate-client~=3.26.7，然后将该容器制作为镜像，而后用该镜像启动即可修复该问题。

My dify version is 1.5.1, and after the upgrade, I indeed found that the vector database retrieval has become slower. I solved it using the method provided by @用户

you can try it. @用户  @用户

### 评论 4

- 作者角色：`community`
- 时间：`2025-07-05T16:39:56Z`

Could you explain in detail how to operate the Weaviate version weaviate-client~=3.26.7 in the Docker container, then create an image from that container, and finally start with that image to fix the issue? How to upgrade?
@用户  @用户

### 评论 5

- 作者角色：`community`
- 时间：`2025-07-07T06:00:07Z`

@用户 @用户 @用户

I updated weaviate-client~=3.26.7 in the Docker container directly and I did not see the search performance improvement. So I doubt rebuilting the Docker image with that will make a difference.

### 评论 6

- 作者角色：`community`
- 时间：`2025-07-07T06:13:40Z`

> @用户 @用户 @用户
>
> I updated weaviate-client~=3.26.7 in the Docker container directly and I did not see the search performance improvement. So I doubt rebuilting the Docker image with that will make a difference.

@用户 @用户
My dify version is 1.5.1, and upgrading weaviate-client to ~3.26.7 does not require rebuilding the image or restarting the container; the container can keep running. This is because the search slowdown issue was caused by a request to pypi before the search in versions of weaviate-client below 3.26.7.
For more details, you can refer to the following links:
1. #21549
2. Pull request: Revert weaviate-client version to speed up knowledge store search #20693

[图片]

### 评论 7

- 作者角色：`community`
- 时间：`2025-07-07T06:18:17Z`

@用户 you did not see my point and I did exactly what you did, update weaviate-client  in the docker directly.

I did **not** see the search performance improve

### 评论 8

- 作者角色：`community`
- 时间：`2025-07-07T06:19:56Z`

@用户 Oh, I saw your content above, sorry, I didn't notice it just now, I don't know what the reason is for this part, for me, completing the search within 1 second is enough

### 评论 9

- 作者角色：`community`
- 时间：`2025-07-07T06:30:52Z`

@用户

I did update weaviate-client  in both docker-api and docker-worker. To update them, because they are the Poetry created virtual environment without pip, so I do it this way

```
/app/api/.venv/bin/python -m ensurepip --upgrade
/app/api/.venv/bin/pip3 install weaviate-client==3.26.7 -i https://mirrors.aliyun.com/pypi/simple
// then confirm

root@用户:/app/api# /app/api/.venv/bin/pip3 show  weaviate-client
Name: weaviate-client
Version: 3.26.7
...

```

But I don't see the performance improvement. Just use my example before. It is still around 600ms, I still don't get the 60ms (1/10 before) result I used to have

[图片]

### 评论 10

- 作者角色：`community`
- 时间：`2025-09-03T02:32:39Z`

1.8 the same
