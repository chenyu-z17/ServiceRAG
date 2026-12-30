---
ticket_id: DFY-ISSUE-14603
title: 社区版 1.0.0 本地部署后无法配置模型秘钥
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14603
topic: model_providers
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-03-01T07:25:46Z'
closed_at: '2025-03-01T08:51:59Z'
comments_total: 74
human_comments_total: 71
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-03-03T11:14:49Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# 社区版 1.0.0 本地部署后无法配置模型秘钥

> 脱敏历史工单 · `DFY-ISSUE-14603` · 主题 `model_providers` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14603` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14603> |
| topic | `model_providers` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-03-01T07:25:46Z` |
| closed_at | `2025-03-01T08:51:59Z` |
| comments_total | 74 |
| human_comments_total | 71 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-03-03T11:14:49Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.0.0

### Cloud or Self Hosted

Self Hosted (Source)

### Steps to reproduce

[图片]

报错：Uncaught (in promise) TimeoutError: Request timed out: POST http://localhost/console/api/workspaces/current/model-providers/langgenius/tongyi/tongyi
    at 3451-f3b01e497296e6f6.js:1:4366

无法配置模型apikey，导致整个流程无法使用

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-03-03T11:14:49Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Try https://github.com/langgenius/dify/issues/14736#issuecomment-2693905382 & https://github.com/langgenius/dify/issues/14682#issuecomment-2694019566

## 评论（展示 10 / 人工评论 71 / 全部 74，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-03-01T07:33:02Z`

@用户 我也遇到这个问题，新安装绑定了域名，但是提示500错误，如下图：

[图片]

同时，设置里面不能正常加载出模型供应商，点击市场的话地址是127...本地地址如下图：

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2025-03-01T07:39:56Z`

> @用户 我也遇到这个问题，新安装绑定了域名，但是提示500错误，如下图：
>
> [图片]
>
> 同时，设置里面不能正常加载出模型供应商，点击市场的话地址是127...本地地址如下图：
>
> [图片]

你这个应该是没做插件迁移安装

### 评论 3

- 作者角色：`community`
- 时间：`2025-03-14T09:15:00Z`

> [图片] 遇到同样的问题设置不了密钥，问题都没解决 怎么就把问题给关了，服了

我也是，
本地部署dify开代理调用api显示
[models] Connection Error, Request timed out.
必须得关掉代理使用。
昨天凌晨开代理可以用，今天开代理又不能用了

### 评论 4

- 作者角色：`community`
- 时间：`2025-03-14T09:56:23Z`

> > [图片] 遇到同样的问题设置不了密钥，问题都没解决 怎么就把问题给关了，服了
>
> 我也是， 本地部署dify开代理调用api显示 [models] Connection Error, Request timed out. 必须得关掉代理使用。 昨天凌晨开代理可以用，今天开代理又不能用了

解决了么？这个问题卡了我一天

### 评论 5

- 作者角色：`community`
- 时间：`2025-03-16T11:11:43Z`

api-1  | None of PyTorch, TensorFlow >= 2.0, or Flax have been found. Models won't be available and only tokenizers, configuration and file/data utilities can be used.
api-1  | 2025-03-16 11:07:17.612 INFO [MainThread] [utils.py:160] - NumExpr defaulting to 4 threads.
api-1  | 2025-03-16 11:07:26.568 WARNING [Dummy-1] [version.py:37] - Check update version error: HTTPSConnectionPool(host='updates.dify.ai', port=443): Max retries exceeded with url: /?current_version=0.15.3 (Caused by ProxyError('Unable to connect to proxy', NameResolutionError("<urllib3.connection.HTTPSConnection object at 0xe01f8049c3b0>: Failed to resolve 'hub-mirror.c.163.com' ([Errno -2] Name or service not known)"))).
api-1  | 2025-03-16 11:07:36.388 INFO [Dummy-2] [_base_client.py:1092] - Retrying request to /chat/completions in 0.481134 seconds
api-1  | 2025-03-16 11:07:47.653 ERROR [Dummy-3] [http_request.py:230] - HTTPSConnectionPool(host='dashscope.aliyuncs.com', port=443): Max retries exceeded with url: /api/v1/services/aigc/text-generation/generation (Caused by ProxyError('Unable to connect to proxy', NameResolutionError("<urllib3.connection.HTTPSConnection object at 0xe01f803e9e50>: Failed to resolve 'hub-mirror.c.163.com' ([Errno -2] Name or service not known)")))
api-1  | 2025-03-16 11:08:03.063 ERROR [Dummy-4] [http_request.py:230] - HTTPSConnectionPool(host='dashscope.aliyuncs.com', port=443): Max retries exceeded with url: /api/v1/services/aigc/text-generation/generation (Caused by ProxyError('Unable to connect to proxy', NameResolutionError("<urllib3.connection.HTTPSConnection object at 0xe01f803f5850>: Failed to resolve 'hub-mirror.c.163.com' ([Errno -2] Name or service not known)")))
@用户 我本地部署后一直遇到这个问题。无法配置apikey。 因为公司电脑不允许装dockerdestop。 我使用的mac+colima+部署的docker。

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-18T10:00:06Z`

