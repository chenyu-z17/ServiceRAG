---
ticket_id: DFY-ISSUE-20445
title: Plugin Installation Fails with "record not found" and "plugin not found" Errors
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/20445
topic: plugin
status: closed
state_reason: completed
labels: []
created_at: '2025-05-29T10:43:09Z'
closed_at: '2025-05-29T15:30:48Z'
comments_total: 29
human_comments_total: 28
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-05-29T12:32:49Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Plugin Installation Fails with "record not found" and "plugin not found" Errors

> 脱敏历史工单 · `DFY-ISSUE-20445` · 主题 `plugin` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-20445` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/20445> |
| topic | `plugin` |
| status | `closed` |
| state_reason | `completed` |
| labels | 无 |
| created_at | `2025-05-29T10:43:09Z` |
| closed_at | `2025-05-29T15:30:48Z` |
| comments_total | 29 |
| human_comments_total | 28 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-05-29T12:32:49Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.4.1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

**Description**:
When attempting to install a new plugin, the system throws the following errors:
1. Database query fails with `record not found`.
2. Final error: `PluginDaemonInternalServerError: plugin not found`.

[图片]

[图片]

**Log Snippet**:
```
plugin_daemon-1  | 2025/05/29 10:22:09 /app/internal/db/executor.go:259 record not found
plugin_daemon-1  | [0.526ms] [rows:0] SELECT * FROM "plugin_declarations" WHERE plugin_unique_identifier = 'langgenius/x:0.0.9@用户' ORDER BY "plugin_declarations"."id" LIMIT 1
plugin_daemon-1  | 2025/05/29 10:22:09 factory.go:28: [ERROR]PluginDaemonInternalServerError: plugin not found
plugin_daemon-1  | goroutine 326 [running]:
plugin_daemon-1  | runtime/debug.Stack()
plugin_daemon-1  | 	/usr/local/go/src/runtime/debug/stack.go:26 +0x5e
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/types/exception.InternalServerError({0x2725f40, 0x3aa2fb0})
plugin_daemon-1  | 	/app/internal/types/exception/factory.go:27 +0x27
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/service.InstallPluginFromIdentifiers(0xc0001d8f08, {0xc002337aad, 0x24}, {0xc0021a6010, 0x1, 0x1}, {0xc0028c8835, 0xb}, {0xc000f61c50, 0x1, ...})
plugin_daemon-1  | 	/app/internal/service/install_plugin.go:333 +0x1ed
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/server.(*App).pluginManagementGroup.InstallPluginFromIdentifiers.func3.1({{0xc002337aad, 0x24}, {0xc0021a6010, 0x1, 0x1}, {0xc0028c8835, 0xb}, {0xc000f61c50, 0x1, 0x1}})
plugin_daemon-1  | 	/app/internal/server/controllers/plugins.go:136 +0x196
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/server/controllers.BindRequest[...](0xc0002ec800, 0xc000c35020)
plugin_daemon-1  | 	/app/internal/server/controllers/base.go:31 +0x23c
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/server.(*App).pluginManagementGroup.InstallPluginFromIdentifiers.func3(0xc0002ec800)
plugin_daemon-1  | 	/app/internal/server/controllers/plugins.go:115 +0x74
plugin_daemon-1  | github.com/gin-gonic/gin.(*Context).Next(0xc0002ec800)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185 +0x2b
plugin_daemon-1  | github.com/langgenius/dify-plugin-daemon/internal/server.(*App).pluginGroup.CheckingKey.func1(0xc0002ec800)
plugin_daemon-1  | 	/app/internal/server/middleware.go:24 +0x95
plugin_daemon-1  | github.com/gin-gonic/gin.(*Context).Next(...)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185
plugin_daemon-1  | github.com/gin-gonic/gin.CustomRecoveryWithWriter.func1(0xc0002ec800)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/recovery.go:102 +0x6f
plugin_daemon-1  | github.com/gin-gonic/gin.(*Context).Next(...)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185
plugin_daemon-1  | github.com/gin-gonic/gin.LoggerWithConfig.func1(0xc0002ec800)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/logger.go:249 +0xe5
plugin_daemon-1  | github.com/gin-gonic/gin.(*Context).Next(...)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/context.go:185
plugin_daemon-1  | github.com/gin-gonic/gin.(*Engine).handleHTTPRequest(0xc00081a4e0, 0xc0002ec800)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/gin.go:633 +0x892
plugin_daemon-1  | github.com/gin-gonic/gin.(*Engine).ServeHTTP(0xc00081a4e0, {0x2753b50, 0xc001e58fc0}, 0xc00016d040)
plugin_daemon-1  | 	/go/pkg/mod/github.com/gin-gonic/gin@用户/gin.go:589 +0x1b2
plugin_daemon-1  | net/http.serverHandler.ServeHTTP({0x2746e28?}, {0x2753b50?, 0xc001e58fc0?}, 0x6?)
plugin_daemon-1  | 	/usr/local/go/src/net/http/server.go:3210 +0x8e
plugin_daemon-1  | net/http.(*conn).serve(0xc00074f680, {0x2757630, 0xc0008d04b0})
plugin_daemon-1  | 	/usr/local/go/src/net/http/server.go:2092 +0x5d0
plugin_daemon-1  | created by net/http.(*Server).Serve in goroutine 69
plugin_daemon-1  | 	/usr/local/go/src/net/http/server.go:3360 +0x485
```

**Attempted Solutions**:
- Updated Dify and plugin system.
- Reinstalled the plugin.
- Changed PyPI source (tried both custom mirrors and the official PyPI source).
  [图片]
- Tried installing other uninstalled plugins.

None worked.

### ✔️ Expected Behavior

The plugin should install and function normally.

### ❌ Actual Behavior

not work

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-05-29T12:32:49Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> https://pypi.org/project/dify_plugin/#history Maybe you need to update the sdk version in the tool.

## 评论（展示 10 / 人工评论 28 / 全部 29，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-05-29T11:37:04Z`

