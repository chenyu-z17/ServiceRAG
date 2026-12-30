---
ticket_id: DFY-ISSUE-9741
title: Where is 'Answer' node?
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/9741
topic: workflow
status: closed
state_reason: completed
labels:
- 🙋‍♂️ question
created_at: '2024-10-23T14:45:18Z'
closed_at: '2024-10-23T15:43:56Z'
comments_total: 52
human_comments_total: 27
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2024-10-23T15:43:56Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Where is 'Answer' node?

> 脱敏历史工单 · `DFY-ISSUE-9741` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-9741` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/9741> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🙋‍♂️ question` |
| created_at | `2024-10-23T14:45:18Z` |
| closed_at | `2024-10-23T15:43:56Z` |
| comments_total | 52 |
| human_comments_total | 27 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2024-10-23T15:43:56Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

v0.10.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

[图片]

Perhaps there are some issues (or new usage methods) that have appeared in the workflow, I am unable to find the 'Answer node', and images/LLM responses cannot be displayed.

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2024-10-23T15:43:56Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> This is workflow, it does not have an `answer` node. Please read the docs.

## 评论（展示 10 / 人工评论 27 / 全部 52，已截断）

### 评论 1

- 作者角色：`maintainer`
- 时间：`2024-10-23T15:43:56Z`

This is workflow, it does not have an `answer` node. Please read the docs.

### 评论 2

- 作者角色：`community`
- 时间：`2024-10-23T23:40:20Z`

> This is workflow, it does not have an `answer` node. Please read the docs.

明白了，聊天助手的工作流中有，一般的工作流中没

### 评论 3

- 作者角色：`community`
- 时间：`2025-05-26T09:56:50Z`

@用户 dosu，请帮我找一下，内容审查设置，这个功能的API应该如何开发？最关键的问题是，这个功能的API到底要求符合什么样的规范？他的传参是什么？（例如是不是query）有没有相关文档？

### 评论 4

- 作者角色：`community`
- 时间：`2025-06-29T12:49:54Z`

@用户 dosu，能否帮我找一下，在chatflow中，当我上传了一个文件，我如何找到文件的精确地址？因为我的后续流程中需要在python或者Agent中引用这个文件的数据

### 评论 5

- 作者角色：`community`
- 时间：`2025-12-02T13:40:45Z`

@用户 dosu，我遇到了新的问题：dify的chatflow，遇到了这样一种情况：就是在正常flow中，上一个节点是agent，最后一个节点是内容回复。但是在运行测试的时候，大语言模型的内容是一次性弹出来的，而不是streaming样式一个一个字弹出来的

### 评论 6

- 作者角色：`community`
- 时间：`2025-12-03T09:06:47Z`

@用户 我现在使用的是1.7.2这个版本，请为我推荐，在生产高并发环境下，我们的env和docker compose.yml应该如何设置，尤其是在较长workflow中，各个节点的并发。（我经常使用的节点为http和code）

### 评论 7

- 作者角色：`community`
- 时间：`2025-12-11T01:33:17Z`

@用户 在dify的chatflow中，具体在llm节点，当知识库中的召回内容中包含前端的html代码，如：<strong>，则llm节点的回复会将这些格式洗掉，有没有办法避免呢？提示词似乎是无效的

### 评论 8

- 作者角色：`community`
- 时间：`2025-12-11T02:06:27Z`

@用户 外接知识库（如外接milvus）也会有这个问题吗？我观察chatflow中，在llm节点之前，<>都是存在的，但是llm节点的输出就会一律过滤

### 评论 9

- 作者角色：`community`
- 时间：`2025-12-11T02:24:26Z`

@用户 但是为什么我在api后端调用的时候，也没看到<>的保存呢，我在系统提示词中让大模型原封不动的输出知识库内容，他回复的内容（api后端角度，无论是Streaming还是blocking）都没有<>

### 评论 10

- 作者角色：`community`
- 时间：`2025-12-17T08:03:36Z`

#dosu dosu，这是怎么回事？ 在插件刚刚安装好，但是配置的时候无法成功配置，log显示：

plugin_daemon-1  | /usr/local/go/src/runtime/signal_unix.go:917 (0x477188)
plugin_daemon-1  | /app/internal/core/plugin_manager/local_runtime/stdio.go:85 (0xdbf0b2)
plugin_daemon-1  | /app/internal/core/plugin_manager/local_runtime/io.go:16 (0xdbca1a)
plugin_daemon-1  | /app/internal/core/plugin_daemon/generic.go:27 (0xfda4d6)
plugin_daemon-1  | /app/internal/core/plugin_daemon/model.gen.go:161 (0x1008dab)
plugin_daemon-1  | /app/internal/service/model.gen.go:210 (0x1008d92)
plugin_daemon-1  | /app/internal/service/base_sse.go:116 (0x1013cfa)
plugin_daemon-1  | /app/internal/service/base_sse.go:44 (0x1013f5e)
plugin_daemon-1  | /app/internal/service/base_sse.go:114 (0x1013c44)
plugin_daemon-1  | /app/internal/service/model.gen.go:208 (0x1008d51)
plugin_daemon-1  | /app/internal/server/controllers/model.gen.go:163 (0x1ec7fa8)
plugin_daemon-1  | /app/internal/server/controllers/base.go:53 (0x103de1b)
plugin_daemon-1  | /app/internal/server/controllers/base.go:31 (0x103e281)
plugin_daemon-1  | /app/internal/server/controllers/base.go:37 (0x103dd35)
plugin_daemon-1  | /app/internal/server/controllers/model.gen.go:160 (0x1ec7ef3)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
plugin_daemon-1  | /app/internal/server/middleware.go:170 (0x1ecaa33)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
plugin_daemon-1  | /app/internal/server/middleware.go:97 (0x1ecaad3)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
plugin_daemon-1  | /app/internal/server/middleware.go:66 (0x1ecedb1)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
api-1            | 2025-12-17 08:01:36.862 DEBUG [Dummy-1] [connectionpool.py:544] - http://plugin_daemon:5002 "POST /plugin/70831067-834c-49ba-a7ed-82ac18050173/dispatch/model/schema HTTP/1.1" 500 0
plugin_daemon-1  | /app/internal/server/controllers/health_check.go:28 (0x1eceaa4)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
plugin_daemon-1  | /app/internal/server/middleware.go:24 (0x1eca1b4)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf8896a)
plugin_daemon-1  | /app/internal/server/controllers/health_check.go:20 (0x1ecea44)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf964ce)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/recovery.go:102 (0xf964bb)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf95604)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/logger.go:249 (0xf955eb)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 (0xf949f1)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/gin.go:633 (0xf94460)
plugin_daemon-1  | /go/pkg/mod/github.com/gin-gonic/gin@用户/gin.go:589 (0xf93f91)
plugin_daemon-1  | /usr/local/go/src/net/ht
...[已截断]
