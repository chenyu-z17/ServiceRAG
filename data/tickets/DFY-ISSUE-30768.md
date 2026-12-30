---
ticket_id: DFY-ISSUE-30768
title: git clone and cd docker module, run docker compose up -d, into into localhost
  report Internal Server Error
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/30768
topic: deployment
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2026-01-09T04:06:38Z'
closed_at: '2026-01-09T06:52:42Z'
comments_total: 27
human_comments_total: 26
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-01-11T05:03:51Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# git clone and cd docker module, run docker compose up -d, into into localhost report Internal Server Error

> 脱敏历史工单 · `DFY-ISSUE-30768` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-30768` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/30768> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2026-01-09T04:06:38Z` |
| closed_at | `2026-01-09T06:52:42Z` |
| comments_total | 27 |
| human_comments_total | 26 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-01-11T05:03:51Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

main

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

git clone and cd docker module, run docker compose up -d, into into localhost report Internal Server Error

[图片]

[图片]

### ✔️ Expected Behavior

dify is stabled

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-01-11T05:03:51Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > > > > [图片]
> > > > > docker compose up -d db_postgres Run, enter the logs of localhost in your browser
> > > > > [图片]
> > > >
> > > >
> > > > need do database migration
> > > > ```
> > > > docker exec docker-api-1 sh -lc 'UV_CACHE_DIR=/tmp/uv uv run --project api flask db upgrade'
> > > > ```
> > >
> > >
> > > same error, but was not solved with that
> > > [图片] [图片] [图片]
> >
> > database should be db_postgres not postgres
>
> It works, thanks!
> p.s. by the way if somebody has the same issue with me, don't forget restart docker-compose using "docker-compose down and docker-compose up -d "to restart after changing the db name.

## 评论（展示 10 / 人工评论 26 / 全部 27，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-01-09T04:07:04Z`

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2026-01-09T05:44:06Z`

[图片]

[图片]

[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2026-01-09T07:26:43Z`

> > > Now it's good, thank you very much. But I still can't understand why docker compose up -d can't be used directly
> >
> >
> > i find it
> > ```
> > db_postgres:
> >   image: postgres:15-alpine
> >   profiles:
> >     - postgresql
> > ```
> >
> >
> >
> >
> >
> >
> >
> >
> >
> >
> >
> > because there is a profiles config, it means postgresql start on demand, if you want to auto start postgresql, you should
> > ```
> > export COMPOSE_PROFILES=postgresql
> > docker compose up -d
> > ```
>
> So back to the question, shouldn't redis database be used by default?

i see the redis docker is started, dify will use this redis

### 评论 4

- 作者角色：`community`
- 时间：`2026-01-09T07:41:52Z`

> > > > Now it's good, thank you very much. But I still can't understand why docker compose up -d can't be used directly
> > >
> > >
> > > i find it
> > > ```
> > > db_postgres:
> > >   image: postgres:15-alpine
> > >   profiles:
> > >     - postgresql
> > > ```
> > >
> > >
> > >
> > >
> > >
> > >
> > >
> > >
> > >
> > >
> > >
> > > because there is a profiles config, it means postgresql start on demand, if you want to auto start postgresql, you should
> > > ```
> > > export COMPOSE_PROFILES=postgresql
> > > docker compose up -d
> > > ```
> >
> >
> > So back to the question, shouldn't redis database be used by default?
>
> i see the redis docker is started, dify will use this redis

At present, I am testing that after using docker compose up -d, the error is that I can't connect with postgre. Only resolved the error after starting and initializing postgre with the script you gave me

### 评论 5

- 作者角色：`community`
- 时间：`2026-01-10T13:57:00Z`

> > [图片]
> > docker compose up -d db_postgres Run, enter the logs of localhost in your browser
> > [图片]
>
> need do database migration
>
> ```
> docker exec docker-api-1 sh -lc 'UV_CACHE_DIR=/tmp/uv uv run --project api flask db upgrade'
> ```

same error, but was not solved with that

[图片]

[图片]

[图片]

### 评论 6

- 作者角色：`community`
- 时间：`2026-01-10T14:00:20Z`

> > > [图片]
> > > docker compose up -d db_postgres Run, enter the logs of localhost in your browser
> > > [图片]
> >
> >
> > need do database migration
> > ```
> > docker exec docker-api-1 sh -lc 'UV_CACHE_DIR=/tmp/uv uv run --project api flask db upgrade'
> > ```
>
> same error, but was not solved with that
>
> [图片] [图片] [图片]

database should be db_postgres not postgres

### 评论 7

- 作者角色：`community`
- 时间：`2026-01-10T16:46:47Z`

> > > > [图片]
> > > > docker compose up -d db_postgres Run, enter the logs of localhost in your browser
> > > > [图片]
> > >
> > >
> > > need do database migration
> > > ```
> > > docker exec docker-api-1 sh -lc 'UV_CACHE_DIR=/tmp/uv uv run --project api flask db upgrade'
> > > ```
> >
> >
> > same error, but was not solved with that
> > [图片] [图片] [图片]
>
> database should be db_postgres not postgres

how do i change that?

### 评论 8

- 作者角色：`community`
- 时间：`2026-01-11T02:20:22Z`

in directory docker, there is .env file, if you do not have this file, copy .env.example to .env

[图片]

### 评论 9

- 作者角色：`community`
- 时间：`2026-01-11T03:53:27Z`

same error,can‘t open install page with new docker self-hosted 1.11.2 version
[图片]

### 评论 10

- 作者角色：`community`
- 时间：`2026-01-11T05:03:51Z`

> > > > [图片]
> > > > docker compose up -d db_postgres Run, enter the logs of localhost in your browser
> > > > [图片]
> > >
> > >
> > > need do database migration
> > > ```
> > > docker exec docker-api-1 sh -lc 'UV_CACHE_DIR=/tmp/uv uv run --project api flask db upgrade'
> > > ```
> >
> >
> > same error, but was not solved with that
> > [图片] [图片] [图片]
>
> database should be db_postgres not postgres

It works, thanks!
p.s. by the way if somebody has the same issue with me, don't forget restart docker-compose using "docker-compose down and docker-compose up -d "to restart after changing the db name.
