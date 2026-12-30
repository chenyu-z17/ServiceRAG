---
ticket_id: DFY-ISSUE-12216
title: error when using the "http request" node, with the uploaded file larger than
  900KB
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/12216
topic: workflow
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2024-12-30T08:56:49Z'
closed_at: '2025-02-27T11:04:32Z'
comments_total: 18
human_comments_total: 14
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-01-21T06:33:33Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# error when using the "http request" node, with the uploaded file larger than 900KB

> 脱敏历史工单 · `DFY-ISSUE-12216` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-12216` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/12216> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2024-12-30T08:56:49Z` |
| closed_at | `2025-02-27T11:04:32Z` |
| comments_total | 18 |
| human_comments_total | 14 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-01-21T06:33:33Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.14.2

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

# Problem
It seems that when dify's HTTP request uploads a file, with the file larger than about 800KB, it will not be able to send the file successfully.
I have already modified several parameters, such as:

`MAX_VARIABLE_SIZE=2048000   not 204800`,
`WORKFLOW_FILE_UPLOAD_LIMIT=50 not 10`,
```
# HTTP request node in workflow configuration
HTTP_REQUEST_NODE_MAX_BINARY_SIZE=10485760000 not 10485760
HTTP_REQUEST_NODE_MAX_TEXT_SIZE=1048576000 not 1048576
```
` NGINX_CLIENT_MAX_BODY_SIZE=200M not 15M`

However, These modifications are not helpful

# preparation
I use the workflow to deal with pdf, whose first step is OCR.
I have completed the OCR backend and all services run normally.
I tested the OCR backend service with some files with size from 100KB to 25MB. Some records are shown below.

SUCCESS with 927KB
[图片]

SUCCESS with myfilename_test.pdf 5566KB
[图片]

# work in DIFY
BUT In DIFY
1. the file is  small, like 136KB.
the success requests is like this:
[图片]

2. the file is  larger, like 900KB. ERROR OCCURS.
but when the file is larger than 900KB, the error happened, like Picture ERROR01

Picture ERROR01 (927KB)
[图片]

but when the file is 5566KB, the error happened, like Picture ERROR02

Picture ERROR02 (5566KB)
[图片]

The errors log is like ：
```
10.14.121.217 - - [30/Dec/2024 16:18:53] "POST /local_ocr HTTP/1.1" 400 -
10.14.121.217 - - [30/Dec/2024 16:18:53] "POST /local_ocr HTTP/1.1" 400 -
```
and:
I debug the backend with the files for Picture ERROR01 and Picture ERROR02.  The errors occur at :
```
@用户('/local_ocr', methods=['POST'])
def local_ocr():

    file_data = request.get_data()
    if not file_data:
        flash('No file data provided')
        return redirect(request.url)
        ......
```
error occurs at `file_data = request.get_data()`,with `request.get_data()` log:
```
# request.get_data()
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/home/skl_code/anaconda3/envs/minerU/lib/python3.10/site-packages/werkzeug/wrappers/request.py", line 419, in get_data
    rv = self.stream.read()
  File "/home/skl_code/anaconda3/envs/minerU/lib/python3.10/site-packages/werkzeug/wsgi.py", line 577, in readall
    data = self.read(1024 * 64)
  File "/home/skl_code/anaconda3/envs/minerU/lib/python3.10/site-packages/werkzeug/wsgi.py", line 562, in readinto
    self.on_disconnect()
  File "/home/skl_code/anaconda3/envs/minerU/lib/python3.10/site-packages/werkzeug/wsgi.py", line 499, in on_disconnect
    raise ClientDisconnected()
werkzeug.exceptions.ClientDisconnected: 400 Bad Request: The browser (or proxy) sent a request that this server could not understand.
```
The log indicates that the backend did not receive the file at all！！！

### ✔️ Expected Behavior

the https request should be successful with files larger than 800KB

### ❌ Actual Behavior

