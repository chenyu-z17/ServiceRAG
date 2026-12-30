---
ticket_id: DFY-ISSUE-27671
title: 'Knowledge Pipeline Checklist: This step is not connected to anything'
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/27671
topic: knowledge_base
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-10-30T16:45:51Z'
closed_at: '2025-11-03T01:45:39Z'
comments_total: 26
human_comments_total: 22
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-12-04T04:05:47Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Knowledge Pipeline Checklist: This step is not connected to anything

> 脱敏历史工单 · `DFY-ISSUE-27671` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-27671` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/27671> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-10-30T16:45:51Z` |
| closed_at | `2025-11-03T01:45:39Z` |
| comments_total | 26 |
| human_comments_total | 22 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-12-04T04:05:47Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

v1.10.0-rc1

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

1. Go to knowledge section
2. Create from knowledge pipeline
3. Pulling nodes File, Doc Extrator, General Chunker, Knowledge Base
4. Connect them together

[图片]

### ✔️ Expected Behavior

No error in checklist, able to save and publish

### ❌ Actual Behavior

Checklist alert: This step is not connected to anything
Unable to publish knowledge pipeline

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-12-04T04:05:47Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Upgraded to version 1.10.1, my issue has been resolved.

## 评论（展示 10 / 人工评论 22 / 全部 26，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-10-30T16:56:00Z`

@用户, the data source has added to the pipe as the start node. It is able to perform the test run end to end.

### 评论 2

- 作者角色：`community`
- 时间：`2025-10-30T17:00:27Z`

@用户
Test run is fine.
[图片]

Error still comes up mentioning "This step is not connected to anything" when click publish.