**Follow-up Note**:
I forgot to mention an important detail:

- This issue **first appeared in v1.4.0** without any manual changes (it worked fine before but suddenly failed today).
- I upgraded to **v1.4.1** assuming it was a version bug, but the problem persists.

### 评论 2

- 作者角色：`maintainer`
- 时间：`2025-05-29T12:32:49Z`

https://pypi.org/project/dify_plugin/#history Maybe you need to update the sdk version in the tool.

### 评论 3

- 作者角色：`community`
- 时间：`2025-05-30T01:23:28Z`

> > I also encountered a similar issue. When installing the antv/visualization:0.1.2 plugin, an error "plugin not found" occurred.
> >
> > 1. The unique identifier of the plugin when I installed it was:
> >    {"plugin_unique_identifiers":["antv/visualization:0.1.2@用户"]}.
> > 2. I downloaded the installation package through the plugin identifier:
> >    https://marketplace.dify.ai/api/v1/plugins/download?unique_identifier=antv/visualization:0.1.2@用户
> >    I obtained the plugin package installation file and called the /install/upload/package interface in the plugin_daemon service.
> > 3. In the plugin_daemon service, it was found that the unique identifier of the plugin in the decompressed installation package changed to visualization:0.1.2@用户, resulting in the "plugin not found" error.
> >
> > I believe this is the cause of the problem. Why did the unique identifier of the plugin change?
>
> have you fixed?

yes,[RockChinQ](https://github.com/RockChinQ) have fixed it .

### 评论 4

- 作者角色：`community`
- 时间：`2025-05-30T02:15:44Z`

@用户  9点多可以的，我刚才10点的时候又试了一下，突然又不可以了

[图片]

### 评论 5

- 作者角色：`community`
- 时间：`2025-06-03T03:50:17Z`

> @用户 Sorry for confusing you. The jina plugin in my screenshot is the langgenius/jina_tool. And the langgenius/jina plugin is broken, as I verified earlier. You don't have to re-pull any images, this is only the problem of the marketplace. If you are still facing this problem, you can try uninstall the plugin and reinstall again.

still not works
```
plugin_daemon-1  | 2025/06/03 03:45:38 /app/internal/db/executor.go:259 record not found
plugin_daemon-1  | [0.238ms] [rows:0] SELECT * FROM "plugin_declarations" WHERE plugin_unique_identifier = 'langgenius/gitee_ai:0.1.2@用户' ORDER BY "plugin_declarations"."id" LIMIT 1
plugin_daemon-1  | 2025/06/03 03:45:38 factory.go:28: [ERROR]PluginDaemonInternalServerError: plugin not found
```

### 评论 6

- 作者角色：`community`
- 时间：`2025-06-06T03:21:10Z`

@用户 I'm the newly installed dify today. still not works. #1048
yahoo 0.0.4

### 评论 7

- 作者角色：`community`
- 时间：`2025-06-06T03:23:41Z`

@用户 Which plugin? The detailed error message?

### 评论 8

- 作者角色：`community`
- 时间：`2025-06-06T03:26:29Z`

@用户 yahoo 0.0.4, detailed error message see https://github.com/langgenius/dify-official-plugins/issues/1048

### 评论 9

- 作者角色：`community`
- 时间：`2025-06-11T13:17:59Z`

Did this change again with the release of 1.4.2 ?
I'm trying to install the exetension "cron".
During installation, the payload SHA is: e3d74f6ce8a285c5ae809e92ed7b309baeb81ea814a36dd8729cbf1faf046c0a
The package downloaded has SHA: a9928058ac7e1f428f0166fb937ce77e4f193a14c7aecfcffd1e4923a32cfd4f

### 评论 10

- 作者角色：`community`
- 时间：`2025-06-11T13:42:56Z`

@用户 I have to apologize, but while we were re-signing all versions of all plugins, few plugins may not be updated successfully due to network error or other problems. I've just updated the `yt-koike/cron` plugin, it ok now.

[图片]
