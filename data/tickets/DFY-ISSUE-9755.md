---
ticket_id: DFY-ISSUE-9755
title: the api docker service took a long time to start
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/9755
topic: deployment
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2024-10-24T02:58:09Z'
closed_at: '2024-12-09T01:42:18Z'
comments_total: 27
human_comments_total: 26
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2024-12-06T09:19:57Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# the api docker service took a long time to start

> 脱敏历史工单 · `DFY-ISSUE-9755` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-9755` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/9755> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2024-10-24T02:58:09Z` |
| closed_at | `2024-12-09T01:42:18Z` |
| comments_total | 27 |
| human_comments_total | 26 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2024-12-06T09:19:57Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.10.0、0.10.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

When I updated from 0.9.x to 0.10.0, after docker compose up, the api service was unavailable 502, and it took a long time before it could be used（next day i found it is available）.
Then when I upgraded from 0.10.0 to 0.10.1, the same thing happened and the api service is still unavailable now, here is the docker log

```
docker logs dfe44f71c60b

Running migrations
None of PyTorch, TensorFlow >= 2.0, or Flax have been found. Models won't be available and only tokenizers, configuration and file/data utilities can be used.
sagemaker.config INFO - Not applying SDK defaults from location: /etc/xdg/sagemaker/config.yaml
sagemaker.config INFO - Not applying SDK defaults from location: /root/.config/sagemaker/config.yaml
/app/api/.venv/lib/python3.10/site-packages/pydub/utils.py:170: RuntimeWarning: Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work
  warn("Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work", RuntimeWarning)
```

How to solve this problem

### ✔️ Expected Behavior

docker service starts normally

### ❌ Actual Behavior

docker service starts normally

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2024-12-06T09:19:57Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Hi @用户, we have had a lot of updates recently. Are you still facing this issue in the newest version?

## 评论（展示 10 / 人工评论 26 / 全部 27，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2024-10-24T03:12:34Z`

1 hour later, i found it success，what happened
```
Running migrations
None of PyTorch, TensorFlow >= 2.0, or Flax have been found. Models won't be available and only tokenizers, configuration and file/data utilities can be used.
sagemaker.config INFO - Not applying SDK defaults from location: /etc/xdg/sagemaker/config.yaml
sagemaker.config INFO - Not applying SDK defaults from location: /root/.config/sagemaker/config.yaml
/app/api/.venv/lib/python3.10/site-packages/pydub/utils.py:170: RuntimeWarning: Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work
  warn("Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work", RuntimeWarning)
Preparing database migration...
Starting database migration.
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
Database migration successful!
None of PyTorch, TensorFlow >= 2.0, or Flax have been found. Models won't be available and only tokenizers, configuration and file/data utilities can be used.
sagemaker.config INFO - Not applying SDK defaults from location: /etc/xdg/sagemaker/config.yaml
sagemaker.config INFO - Not applying SDK defaults from location: /root/.config/sagemaker/config.yaml
/app/api/.venv/lib/python3.10/site-packages/pydub/utils.py:170: RuntimeWarning: Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work
  warn("Couldn't find ffmpeg or avconv - defaulting to ffmpeg, but may not work", RuntimeWarning)
[2024-10-24 03:01:46 +0000] [1] [INFO] Starting gunicorn 22.0.0
[2024-10-24 03:01:46 +0000] [1] [INFO] Listening at: http://0.0.0.0:5001 (1)
[2024-10-24 03:01:46 +0000] [1] [INFO] Using worker: gevent
[2024-10-24 03:01:46 +0000] [87] [INFO] Booting worker with pid: 87
```

### 评论 2

- 作者角色：`community`
- 时间：`2024-10-24T03:22:37Z`

我也经常遇见这种问题，每次更新像渡劫，更新完就进不去了。
真的不敢更新了

### 评论 3

- 作者角色：`maintainer`
- 时间：`2024-11-19T07:33:16Z`

@用户 We tested in an amd64 environment but still couldn’t pinpoint what happened. Could you try changing the operating system (e.g., to Ubuntu or Debian) and disabling swap to see if there are any changes?

### 评论 4

- 作者角色：`community`
- 时间：`2024-11-20T07:20:47Z`

is normal launch api service when you update to latest version?

### 评论 5

- 作者角色：`community`
- 时间：`2024-11-20T07:44:44Z`

> @用户 We tested in an amd64 environment but still couldn’t pinpoint what happened. Could you try changing the operating system (e.g., to Ubuntu or Debian) and disabling swap to see if there are any changes?

It's not practical for me to change the system ):  maybe i need to try to start a new service, have you also reproduced this problem?

### 评论 6

- 作者角色：`maintainer`
- 时间：`2024-12-06T09:19:57Z`

Hi @用户, we have had a lot of updates recently. Are you still facing this issue in the newest version?

### 评论 7

- 作者角色：`community`
- 时间：`2024-12-06T09:22:57Z`

note I updated to version 0.12.1 and now startup is normal.

### 评论 8

- 作者角色：`community`
- 时间：`2024-12-18T00:03:10Z`

I have same problem
on any version on cloud VPS

i have 8gb ram and 4 vCPU

```sh
root@用户:~/dify/docker# lsb_release -a
No LSB modules are available.
Distributor ID: Ubuntu
Description:    Ubuntu 24.04.1 LTS
Release:        24.04
Codename:       noble
root@用户:~/dify/docker# 
```

### 评论 9

- 作者角色：`community`
- 时间：`2024-12-19T07:12:04Z`

Upgraded 0.12.x, 0.13.x ,0.14.x, no such problem found.

### 评论 10

- 作者角色：`community`
- 时间：`2025-02-06T12:55:25Z`

after 0.13.x  noproblem