[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2025-11-24T11:10:56Z`

I found a temporary solution to the issue. As mentioned in #28352 , "The fix was merged in PR #28203  and will be included in any version released after 2025-11-14," so this problem is expected to be resolved in the next release version. For those using Docker, my temporary workaround is to change the versions of `dify-api` and `dify-web` in `docker-compose.yaml` to versions after `1.10.0`, for example, changing them to `langgenius/dify-api:main` and `langgenius/dify-api:main`.

### 评论 4

- 作者角色：`community`
- 时间：`2025-11-25T02:43:42Z`

@用户  thanks. this one works for me.

### 评论 5

- 作者角色：`community`
- 时间：`2025-11-25T04:04:35Z`

same problem on Version 1.10.0, eagerly awaited the release of the next version...

### 评论 6

- 作者角色：`community`
- 时间：`2025-11-26T09:56:49Z`

> I found a temporary solution to the issue. As mentioned in [#28352](https://github.com/langgenius/dify/issues/28352) , "The fix was merged in PR [#28203](https://github.com/langgenius/dify/pull/28203) and will be included in any version released after 2025-11-14," so this problem is expected to be resolved in the next release version. For those using Docker, my temporary workaround is to change the versions of and in to versions after , for example, changing them to and .`dify-api``dify-web``docker-compose.yaml``1.10.0``langgenius/dify-api:main``langgenius/dify-api:main`

升级之后上传文件就会报错
After the upgrade, uploading files results in an error.

Context:

   service: fs

   path: upload_files/a8eb4f94-7bef-4513-84ac-b9be6c571d95/9aa89c89-8f54-49e5-854e-2613281cf801.pdf

Source:

   Permission denied (os error 13)

### 评论 7

- 作者角色：`community`
- 时间：`2025-11-27T07:39:51Z`

Dify version
v1.10.0

After upgrading to langgenius/dify-api:main   and langgenius/dify-web:main, an error occurs when uploading files:

2025/11/27 15:36:392025-11-27 07:36:39,129.129 DEBUG [Dummy-291] [ext_request_logging.py:28] - Received Request GET -> /files/7195a25b-0507-4798-9c67-2234dc11fe23/file-preview
2025/11/27 15:36:392025-11-27 07:36:39,132.132 DEBUG [Dummy-291] [ext_request_logging.py:50] - Response 200 OK application/octet-stream
2025/11/27 15:36:392025-11-27 07:36:39,133.133 DEBUG [Dummy-291] [opendal_storage.py:67] - file upload_files/ed2fe7fc-6513-41e5-a273-d93938f97973/4caccdcd-438a-4362-97f0-341dc603eae4.md loaded as stream
2025/11/27 15:36:392025-11-27 07:36:39,229.229 DEBUG [Dummy-292] [ext_request_logging.py:36] - Received Request POST -> /inner/api/upload/file/request, Request Body:
2025/11/27 15:36:39{
2025/11/27 15:36:39  "tenant_id": "ed2fe7fc-6513-41e5-a273-d93938f97973",
2025/11/27 15:36:39  "user_id": "e8791862-c9e0-43e1-91a1-379f6e6983d3",
2025/11/27 15:36:39  "type": "upload_file",
2025/11/27 15:36:39  "filename": "35ce4aa9-a5aa-4f95-9cd7-73685577871f..png",
2025/11/27 15:36:39  "mimetype": "image/png"
2025/11/27 15:36:39}
2025/11/27 15:36:392025-11-27 07:36:39,239.239 DEBUG [Dummy-292] [ext_request_logging.py:60] - Response 200 OK application/json, Response Body:
2025/11/27 15:36:39{
2025/11/27 15:36:39  },
2025/11/27 15:36:39  "error": ""
2025/11/27 15:36:39}
2025/11/27 15:36:392025-11-27 07:36:39,325.325 DEBUG [Dummy-293] [ext_request_logging.py:28] - Received Request POST -> /files/upload/for-plugin
2025/11/27 15:36:392025-11-27 07:36:39,364.364 ERROR [Dummy-293] [app.py:875] - Exception on /files/upload/for-plugin [POST]
2025/11/27 15:36:39Traceback (most recent call last):
2025/11/27 15:36:39  File "/app/api/.venv/lib/python3.12/site-packages/flask/app.py", line 917, in full_dispatch_request
2025/11/27 15:36:39    rv = self.dispatch_request()
2025/11/27 15:36:39         ^^^^^^^^^^^^^^^^^^^^^^^
2025/11/27 15:36:39  File "/app/api/.venv/lib/python3.12/site-packages/flask/app.py", line 902, in dispatch_request
2025/11/27 15:36:39    return self.ensure_sync(self.view_functions[rule.endpoint])(**view_args)  # type: ignore[no-any-return]
2025/11/27 15:36:39           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
2025/11/27 15:36:39  File "/app/api/.venv/lib/python3.12/site-packages/flask_restx/api.py", line 404, in wrapper
2025/11/27 15:36:39    resp = resource(*args, **kwargs)
2025/11/27 15:36:39           ^^^^^^^^^^^^^^^^^^^^^^^^^
2025/11/27 15:36:39  File "/app/api/.venv/lib/python3.12/site-packages/flask/views.py", line 110, in view
2025/11/27 15:36:39    return current_app.ensure_sync(self.dispatch_request)(**kwargs)  # type: ignore[no-any-return]
2025/11/27 15:36:39           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
2025/11/27 15:36:39  File "/app/api/.venv/lib/python3.12/site-packages/flask_restx/resource.py", line 41, in dispatch_request
2025/11/27
...[已截断]

### 评论 8

- 作者角色：`community`
- 时间：`2025-12-01T09:14:39Z`

> Dify 版本 v1.10.0
>
> 在升级到 langgenius/dify-api:main 和 langgenius/dify-web:main 后，上传文件时出现错误：
>
> 2025/11/27 15:36:392025-11-27 07:36:39,129.129 DEBUG [Dummy-291] [ext_request_logging.py:28] - 收到请求 GET -> /files/7195a25b-0507-4798-9c67-2234dc11fe23/file-preview2025/11/27 15:36:392025-11-27 07:36:39,132.132 DEBUG [Dummy-291] [ext_request_logging.py:50] - 响应 200 OK application/octet-stream2025/11/27 15:36:392025-11-27 07:36:39,133.133 DEBUG [Dummy-291] [opendal_storage.py:67] - 文件 upload_files/ed2fe7fc-6513-41e5-a273-d93938f97973/4caccdcd-438a-4362-97f0-341dc603eae4.md 作为流加载2025/11/27 15:36:392025-11-27 07:36:39,229.229 DEBUG [Dummy-292] [ext_request_logging.py:36] - 收到请求 POST -> /inner/api/upload/file/request，请求体： 2025/11/27 15:36:39{ 2025/11/27 15:36:39 "tenant_id": "ed2fe7fc-6513-41e5-a273-d93938f97973", 2025/11/27 15:36:39 "user_id": "e8791862-c9e0-43e1-91a1-379f6e6983d3", 2025/11/27 15:36:39 "type": "upload_file", 2025/11/27 15:36:39 "filename": "35ce4aa9-a5aa-4f95-9cd7-73685577871f..png", 2025/11/27 15:36:39 "mimetype": "image/png" 2025/11/27 15:36:39}2025/11/27 15:36:392025-11-27 07:36:39,239.239 调试 [Dummy-292] [ext_request_logging.py:60] - 响应 200 OK application/json, 响应体: 2025/11/27 15:36:39{ 2025/11/27 15:36:39 }, 2025/11/27 15:36:39 "error": "" 2025/11/27 15:36:39}2025/11/27 15:36:392025-11-27 07:36:39,325.325 调试 [Dummy-293] [ext_request_logging.py:28] - 收到请求 POST -> /files/upload/for-plugin2025/11/27 15:36:392025-11-27 07:36:39,364.364 错误 [Dummy-293] [app.py:875] - /files/upload/for-plugin [POST] 上的异常2025/11/27 15:36:39回溯（最近的调用最后一次）：2025/11/27 15:36:39 文件 "/app/api/.venv/lib/python3.12/site-packages/flask/app.py"，第 917 行，在 full_dispatch_request 中 2025/11/27 15:36:39 rv = self.dispatch_request() 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^^^2025/11/27 15:36:39 文件 "/app/api/.venv/lib/python3.12/site-packages/flask/app.py"，第 902 行，在 dispatch_request 中2025/11/27 15:36:39 返回 self.ensure_sync(self.view_functions[rule.endpoint])(**view_args) # type: ignore[no-any-return] 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^2025/11/27 15:36:39 文件 "/app/api/.venv/lib/python3.12/site-packages/flask_restx/api.py"，第 404 行，在 wrapper 中 2025/11/27 15:36:39 resp = resource(*args, **kwargs) 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^^^^^2025/11/27 15:36:39 文件 "/app/api/.venv/lib/python3.12/site-packages/flask/views.py"，第 110 行，在 view 中2025/11/27 15:36:39 返回 current_app.ensure_sync(self.dispatch_request)(**kwargs) # 类型: 忽略[无任何返回] 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ 2025/11/27 15:36:39 文件 "/app/api/.venv/lib/python3.12/site-packages/flask_restx/resource.py"，第 41 行，在 dispatch_request 中 2025/11/27 15:36:39 resp = meth(*args, **kwargs) 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^ 2025/11/27 15:36:39 文件 "/app/api/controllers/console/wraps.py"，第 220 行，在 decorated 中2025/11/27 15:36:39 返回视图(*args, **kwargs) 2025/11/27 15:36:39 ^^^^^^^^^^^^^^^^^^^^^2025/11/27 15:36:39 文件 "/app/a
...[已截断]

### 评论 9

- 作者角色：`community`
- 时间：`2025-12-01T14:01:28Z`

@用户 @用户  Upgrade to langgenius/dify-api:1.10.1 && langgenius/dify-web:1.10.1
see if that helps. I tried upload txt, md, docx, pdf. so far it works.

### 评论 10

- 作者角色：`community`
- 时间：`2025-12-04T04:05:47Z`

Upgraded to version 1.10.1, my issue has been resolved.