the https request failed with `Server disconnected without sending a response.`  Because the server did not receive the correct file at all. I can conclude that this is a problem with dify, because the same https request can be successful when the file is small.

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-01-21T06:33:33Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > @用户 @用户 I also failed to run this module today because the 'File ->URL' variable is empty. Specifically, when a file is uploaded, the 'File ->URL' variable itself has a value, but it cannot be passed during transmission. I also have this situation now. But when I tested a few days ago, it ran normally and the variable was passed correctly. I don't know how to fix. @用户
>
> You can reference this discussion: #10687.

## 评论（展示 10 / 人工评论 14 / 全部 18，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2024-12-30T09:05:10Z`

@用户 But I have changed the `NGINX_CLIENT_MAX_BODY_SIZE=200M` and 
``` 
# Upload image file size limit, default 10M.
UPLOAD_IMAGE_FILE_SIZE_LIMIT=100
# Upload video file size limit, default 100M.
UPLOAD_VIDEO_FILE_SIZE_LIMIT=1000
# Upload audio file size limit, default 50M.
UPLOAD_AUDIO_FILE_SIZE_LIMIT=500```

```
### 评论 2

- 作者角色：`community`
- 时间：`2024-12-31T02:01:06Z`

@用户  I have changed the `NGINX_CLIENT_MAX_BODY_SIZE=200M` and `UPLOAD_FILE_SIZE_LIMIT= 150MB` in `.env` and run 
```
docker-compose down
docker-compose up --build -d
```

But nothing changed. This suggestion doesn't seem to work.

### 评论 3

- 作者角色：`community`
- 时间：`2025-01-10T08:23:50Z`

> > @用户 Did you solve the problem? I encountered the same issue.
> 
> After conducting so many tests, I believe that the design of the HTTPS request node is a problem with this issue(maybe my opinion is wrong, but faor me, I cannot solve this problem ). So I changed my strategy. HTTPS requests themselves can be completed through Python code, so I created a code node to accomplish the task.
> 
> If you want something about my ecxperience, you can contact me, because some of the code involves privacy.

Absolutely. How did you pass file variable to python code node? In my version of dify, "Code" node doesn't support passing "File" object  as an argument in python function.

### 评论 4

- 作者角色：`community`
- 时间：`2025-01-10T09:19:54Z`

@用户  Here is the key process.
[图片]

### 评论 5

- 作者角色：`community`
- 时间：`2025-01-10T10:29:41Z`

@用户 As far as I know, this "File->url" variable just pass an empty string "" in version 14.2 (and 15.0).

Is that the same case on your side?

### 评论 6

- 作者角色：`community`
- 时间：`2025-01-11T14:22:30Z`

@用户 Did you solve the problem? I encountered the same issue.

### 评论 7

- 作者角色：`community`
- 时间：`2025-01-12T03:03:33Z`

> @用户 As far as I know, this "File->url" variable just pass an empty string "" in version 14.2 (and 15.0).
> 
> Is that the same case on your side?

I have the same problem.

### 评论 8

- 作者角色：`community`
- 时间：`2025-01-12T06:53:49Z`

@用户 @用户  
I also failed to run this module today because the 'File ->URL' variable is empty. Specifically, when a file is uploaded, the 'File ->URL' variable itself has a value, but it cannot be passed during transmission. 
I also have this situation now. But when I tested a few days ago, it ran normally and the variable was passed correctly. I don't know   how to fix. @用户

### 评论 9

- 作者角色：`maintainer`
- 时间：`2025-01-21T06:33:33Z`

> @用户 @用户 I also failed to run this module today because the 'File ->URL' variable is empty. Specifically, when a file is uploaded, the 'File ->URL' variable itself has a value, but it cannot be passed during transmission. I also have this situation now. But when I tested a few days ago, it ran normally and the variable was passed correctly. I don't know how to fix. @用户

You can reference this discussion: #10687.

### 评论 10

- 作者角色：`community`
- 时间：`2025-03-05T08:46:31Z`

Is this issue fixed? I found that it is still not working when uploading files bigger than 1MB in http request node. The version is 0.15.3.

[图片]
