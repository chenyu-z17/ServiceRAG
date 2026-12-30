---
ticket_id: DFY-ISSUE-14620
title: '[PANIC]failed to init dify plugin db: failed to connect to `host=db user=postgres
  database=postgres`: dial error (dial tcp 172.19.0.3:5432: connect: connection refused)
  in docker 1.0'
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14620
topic: plugin
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-03-01T10:50:29Z'
closed_at: '2025-03-06T05:19:00Z'
comments_total: 28
human_comments_total: 27
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-12-03T17:50:21Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# [PANIC]failed to init dify plugin db: failed to connect to `host=db user=postgres database=postgres`: dial error (dial tcp 172.19.0.3:5432: connect: connection refused) in docker 1.0

> 脱敏历史工单 · `DFY-ISSUE-14620` · 主题 `plugin` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14620` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14620> |
| topic | `plugin` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-03-01T10:50:29Z` |
| closed_at | `2025-03-06T05:19:00Z` |
| comments_total | 28 |
| human_comments_total | 27 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-12-03T17:50:21Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.0

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

git clone the newest
copy the .env file and rename

### ✔️ Expected Behavior

when i goto localhost:80/install it show an error tip and below is all the logs

### ❌ Actual Behavior

```
docker compose up -d
[+] Running 68/68
 ✔ web Pulled                                                                                                    164.3s
 ✔ weaviate Pulled                                                                                                44.1s
 ✔ ssrf_proxy Pulled                                                                                              31.6s
 ✔ plugin_daemon Pulled                                                                                          145.5s
 ✔ db Pulled                                                                                                     136.9s
 ✔ redis Pulled                                                                                                  111.8s
 ✔ sandbox Pulled                                                                                                144.9s
 ✔ api Pulled                                                                                                    188.3s
 ✔ worker Pulled                                                                                                 188.1s
 ✔ nginx Pulled                                                                                                  135.8s

[+] Running 12/12
 ✔ Network docker_ssrf_proxy_network  Created                                                                      0.5s
 ✔ Network docker_default             Created                                                                      0.4s
 ✔ Container docker-redis-1           Started                                                                    100.4s
 ✔ Container docker-web-1             Started                                                                     97.5s
 ✔ Container docker-plugin_daemon-1   Started                                                                    105.5s
 ✔ Container docker-sandbox-1         Started                                                                     98.2s
 ✔ Container docker-ssrf_proxy-1      Started                                                                    106.8s
 ✔ Container docker-db-1              Started                                                                    100.0s
 ✔ Container docker-weaviate-1        Started                                                                    102.6s
 ✔ Container docker-worker-1          Started                                                                     26.0s
 ✔ Container docker-api-1             Started                                                                     24.9s
 ✔ Container docker-nginx-1           Started                                                                     27.6s