The same issue, have been stuck for 2 days.
I'm using Dify1.0.1 on a client windows11, with Ollama running on a server.
Does anyone know if I can just roll back to earlier version Dify to solve it?

### 评论 7

- 作者角色：`community`
- 时间：`2025-03-18T10:00:44Z`

我已收到，谢谢

### 评论 8

- 作者角色：`community`
- 时间：`2025-03-19T09:30:18Z`

大家可以参考一下下面这个方法，我结合前面两个大佬的评论搞定了。服务器允许5001~5003端口通过，我不知道是哪个端口起作用了（可能是5003），都让他们通过了。
然后打开dify目录下的docker-compose.yml文件，将里面的web和plugin_daemon替换成下面的，然后重启docker+容器试试，api就能添加成功了。我测试的版本：1.0.0。
修改之后，无论开不开代理都可以添加成功。

修改的部分：

```

  # Frontend web application.
  web:
    image: langgenius/dify-web:1.0.0
    restart: always
    environment:
      CONSOLE_API_URL: ${CONSOLE_API_URL:-}
      APP_API_URL: ${APP_API_URL:-}
      SENTRY_DSN: ${WEB_SENTRY_DSN:-}
      NEXT_TELEMETRY_DISABLED: ${NEXT_TELEMETRY_DISABLED:-0}
      TEXT_GENERATION_TIMEOUT_MS: ${TEXT_GENERATION_TIMEOUT_MS:-60000}
      CSP_WHITELIST: ${CSP_WHITELIST:-}
      MARKETPLACE_API_URL: ${MARKETPLACE_API_URL:-https://marketplace.dify.ai}
      MARKETPLACE_URL: ${MARKETPLACE_URL:-https://marketplace.dify.ai}
      TOP_K_MAX_VALUE: ${TOP_K_MAX_VALUE:-}
      INDEXING_MAX_SEGMENTATION_TOKENS_LENGTH: ${INDEXING_MAX_SEGMENTATION_TOKENS_LENGTH:-}
      PM2_INSTANCES: ${PM2_INSTANCES:-2}
      # example: http://udify.app/api
      NEXT_PUBLIC_PUBLIC_API_PREFIX: https://your.domin.com/api
      # The API PREFIX for MARKETPLACE
      NEXT_PUBLIC_MARKETPLACE_API_PREFIX: https://marketplace.dify.ai/api/v1
      # The URL for MARKETPLACE
      NEXT_PUBLIC_MARKETPLACE_URL_PREFIX: https://marketplace.dify.ai
    labels:
      createdBy: "bt_apps"
    networks:
      - baota_net
```

