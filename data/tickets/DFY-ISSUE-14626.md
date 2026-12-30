---
ticket_id: DFY-ISSUE-14626
title: 'worker sevice fails with PluginInvokeError: {"args":{},"error_type":"RuntimeError","message":"can''t
  start new thread"}'
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14626
topic: plugin
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-03-01T12:12:20Z'
closed_at: '2025-03-05T05:56:50Z'
comments_total: 30
human_comments_total: 28
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2025-03-05T05:56:50Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# worker sevice fails with PluginInvokeError: {"args":{},"error_type":"RuntimeError","message":"can't start new thread"}

> 脱敏历史工单 · `DFY-ISSUE-14626` · 主题 `plugin` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14626` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14626> |
| topic | `plugin` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-03-01T12:12:20Z` |
| closed_at | `2025-03-05T05:56:50Z` |
| comments_total | 30 |
| human_comments_total | 28 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2025-03-05T05:56:50Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

Version 1.0.0

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

I am using Ollama plugin and embedding model bge-m3:latest (also tried with snowflake-arctic-embed2:latest).

Chatting with Ollama models works fine, the problem is with embeddings.

I can create at first a Knowledge and add one document to it, later if I try to add an additional document the embedding fails.

I run docker log on the docker-worker-1 container, this is the result:
```
2025-03-01 12:03:22.650 INFO [Dummy-4] [document_indexing_task.py:59] - Start process document: 7677b443-a573-4c69-a783-ac137b754d33
2025-03-01 12:03:22.868 ERROR [Dummy-4] [indexing_runner.py:96] - consume document failed
Traceback (most recent call last):
  File "/app/api/core/indexing_runner.py", line 73, in run
    documents = self._transform(
                ^^^^^^^^^^^^^^^^
  File "/app/api/core/indexing_runner.py", line 706, in _transform
    documents = index_processor.transform(
                ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/rag/index_processor/processor/parent_child_index_processor.py", line 56, in transform
    document_nodes = splitter.split_documents([document])
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/rag/splitter/text_splitter.py", line 96, in split_documents
    return self.create_documents(texts, metadatas=metadatas)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/rag/splitter/text_splitter.py", line 81, in create_documents
    for chunk in self.split_text(text):
                 ^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/rag/splitter/fixed_text_splitter.py", line 68, in split_text
    chunks_lengths = self._length_function(chunks)
                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/rag/splitter/fixed_text_splitter.py", line 38, in _token_encoder
    return embedding_model_instance.get_text_embedding_num_tokens(texts=texts)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/model_manager.py", line 244, in get_text_embedding_num_tokens
    self._round_robin_invoke(
  File "/app/api/core/model_manager.py", line 370, in _round_robin_invoke
    return function(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/model_runtime/model_providers/__base/text_embedding_model.py", line 65, in get_num_tokens
    return plugin_model_manager.get_text_embedding_num_tokens(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/app/api/core/plugin/manager/model.py", line 313, in get_text_embedding_num_tokens
    for resp in response:
                ^^^^^^^^
  File "/app/api/core/plugin/manager/base.py", line 189, in _request_with_plugin_daemon_response_stream
    self._handle_plugin_daemon_error(error.error_type, error.message)
  File "/app/api/core/plugin/manager/base.py", line 221, in _handle_plugin_daemon_error
    raise PluginInvokeError(description=message)
core.plugin.manager.exc.PluginInvokeError: PluginInvokeError: {"args":{},"error_type":"RuntimeError","message":"can't start new thread"}
2025-03-01 12:03:22.872 INFO [Dummy-4] [document_indexing_task.py:76] - Processed dataset: 9c85bc69-603f-4a99-b60e-4c754d2b19be latency: 0.2248971429944504
2025-03-01 12:03:22.895 INFO [Dummy-4] [trace.py:128] - Task tasks.document_indexing_task.document_indexing_task[cfb82281-5b73-40db-b7cc-c1aa951764bb] succeeded in 0.248277712991694s: None
```

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2025-03-05T05:56:50Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> - fix https://github.com/langgenius/dify/issues/14626
> - fix https://github.com/langgenius/dify/issues/14670
> - fix https://github.com/langgenius/dify/issues/14659
> -
> From
> ```
> plugin_daemon:
>   image: langgenius/dify-plugin-daemon:0.0.3-local
> ```
> To
> ```
> plugin_daemon:
>   image: langgenius/dify-plugin-daemon:942d694206a1972ae0addd2286a021b62390a8b6-local
> ```

## 评论（展示 10 / 人工评论 28 / 全部 30，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-03-01T12:35:01Z`

```
$ cat /proc/sys/kernel/threads-max
62924
$ ulimit -a
time(seconds)        unlimited
file(blocks)         unlimited
data(kbytes)         unlimited
stack(kbytes)        8192
coredump(blocks)     0
memory(kbytes)       unlimited
locked memory(kbytes) 1016316
process              31462
nofiles              1024
vmemory(kbytes)      unlimited
locks                unlimited
rtprio               0
$ free -m
               total        used        free      shared  buff/cache   available
Mem:            7939        3138         324          42        4874        4801
Swap:           4095           0        4095
```

