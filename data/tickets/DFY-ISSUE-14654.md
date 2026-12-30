---
ticket_id: DFY-ISSUE-14654
title: Unable to configure the API
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14654
topic: deployment
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-03-02T06:03:45Z'
closed_at: '2025-03-31T08:13:12Z'
comments_total: 60
human_comments_total: 57
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-03-19T15:14:01Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Unable to configure the API

> 脱敏历史工单 · `DFY-ISSUE-14654` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14654` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14654> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-03-02T06:03:45Z` |
| closed_at | `2025-03-31T08:13:12Z` |
| comments_total | 60 |
| human_comments_total | 57 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-03-19T15:14:01Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.0.0

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

My system is Linux and I installed Dify version 1.0.0. All the processes went smoothly until the time came to configure the model API. At that moment, the system got stuck at the save prompt window and remained stuck without reporting any error messages. It just kept hanging until the browser console output a request timeout message. Apart from this, there were no other information.

```
Uncaught (in promise) TimeoutError: Request timed out: POST http://150.158.xx.xxx:8080/console/api/workspaces/current/model-providers/langgenius/tongyi/tongyi
    at 3451-f3b01e497296e6f6.js:1:4366
```
_(I have processed the IP here. If you need to test it, I can provide it to you.)_

[图片]

[图片]

I myself have eliminated many issues. For instance, I tried two different browsers, including Edge. I uninstalled and reinstalled it five times but still encountered the same problem. Later, I downloaded version 0.15.3 and found that it worked successfully just once. Although it took a while to save the page, it was still successful. Then I switched back to version 1.0.0 (here, the version I switched to is not upgrading from 0.15.3. I deployed two versions). After switching back to version 1.0.0, I configured it again. This time, it was surprisingly successful. Just as I was happy, I found that when configuring other APIs, the same problem occurred again. I really don't understand why this is happening. I can only ask you for help helplessly. This issue pertains to all API configurations being like this, not just a single one.

[图片]
[图片]

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

`Uncaught (in promise) TimeoutError: Request timed out: POST http://150.158.xx.xxx:8080/console/api/workspaces/current/model-providers/langgenius/tongyi/tongyi at 3451-f3b01e497296e6f6.js:1:4366`

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-03-19T15:14:01Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> This issue should be fixed in the 1.0.1 version.

## 评论（展示 10 / 人工评论 57 / 全部 60，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-03-02T06:12:30Z`

Docker has been rebooted and reinstalled no less than 5 times
My GUNICORN_TIMEOUT parameter is already 360 but the problem still occurs,
The model services I have configured do not require the use of proxies

### 评论 2

- 作者角色：`community`
- 时间：`2025-03-02T07:09:49Z`

me too

### 评论 3

- 作者角色：`community`
- 时间：`2025-03-24T12:11:40Z`

> dows or macos? for me, everythi

just a local VM running ubuntu 24.04 and installed dify with docker compose.
ollama was installed at another container out of the VM.

### 评论 4

- 作者角色：`community`
- 时间：`2025-03-24T13:23:21Z`

Even though I uncommented the line in .env: PIP_MIRROR_URL=https://pypi.tuna.tsinghua.edu.cn/simple
I met the same issue.

But when I tried to add model in ollama again. It's saved successfully.

```
dify:~/dify-1.1.2/docker$ sudo **docker compose logs api**
[sudo] password for myname:
api-1  | Running migrations
api-1  | 2025-03-24 12:23:29.406 INFO [MainThread] [utils.py:162] - NumExpr defaulting to 6 threads.
api-1  | /app/api/.venv/lib/python3.12/site-packages/opik/evaluation/metrics/heuristics/regex_match.py:8: SyntaxWarning: invalid escape sequence '\d'
api-1  |   """
api-1  | Preparing database migration...
api-1  | Database migration skipped
api-1  | [2025-03-24 12:23:49 +0000] [1] [INFO] Starting gunicorn 23.0.0
api-1  | [2025-03-24 12:23:49 +0000] [1] [INFO] Listening at: http://0.0.0.0:5001 (1)
api-1  | [2025-03-24 12:23:49 +0000] [1] [INFO] Using worker: gevent
api-1  | [2025-03-24 12:23:49 +0000] [24] [INFO] Booting worker with pid: 24
api-1  | 2025-03-24 12:23:52.453 INFO [MainThread] [utils.py:162] - NumExpr defaulting to 6 threads.
api-1  | 2025-03-24 12:25:21.022 INFO [Dummy-1] [_client.py:1038] - HTTP Request: GET https://marketplace.dify.ai/api/v1/plugins/download?unique_identifier=langgenius/ollama:0.0.3@用户 "HTTP/1.1 200 OK"
api-1  | 2025-03-24 12:37:12.860 ERROR [Dummy-2] [app.py:875] - Exception on /console/api/workspaces/current/model-providers/langgenius/ollama/ollama/models [POST]
api-1  | Traceback (most recent call last):
api-1  |   File "/app/api/.venv/lib/python3.12/site-packages/flask/app.py", line 917, in full_dispatch_request
api-1  |     rv = self.dispatch_request()
api-1  |          ^^^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/.venv/lib/python3.12/site-packages/flask/app.py", line 902, in dispatch_request
api-1  |     return self.ensure_sync(self.view_functions[rule.endpoint])(**view_args)  # type: ignore[no-any-return]
api-1  |            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/.venv/lib/python3.12/site-packages/flask_restful/__init__.py", line 489, in wrapper
api-1  |     resp = resource(*args, **kwargs)
api-1  |            ^^^^^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/.venv/lib/python3.12/site-packages/flask/views.py", line 110, in view
api-1  |     return current_app.ensure_sync(self.dispatch_request)(**kwargs)  # type: ignore[no-any-return]
api-1  |            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/.venv/lib/python3.12/site-packages/flask_restful/__init__.py", line 604, in dispatch_request
api-1  |     resp = meth(*args, **kwargs)
api-1  |            ^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/controllers/console/wraps.py", line 187, in decorated
api-1  |     return view(*args, **kwargs)
api-1  |            ^^^^^^^^^^^^^^^^^^^^^
api-1  |   File "/app/api/libs/login.py", line 94, in decorated_view
api-1  |     return current_app.ensure_sync(func)(*args, **kwargs)
api-1  |
...[已截断]

```
### 评论 5