```

  # plugin daemon
  plugin_daemon:
    image: langgenius/dify-plugin-daemon:0.0.3-local
    restart: always
    environment:
      # Use the shared environment variables.
      <<: *shared-api-worker-env
      HTTP_PROXY:    you proxy_host:port
      HTTPS_PROXY: you proxy_host:port
      PIP_INDEX_URL: 'https://mirrors.aliyun.com/pypi/simple/'
      PLUGIN_MAX_EXECUTION_TIMEOUT: 2400
      PYTHON_ENV_INIT_TIMEOUT: 640
      DB_DATABASE: ${DB_PLUGIN_DATABASE:-dify_plugin}
      SERVER_PORT: ${PLUGIN_DAEMON_PORT:-5002}
      SERVER_KEY: ${PLUGIN_DAEMON_KEY:-lYkiYYT6owG+71oLerGzA7GXCgOT++6ovaezWAjpCjf+Sjc3ZtU+qUEi}
      MAX_PLUGIN_PACKAGE_SIZE: ${PLUGIN_MAX_PACKAGE_SIZE:-52428800}
      PPROF_ENABLED: ${PLUGIN_PPROF_ENABLED:-false}
      DIFY_INNER_API_URL: ${PLUGIN_DIFY_INNER_API_URL:-http://api:5001}
      DIFY_INNER_API_KEY: ${INNER_API_KEY_FOR_PLUGIN:-QaHbTe77CtuXmsfyhR7+vRjI/+XbV1AaFy691iy+kGDv2Jvy0/eAh8Y1}
      PLUGIN_REMOTE_INSTALLING_HOST: ${PLUGIN_REMOTE_INSTALL_HOST:-0.0.0.0}
      PLUGIN_REMOTE_INSTALLING_PORT: ${PLUGIN_REMOTE_INSTALL_PORT:-5003}
      PLUGIN_WORKING_PATH: ${PLUGIN_WORKING_PATH:-/app/storage/cwd}
      FORCE_VERIFYING_SIGNATURE: ${FORCE_VERIFYING_SIGNATURE:-true}

    ports:
      - "${EXPOSE_PLUGIN_DEBUGGING_PORT:-5003}:${PLUGIN_DEBUGGING_PORT:-5003}"
    volumes:
      - ${APP_PATH}/plugin_daemon:/app/storage
    labels:
      createdBy: "bt_apps"
    networks:
      - baota_net

```

重启docker：
```
docker compose stop
docker compose up -d
```

重启容器：
我用的是宝塔面板里面的重启服务

### 评论 9

- 作者角色：`community`
- 时间：`2025-03-21T06:35:13Z`

在局域网无法上互联网的电脑上。在使用聊天助手时，知识检索的节点会报这个错，怎么解决
Run failed: [tongyi] Error: HTTPSConnectionPool(host='dashscope.aliyuncs.com', port=443): Max retries exceeded with url: /api/v1/services/rerank/text-rerank/text-rerank (Caused by NameResolutionError("<urllib3.connection.HTTPSConnection object at 0xffff6fbc2360>: Failed to resolve 'dashscope.aliyuncs.com' ([Errno -2] Name or service not known)"))

### 评论 10

- 作者角色：`community`
- 时间：`2025-03-24T09:17:39Z`

> @用户 我也遇到这个问题，新安装绑定了域名，但是提示500错误，如下图：
>
> [图片]
>
> 同时，设置里面不能正常加载出模型供应商，点击市场的话地址是127... 本地地址如下图：
>
> [图片]

我遇到并解决了这个问题，我是因为web目录下.env.local文件缺少NEXT_PUBLIC_MARKETPLACE_API_PREFIX=https://marketplace.dify.ai/api/v1
# The URL for MARKETPLACE
NEXT_PUBLIC_MARKETPLACE_URL_PREFIX=https://marketplace.dify.ai这两个配置，添加后重启web服务，模型供应商显示正常