E:\dify\dify\docker>docker compose logs
weaviate-1    | {"action":"startup","default_vectorizer_module":"none","level":"info","msg":"the default vectorizer modules is set to \"none\", as a result all new schema classes without an explicit vectorizer setting, will use this vectorizer","time":"2025-03-01T10:34:59Z"}
weaviate-1    | {"action":"startup","auto_schema_enabled":true,"level":"info","msg":"auto schema enabled setting is set to \"true\"","time":"2025-03-01T10:34:59Z"}
weaviate-1    | {"action":"grpc_startup","level":"info","msg":"grpc server listening at [::]:50051","time":"2025-03-01T10:35:01Z"}
weaviate-1    | {"action":"restapi_management","level":"info","msg":"Serving weaviate at http://[::]:8080","time":"2025-03-01T10:35:01Z"}
weaviate-1    | {"action":"read_disk_use","level":"warning","msg":"disk usage currently at 91.76%, threshold set to 80.00%","path":"/var/lib/weaviate","time":"2025-03-01T10:35:30Z"}
sandbox-1     | 2025/03/01 10:34:55 setup.go:29: [INFO]initializing nodejs runner environment...
ssrf_proxy-1  | [ENTRYPOINT] re-create snakeoil self-signed certificate removed in the build process
ssrf_proxy-1  | [ENTRYPOINT] replacing environment variables in the template
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/squid.conf (depth 0)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/debian.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/rock.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:05| Created PID file (/run/squid.pid)
ssrf_proxy-1  | 2025/03/01 10:35:05| Set Current Directory to /var/spool/squid
ssrf_proxy-1  | 2025/03/01 10:35:05| Creating missing swap directories
ssrf_proxy-1  | 2025/03/01 10:35:05| No cache_dir stores are configured.
ssrf_proxy-1  | 2025/03/01 10:35:05| Removing PID file (/run/squid.pid)
ssrf_proxy-1  | [ENTRYPOINT] starting squid
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/squid.conf (depth 0)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/debian.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/rock.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:05| Created PID file (/run/squid.pid)
ssrf_proxy-1  | 2025/03/01 10:35:05| Set Current Directory to /var/spool/squid
ssrf_proxy-1  | 2025/03/01 10:35:05| Creating missing swap directories
ssrf_proxy-1  | 2025/03/01 10:35:05| No cache_dir stores are configured.
ssrf_proxy-1  | 2025/03/01 10:35:05| Removing PID file (/run/squid.pid)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/squid.conf (depth 0)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/debian.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:05| Processing Configuration File: /etc/squid/conf.d/rock.conf (depth 1)
ssrf_proxy-1  | 2025/03/01 10:35:06| Created PID file (/run/squid.pid)
ssrf_proxy-1  | 2025/03/01 10:35:06| Set Current Directory to /var/spool/squid
ssrf_proxy-1  | 2025/03/01 10:35:06| Starting Squid Cache version 6.10 for x86_64-pc-linux-gnu...
sandbox-1     | 2025/03/01 10:34:55 setup.go:85: [INFO]nodejs runner environment initialized
worker-1      | Running migrations
worker-1      | 2025-03-01 10:35:14.475 INFO [MainThread] [utils.py:149] - Note: NumExpr detected 32 cores but "NUMEXPR_MAX_THREADS" not set, so enforcing safe limit of 16.
worker-1      | 2025-03-01 10:35:14.475 INFO [MainThread] [utils.py:162] - NumExpr defaulting to 16 threads.
worker-1      | /app/api/.venv/lib/python3.12/site-packages/opik/evaluation/metrics/heuristics/regex_match.py:8: SyntaxWarning: invalid escape sequence '\d'
worker-1      |   """
worker-1      | 2025-03-01 10:35:18.092 INFO [MainThread] [_client.py:1038] - HTTP Request: GET https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json "HTTP/1.1 200 OK"
weaviate-1    | {"action":"set_shard_read_only","level":"warning","msg":"Set READONLY, disk usage currently at 91.76%, threshold set to 90.00%","path":"/var/lib/weaviate","time":"2025-03-01T10:35:30Z"}
web-1         |
web-1         |                         -------------
web-1         |
web-1         | __/\\\\\\\\\\\\\____/\\\\____________/\\\\____/\\\\\\\\\_____
web-1         |  _\/\\\/////////\\\_\/\\\\\\________/\\\\\\__/\\\///////\\\___
web-1         |   _\/\\\_______\/\\\_\/\\\//\\\____/\\\//\\\_\///______\//\\\__
web-1         |    _\/\\\\\\\\\\\\\/__\/\\\\///\\\/\\\/_\/\\\___________/\\\/___
web-1         |     _\/\\\/////////____\/\\\__\///\\\/___\/\\\________/\\\//_____
web-1         |      _\/\\\_____________\/\\\____\///_____\/\\\_____/\\\//________
web-1         |       _\/\\\_____________\/\\\_____________\/\\\___/\\\/___________
web-1         |        _\/\\\_____________\/\\\_____________\/\\\__/\\\\\\\\\\\\\\\_
web-1         |         _\///______________\///______________\///__\///////////////__
web
...[已截断]

```
## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-12-03T17:50:21Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > I was able to solve this setting `DB_SSL_MODE=require` in the .env file for the container running the plugin daemon
>
> No clue why this works or how you figured this out, but this finally worked for me after trying literally everything else that was suggested on the intertubes.
>
> Many thanks for posting this!

## 评论（展示 10 / 人工评论 27 / 全部 28，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-03-03T00:42:21Z`

i slove this problem，you can use this to remove the postgresql on your computer

`sudo apt purge postgresql postgresql-*
sudo apt autoremove
sudo rm -rf /var/lib/postgresql/
`

then Next, start normally

### 评论 2

- 作者角色：`community`
- 时间：`2025-03-03T02:15:41Z`

> i slove this problem，you can use this to remove the postgresql on your computer
>
> `sudo apt purge postgresql postgresql-* sudo apt autoremove sudo rm -rf /var/lib/postgresql/ `
>
> then Next, start normally

still not work ，this can not Create a knowledge base

### 评论 3

- 作者角色：`community`
- 时间：`2025-03-06T08:44:18Z`

I have still encountered this issue.

From my testing, the error message
`host=db user=postgres database=postgres: dial error (dial tcp 172.19.0.3:5432: connect: connection refused)`
`host` is corresponding to `DB_HOST` in `.env`
`user` is corresponding to `DB_USERNAME` in `.env`
`database` seems to be fixed
the port `5432` might correspond to `DB_PORT` or `EXPOSE_DB_PORT` or other `*_PORT` in `.env`, I am not sure.

I guess the `database` should be agree with `DB_DATABASE`.

### 评论 4

- 作者角色：`community`
- 时间：`2025-03-07T02:43:00Z`

I was able to solve this setting `DB_SSL_MODE=require` in the .env file for the container running the plugin daemon

### 评论 5

- 作者角色：`community`
- 时间：`2025-03-17T07:30:11Z`

> I was able to solve this setting `DB_SSL_MODE=require` in the .env file for the container running the plugin daemon

Thanks a lot! It worked for my case.

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-24T18:04:29Z`

> I was able to solve this setting `DB_SSL_MODE=require` in the .env file for the container running the plugin daemon

Where should a add that? I added into .env but it didn't work

### 评论 7

- 作者角色：`community`
- 时间：`2025-04-07T10:14:14Z`

If you have VPN turned on, try turn it off and restart Docker and Dify.

### 评论 8

- 作者角色：`community`
- 时间：`2025-04-08T16:13:57Z`

I still the problem. Nothing discussed above worked for me :(

### 评论 9

- 作者角色：`community`
- 时间：`2025-04-09T09:59:53Z`

With ripgrep, I find a possible problem that might link to this bug.
[analyticdb_vector_sql.py](https://github.com/langgenius/dify/blob/abeaea4f79a6dbabb46a9d79224189b8c7fac828/api/core/rag/datasource/vdb/analyticdb/analyticdb_vector_sql.py#L94) does have fixed "postgres" as default database, and it is not changable for any setting.
On the other hand, a similar file [pgvector.py](https://github.com/langgenius/dify/blob/44f911a0a8a81cabd209e995c32425600ca13526/api/core/rag/datasource/vdb/pgvector/pgvector.py#L283) is in the same structure, but it is able to handle with database specified in a `.env` file.

### 评论 10

- 作者角色：`community`
- 时间：`2025-12-03T17:50:21Z`

> I was able to solve this setting `DB_SSL_MODE=require` in the .env file for the container running the plugin daemon

No clue why this works or how you figured this out, but this finally worked for me after trying literally everything else that was suggested on the intertubes.

Many thanks for posting this!
