---
ticket_id: DFY-ISSUE-36079
title: I ran Agent workflow test in dify and I tried to stop the process but failed.
  Then I shut it down with docker compose down, but now I can't up the postgresql
  container.
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/36079
topic: workflow
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2026-05-12T11:40:34Z'
closed_at: '2026-05-14T11:52:42Z'
comments_total: 61
human_comments_total: 30
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-05-21T12:24:16Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# I ran Agent workflow test in dify and I tried to stop the process but failed. Then I shut it down with docker compose down, but now I can't up the postgresql container.

> 脱敏历史工单 · `DFY-ISSUE-36079` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-36079` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/36079> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2026-05-12T11:40:34Z` |
| closed_at | `2026-05-14T11:52:42Z` |
| comments_total | 61 |
| human_comments_total | 30 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-05-21T12:24:16Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

latest

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

I ran Agent workflow test in dify and I tried to stop the process but failed. Then I shut it down with docker compose down, but now I can't up the postgresql container.
Report goes like this:
! Container docker-db_pos... Skipped: optional dependency "db_postgres" failed to start.
Now I can't docker compose up -d this app. What's wrong?

### ✔️ Expected Behavior

I should be able to run them.

### ❌ Actual Behavior

Now the app can't be started.

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-05-21T12:24:16Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> "This page couldn’t load
> Reload to try again, or go back."
>
> Same here, from 1.14.1.
> I resloved this by setting "CONSOLE_API_URL=" at .env.
> Maybe from 1.14.1, /console/api/system-features and something should be reachable from browser, and this URL is set by CONSOLE_API_URL.

## 评论（展示 10 / 人工评论 30 / 全部 61，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-05-12T11:43:18Z`

@用户
PostgreSQL Database directory appears to contain a database; Skipping initialization

2026-05-12 11:41:25.168 UTC [1] LOG:  starting PostgreSQL 15.17 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit
2026-05-12 11:41:25.168 UTC [1] LOG:  listening on IPv4 address "0.0.0.0", port 5432
2026-05-12 11:41:25.168 UTC [1] LOG:  listening on IPv6 address "::", port 5432
2026-05-12 11:41:25.183 UTC [1] LOG:  listening on Unix socket "/var/run/postgresql/.s.PGSQL.5432"
2026-05-12 11:41:25.194 UTC [29] LOG:  database system was shut down at 2026-05-12 11:19:43 UTC
2026-05-12 11:41:25.194 UTC [29] LOG:  invalid primary checkpoint record
2026-05-12 11:41:25.194 UTC [29] PANIC:  could not locate a valid checkpoint record
2026-05-12 11:41:25.578 UTC [1] LOG:  startup process (PID 29) was terminated by signal 6: Aborted
2026-05-12 11:41:25.578 UTC [1] LOG:  aborting startup due to startup process failure
2026-05-12 11:41:25.579 UTC [1] LOG:  database system is shut down

### 评论 2

- 作者角色：`community`
- 时间：`2026-05-12T11:45:44Z`

@用户 I ran this command "docker volume ls | grep postgres" but it shows nothing. There seems no volumes?
(base) madousama@用户:~/GitRepository/dify/docker$ docker volume ls | grep postgres

### 评论 3

- 作者角色：`community`
- 时间：`2026-05-12T13:20:39Z`

@用户
```bash
(base) madousama@用户:~/GitRepository$ inotifywait -m ~/GitRepository/ -e create
Setting up watches.
Watches established.
/home/madousama/GitRepository/ CREATE,ISDIR dify
```

### 评论 4

- 作者角色：`community`
- 时间：`2026-05-12T13:23:44Z`

@用户
```bash
4/548
postgres(7866): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/base/16384/175
postgres(7866): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/base/16384/174
postgres(7866): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/base/16384/113
postgres(7866): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1262
postgres(7866): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/base/16384/112
postgres(7736): WO /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): RCW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/pg_control
postgres(7736): RWO /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): RWO /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): RWO /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): W /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.opts
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.opts
postgres(7736): W /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7883): WO /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/pg_control
postgres(7883): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/pg_control
postgres(7736): W /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7736): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/postmaster.pid
postgres(7907): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
postgres(7929): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
unknown(7950): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
postgres(7974): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
postgres(7996): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
postgres(8020): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
unknown(8059): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
postgres(8080): CW /home/madousama/GitRepository/dify/docker/volumes/db/data/pgdata/global/1260
unkno
...[已截断]

```
### 评论 5

- 作者角色：`community`
- 时间：`2026-05-13T03:57:30Z`

@用户
I docker compose down the app, but I can still access a loading page of dify. What's wrong?

### 评论 6

- 作者角色：`community`
- 时间：`2026-05-13T04:06:07Z`

@用户
problem is there is no other project
```bash
(base) madousama@用户:~/GitRepository/dify/docker$ docker compose ps
NAME      IMAGE     COMMAND   SERVICE   CREATED   STATUS    PORTS
(base) madousama@用户:~/GitRepository/dify/docker$ docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

### 评论 7

- 作者角色：`community`
- 时间：`2026-05-13T04:20:08Z`

@用户 doesn't seem that simple
```bash
E:\GitRepository\walmart-checker>curl http://localhost/
/apps
```

### 评论 8

- 作者角色：`community`
- 时间：`2026-05-13T04:22:59Z`

@用户 What's these?
```bat
E:\GitRepository\walmart-checker>netstat -ano | findstr :80 | findstr LISTENING
  TCP    127.0.0.1:80           0.0.0.0:0              LISTENING       25644
  TCP    127.0.0.1:8000         0.0.0.0:0              LISTENING       25644
  TCP    127.0.0.1:8080         0.0.0.0:0              LISTENING       23228
  TCP    127.0.0.1:8089         0.0.0.0:0              LISTENING       6380
  TCP    [::1]:80               [::]:0                 LISTENING       25644

E:\GitRepository\walmart-checker>tasklist /FI "PID eq 25644"

映像名称                       PID 会话名              会话#       内存使用
========================= ======== ================ =========== ============
wslrelay.exe                 25644 Console                    1      7,336 K

E:\GitRepository\walmart-checker>tasklist /FI "PID eq 23228"

映像名称                       PID 会话名              会话#       内存使用
========================= ======== ================ =========== ============
python.exe                   23228 Console                    1    130,396 K

E:\GitRepository\walmart-checker>tasklist /FI "PID eq 6380"

映像名称                       PID 会话名              会话#       内存使用
========================= ======== ================ =========== ============
plasticchangetrackerservi     6380 Services                   0     18,068 K

E:\GitRepository\walmart-checker>
```

### 评论 9

- 作者角色：`community`
- 时间：`2026-05-13T04:26:13Z`

@用户 I don't get it, who is serving on 80? I don't have any dify running.

### 评论 10

- 作者角色：`community`
- 时间：`2026-05-21T12:24:16Z`

"This page couldn’t load
Reload to try again, or go back."

Same here, from 1.14.1.
I resloved this by setting "CONSOLE_API_URL=" at .env.
Maybe from 1.14.1, /console/api/system-features and something should be reachable from browser, and this URL is set by CONSOLE_API_URL.
