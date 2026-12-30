---
ticket_id: DFY-ISSUE-4463
title: After importing a third-party library into the Python sandbox container, the
  execution results are inconsistent between the container and the web interface
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/4463
topic: workflow
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2024-05-17T02:22:22Z'
closed_at: '2024-11-26T06:05:02Z'
comments_total: 39
human_comments_total: 32
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2024-11-26T06:05:02Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# After importing a third-party library into the Python sandbox container, the execution results are inconsistent between the container and the web interface

> 脱敏历史工单 · `DFY-ISSUE-4463` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-4463` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/4463> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2024-05-17T02:22:22Z` |
| closed_at | `2024-11-26T06:05:02Z` |
| comments_total | 39 |
| human_comments_total | 32 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2024-11-26T06:05:02Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.6.8

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

1.I successfully imported the third-party Python library 'mysql-connector-python' into the sandbox container, and the execution of 'import mysql.connector' was successful.
[图片]

2.However, when executing the script in the web interface, the prompt states 'in ModuleNotFoundError: No module named 'mysql' error'
[图片]

'dify-api' and 'sandbox' are network-connected, and the corresponding .py files will be generated within the sandbox container.
[图片]

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2024-11-26T06:05:02Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> https://github.com/langgenius/dify-sandbox/blob/main/FAQ.md
>
> ```
> var ALLOW_SYSCALLS = []int{
> 	// file io
> 	syscall.SYS_NEWFSTATAT, syscall.SYS_IOCTL, syscall.SYS_LSEEK, syscall.SYS_GETDENTS64,
> 	syscall.SYS_WRITE, syscall.SYS_CLOSE, syscall.SYS_OPENAT, syscall.SYS_READ,
>     
> 	...
>
> 	// run numpy required
> 	syscall.SYS_FSTAT, syscall.SYS_PREAD64, syscall.SYS_MADVISE, syscall.SYS_UNAME,
> 	syscall.SYS_SCHED_GETAFFINITY, syscall.SYS_MBIND, syscall.SYS_EPOLL_PWAIT, 435,
> }
> ```

## 评论（展示 10 / 人工评论 32 / 全部 39，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2024-05-17T06:33:03Z`

@用户 I would like to inquire about how 'code execution' occurs within the sandbox container. I have noticed that the 'dify-sandbox' container comes with the Python library 'request' pre-installed, yet it still cannot be imported.
[图片]

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2024-05-17T07:18:39Z`

> To resolve the issue with the 'requests' library not being imported in your Dify sandbox environment, despite it being pre-installed, you should ensure that your project is correctly set up to install external libraries. Here's a concise guide:
> 
> 1. **Create or Update `requirements.txt`**: In the `api` directory of your project, ensure there's a `requirements.txt` file listing `requests` and any other libraries you need. Format it like so:
>    ```
>    requests==2.25.1
>    ```
> 2. **Check Project Structure**: The `requirements.txt` should be in an `api` directory at your project's root.
> 3. **Restart Dify Sandbox**: Deploy your project or restart the sandbox. The `post_start_command.sh` script will run `pip install -r requirements.txt`, installing the specified libraries.
> 4. **Test Library Installation**: After restarting, test the `requests` library with a simple script to confirm it's working as expected.
> 
> This approach leverages Dify's mechanism for handling external libraries via a `requirements.txt` file, ensuring your scripts can use `requests` within the sandbox. If issues persist, ensure your project aligns with Dify's guidelines on allowed operations and library usage, as recent updates restrict certain activities. For more detailed guidance, refer to the Dify documentation and the `post_start_command.sh` script.
> 
> #### Details
> _To continue the conversation, mention @用户

I am also failing to call the Flask dependency from the requirements.txt file during 'code execution'
[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2024-09-24T07:04:55Z`

same problem

### 评论 4

- 作者角色：`community`
- 时间：`2024-10-03T07:04:53Z`

Same Problem

### 评论 5

- 作者角色：`community`
- 时间：`2024-10-10T03:19:44Z`

any update?

### 评论 6

- 作者角色：`community`
- 时间：`2024-11-19T15:17:13Z`

Also curious about an approach that works. Did anyone manage to do this?

### 评论 7

- 作者角色：`maintainer`
- 时间：`2024-11-26T06:05:02Z`

https://github.com/langgenius/dify-sandbox/blob/main/FAQ.md

```
var ALLOW_SYSCALLS = []int{
	// file io
	syscall.SYS_NEWFSTATAT, syscall.SYS_IOCTL, syscall.SYS_LSEEK, syscall.SYS_GETDENTS64,
	syscall.SYS_WRITE, syscall.SYS_CLOSE, syscall.SYS_OPENAT, syscall.SYS_READ,
    
	...

	// run numpy required
	syscall.SYS_FSTAT, syscall.SYS_PREAD64, syscall.SYS_MADVISE, syscall.SYS_UNAME,
	syscall.SYS_SCHED_GETAFFINITY, syscall.SYS_MBIND, syscall.SYS_EPOLL_PWAIT, 435,
}
```

### 评论 8

- 作者角色：`community`
- 时间：`2025-01-24T07:48:26Z`

Solution for install third-party library!
1. start dify
2. edit the dify/docker/volumes/sandbox/dependencies/python-requirements.txt
3. docker compose restart sandbox

use docker compose logs sandbox to check if your library is installed.

mine is :
```
docker-sandbox-1  | 2025/01/24 07:45:08 setup.go:161: [INFO]Python dependency installed: requests
```

### 评论 9

- 作者角色：`community`
- 时间：`2025-04-08T10:33:00Z`

I have already added the required third-party libraries in the python-requirements.txt file. After restarting the sandbox, other libraries were imported and ran normally.
[图片]

However, as soon as I import import matplotlib.pyplot as plt, it throws the following error when running.

[图片]

I have referred to https://github.com/brightwang/dify-sandbox-use-check-permissions and added system call permissions.

### 评论 10

- 作者角色：`community`
- 时间：`2025-04-08T10:41:02Z`

Before importing import matplotlib.pyplot as plt, I added directory configurations, but encountered the following error.
[图片]