It appears to me that my host has sufficient resources available in order to process one embedding at time

### 评论 2

- 作者角色：`community`
- 时间：`2025-03-01T14:49:33Z`

I had the same problems and errors

### 评论 3

- 作者角色：`community`
- 时间：`2025-03-05T05:13:35Z`

Why ollama so many threads ??

# ps -ef
UID        PID  PPID  C STIME TTY          TIME CMD
root         1     0  0 04:57 ?        00:00:00 /bin/bash -c /app/entrypoint.sh
root         7     1  2 04:57 ?        00:00:20 /app/main
root        18     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/agent-0.0.8@用户/.venv/bin/python -m main
root        20     7  0 04:57 ?        00:00:00 /app/storage/cwd/langgenius/firecrawl-0.0.3@用户/.venv/bin/python -m main
root        21     7  0 04:57 ?        00:00:02 /app/storage/cwd/langgenius/jina-0.0.4@用户/.venv/bin/python -m main
root        27     7  0 04:57 ?        00:00:00 /app/storage/cwd/langgenius/jina_tool-0.0.3@用户/.venv/bin/python -m main
root        30     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/json_process-0.0.2@用户/.venv/bin/python -m main
**root        31     7  2 04:57 ?        00:00:22 /app/storage/cwd/langgenius/ollama-0.0.3@用户/.venv/bin/python -m main**
root        33     7  0 04:57 ?        00:00:00 /app/storage/cwd/langgenius/regex-0.0.3@用户/.venv/bin/python -m main
root        36     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/searchapi-0.0.2@用户/.venv/bin/python -m main
root        37     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/siliconflow-0.0.6@用户/.venv/bin/python -m main
root        38     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/siliconflow-0.0.7@用户/.venv/bin/python -m main
root        39     7  0 04:57 ?        00:00:01 /app/storage/cwd/langgenius/siliconflow-0.0.7@用户/.venv/bin/python -m main
root        40     7  0 04:57 ?        00:00:00 /app/storage/cwd/langgenius/spider-0.0.2@用户/.venv/bin/python -m main
root     88577     0  0 05:00 pts/0    00:00:00 /bin/sh
root     88603 88577  0 05:12 pts/0    00:00:00 ps -ef
# ps -e -o pid,nlwp,comm --sort -nlwp | awk 'NR==1 || $2>1 {printf "%-8s %-6s %s\n", $1,$2,$3}'
PID      NLWP   COMMAND
**31       88512  python**
7        25     main
21       15     python
18       2      python
20       2      python
27       2      python
30       2      python
33       2      python
36       2      python
37       2      python
38       2      python
39       2      python
40       2      python

### 评论 4

- 作者角色：`maintainer`
- 时间：`2025-03-05T05:56:50Z`

- fix https://github.com/langgenius/dify/issues/14626
- fix https://github.com/langgenius/dify/issues/14670
- fix https://github.com/langgenius/dify/issues/14659
-
From
```
plugin_daemon:
  image: langgenius/dify-plugin-daemon:0.0.3-local
```
To
```
plugin_daemon:
  image: langgenius/dify-plugin-daemon:942d694206a1972ae0addd2286a021b62390a8b6-local
```

### 评论 5

- 作者角色：`community`
- 时间：`2025-03-05T07:34:22Z`

love you ,make it right ,so fast

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-05T12:21:52Z`

> * fix [worker sevice fails with PluginInvokeError: {"args":{},"error_type":"RuntimeError","message":"can't start new thread"} #14626](https://github.com/langgenius/dify/issues/14626)
> * fix [can't start new thread #14670](https://github.com/langgenius/dify/issues/14670)
> * fix [File indexing failed and report an error #14659](https://github.com/langgenius/dify/issues/14659)
>
> From
>
> ```
> plugin_daemon:
>   image: langgenius/dify-plugin-daemon:0.0.3-local
> ```
>
> To
>
> ```
> plugin_daemon:
>   image: langgenius/dify-plugin-daemon:942d694206a1972ae0addd2286a021b62390a8b6-local
> ```

new issue:
[error] failed to initialize database, got error failed to connect to `host=db user=postgres database=postgres`: dial error (dial tcp 172.18.0.5:5432: connect: connection refused)
2025/03/05 12:16:04 init.go:141: [PANIC]failed to init dify plugin db: failed to connect to `host=db user=postgres database=postgres`: dial error (dial tcp 172.18.0.5:5432: connect: connection refused)

### 评论 7

- 作者角色：`community`
- 时间：`2025-03-05T13:28:41Z`

@用户 Hi, could you please share your command or tool that shows the result? It seems that the info is well formatted.

### 评论 8

- 作者角色：`community`
- 时间：`2025-03-05T13:31:32Z`

> @用户 Hi, could you please share your command or tool that shows the result? It seems that the info is well formatted.

it is btop

### 评论 9

- 作者角色：`community`
- 时间：`2025-03-18T14:37:11Z`

Did this issue get resolved in Dify v1.1.0?

### 评论 10

- 作者角色：`community`
- 时间：`2025-03-19T08:35:56Z`

> Did this issue get resolved in Dify v1.1.0?

This issue still persists.