- 作者角色：`community`
- 时间：`2025-03-26T07:16:58Z`

> > I found logs for plugin-daemon plugin_daemon-1 | init process exited due to no activity for 120 seconds, retry in 30s
>
> Hi, pls try add an environment variable: `PIP_MIRROR_URL=https://pypi.tuna.tsinghua.edu.cn/simple` to you .env and restart your services, it should been fixed

This works, thanks!
Dify 1.1.3 on Aliyun ECS

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-26T07:36:36Z`

问题：添加通义千问的API-KEY报超时。

我在检查日志时发现了这个错误，应该是`plugin_daemon`初始化环境时出现了问题。
` plugin_daemon-1  | 2025/03/26 07:19:52 runtime_lifetime.go:76: [ERROR]init environment failed: failed to install dependencies: signal: killed, output: init process exited due to no activity for 120 seconds, retry in 30s `

猜测是在初始化Python环境，安装相关依赖时出现了问题，尝试修改pip源。
在`docker-comose.yaml`文件中修改添加清华源

``` PIP_MIRROR_URL="https://pypi.tuna.tsinghua.edu.cn/simple"```

成功解决问题

### 评论 7

- 作者角色：`community`
- 时间：`2025-04-14T08:28:28Z`

> 问题：添加通义千问的API-KEY报超时。
>
> 我在检查日志时发现了这个错误，应该是`plugin_daemon`初始化环境时出现了问题。 `plugin_daemon-1 | 2025/03/26 07:19:52 runtime_lifetime.go:76: [ERROR]init environment failed: failed to install dependencies: signal: killed, output: init process exited due to no activity for 120 seconds, retry in 30s`
>
> 猜测是在初始化Python环境，安装相关依赖时出现了问题，尝试修改pip源。 在`docker-comose.yaml`文件中修改添加清华源
>
> ` PIP_MIRROR_URL="https://pypi.tuna.tsinghua.edu.cn/simple"`
>
> 成功解决问题

请问离线环境如何解决？

### 评论 8

- 作者角色：`community`
- 时间：`2025-04-22T15:00:38Z`

> > 我找到了 plugin-daemon plugin_daemon-1 的日志 | init 进程因 120 秒内无活动而退出，请在 30 秒后重试
>
> 你好，请尝试添加一个环境变量：`PIP_MIRROR_URL=https://pypi.tuna.tsinghua.edu.cn/simple`到你的 .env 并重新启动你的服务，它应该已经修复了

已成功解决！！！

### 评论 9

- 作者角色：`community`
- 时间：`2025-04-27T03:29:57Z`

> > 问题：添加通义千问的API-KEY报超时。
> > 我在检查日志时发现了这个错误，应该是初始化环境时出现了问题。`plugin_daemon``plugin_daemon-1 | 2025/03/26 07:19:52 runtime_lifetime.go:76: [ERROR]init environment failed: failed to install dependencies: signal: killed, output: init process exited due to no activity for 120 seconds, retry in 30s`
> > 猜测是在初始化Python环境，安装相关依赖时出现了问题，尝试修改pip源。在文件中修改添加清华源`docker-comose.yaml`
> > ` PIP_MIRROR_URL="https://pypi.tuna.tsinghua.edu.cn/simple"`
> > 成功解决问题
>
> 请问离线环境如何解决？

你好请问解决了吗

### 评论 10

- 作者角色：`community`
- 时间：`2026-07-30T02:23:02Z`

> > I found logs for plugin-daemon plugin_daemon-1 | init process exited due to no activity for 120 seconds, retry in 30s
>
> Hi, pls try add an environment variable: `PIP_MIRROR_URL=https://pypi.tuna.tsinghua.edu.cn/simple` to you .env and restart your services, it should been fixed

1.10.1 版本
这个环境变量没生效，最终是加了 `PIP_INDEX_URL` 生效了
