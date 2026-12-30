---
ticket_id: DFY-ISSUE-28372
title: embedding not working on v 1.10
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/28372
topic: knowledge_base
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-11-19T02:36:12Z'
closed_at: '2025-11-20T12:06:32Z'
comments_total: 32
human_comments_total: 18
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-03-18T01:04:12Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# embedding not working on v 1.10

> 脱敏历史工单 · `DFY-ISSUE-28372` · 主题 `knowledge_base` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-28372` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/28372> |
| topic | `knowledge_base` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-11-19T02:36:12Z` |
| closed_at | `2025-11-20T12:06:32Z` |
| comments_total | 32 |
| human_comments_total | 18 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-03-18T01:04:12Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.10

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

After I setup the ollama for text embending, I got this error. But the same model worked on v 1.9.2

```
plugin_daemon-1  | [GIN] 2025/11/19 - 02:29:29 | 200 |  114.171458ms |      172.19.0.9 | POST     "/plugin/ff0ea86e-9fdd-406f-baf1-353d4e13a089/dispatch/text_embedding/invoke"
worker-1         | 2025-11-19 02:29:29.969 INFO [ThreadPoolExecutor-42_3] [_client.py:1038] - HTTP Request: POST http://plugin_daemon:5002/plugin/ff0ea86e-9fdd-406f-baf1-353d4e13a089/dispatch/text_embedding/invoke "HTTP/1.1 200 OK"
worker-1         | 2025-11-19 02:29:29.969 ERROR [ThreadPoolExecutor-42_3] [base.py:277] - Error in stream response for plugin {'code': -500, 'message': '{"message":"{\\"args\\":{\\"description\\":\\"[models] Bad Request Error, 500 Server Error: Internal Server Error for url: http://host.docker.internal:11434/api/embed\\"},\\"error_type\\":\\"InvokeBadRequestError\\",\\"message\\":\\"[models] Bad Request Error, 500 Server Error: Internal Server Error for url: http://host.docker.internal:11434/api/embed\\"}","error_type":"PluginInvokeError","args":null}', 'data': None}
worker-1         | 2025-11-19 02:29:29,970 INFO sqlalchemy.engine.Engine ROLLBACK
worker-1         | 2025-11-19 02:29:29.971 ERROR [ThreadPoolExecutor-42_3] [cached_embedding.py:101] - Failed to embed documents
worker-1         | Traceback (most recent call last):
worker-1         |   File "/app/api/core/rag/embedding/cached_embedding.py", line 64, in embed_documents
worker-1         |     embedding_result = self._model_instance.invoke_text_embedding(
worker-1         |                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/model_manager.py", line 216, in invoke_text_embedding
worker-1         |     self._round_robin_invoke(
worker-1         |   File "/app/api/core/model_manager.py", line 355, in _round_robin_invoke
worker-1         |     return function(*args, **kwargs)
worker-1         |            ^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/model_runtime/model_providers/__base/text_embedding_model.py", line 52, in invoke
worker-1         |     raise self._transform_invoke_error(e)
worker-1         |   File "/app/api/core/model_runtime/model_providers/__base/text_embedding_model.py", line 41, in invoke
worker-1         |     return plugin_model_manager.invoke_text_embedding(
worker-1         |            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/plugin/impl/model.py", line 273, in invoke_text_embedding
worker-1         |     for resp in response:
worker-1         |                 ^^^^^^^^
worker-1         |   File "/app/api/core/plugin/impl/base.py", line 278, in _request_with_plugin_daemon_response_stream
worker-1         |     self._handle_plugin_daemon_error(error.error_type, error.message)
worker-1         |   File "/app/api/core/plugin/impl/base.py", line 302, in _handle_plugin_daemon_error
worker-1         |     raise InvokeBadRequestError(description=args.get("description"))
worker-1         | core.model_runtime.errors.invoke.InvokeBadRequestError: [models] Bad Request Error, 500 Server Error: Internal Server Error for url: http://host.docker.internal:11434/api/embed
worker-1         | 2025-11-19 02:29:29.972 ERROR [Dummy-75] [indexing_runner.py:54] - consume document failed
worker-1         | Traceback (most recent call last):
worker-1         |   File "/app/api/core/indexing_runner.py", line 99, in run
worker-1         |     self._load(
worker-1         |   File "/app/api/core/indexing_runner.py", line 591, in _load
worker-1         |     tokens += future.result()
worker-1         |               ^^^^^^^^^^^^^^^
worker-1         |   File "/usr/local/lib/python3.12/concurrent/futures/_base.py", line 456, in result
worker-1         |     return self.__get_result()
worker-1         |            ^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/usr/local/lib/python3.12/concurrent/futures/_base.py", line 401, in __get_result
worker-1         |     raise self._exception
worker-1         |   File "/usr/local/lib/python3.12/concurrent/futures/thread.py", line 59, in run
worker-1         |     result = self.fn(*self.args, **self.kwargs)
worker-1         |              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/indexing_runner.py", line 650, in _process_chunk
worker-1         |     index_processor.load(dataset, chunk_documents, with_keywords=False)
worker-1         |   File "/app/api/core/rag/index_processor/processor/paragraph_index_processor.py", line 83, in load
worker-1         |     vector.create(documents)
worker-1         |   File "/app/api/core/rag/datasource/vdb/vector_factory.py", line 199, in create
worker-1         |     batch_embeddings = self._embeddings.embed_documents([document.page_content for document in batch])
worker-1         |                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/rag/embedding/cached_embedding.py", line 102, in embed_documents
worker-1         |     raise ex
worker-1         |   File "/app/api/core/rag/embedding/cached_embedding.py", line 64, in embed_documents
worker-1         |     embedding_result = self._model_instance.invoke_text_embedding(
worker-1         |                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/model_manager.py", line 216, in invoke_text_embedding
worker-1         |     self._round_robin_invoke(
worker-1         |   File "/app/api/core/model_manager.py", line 355, in _round_robin_invoke
worker-1         |     return function(*args, **kwargs)
worker-1         |            ^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/model_runtime/model_providers/__base/text_embedding_model.py", line 52, in invoke
worker-1         |     raise self._transform_invoke_error(e)
worker-1         |   File "/app/api/core/model_runtime/model_providers/__base/text_embedding_model.py", line 41, in invoke
worker-1         |     return plugin_model_manager.invoke_text_embedding(
worker-1         |            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/core/plugin/impl/model.py", line 273, in invoke_text_embedding
worker-1         |     for resp in response:
worker-1         |                 ^^^^^^^^
worker-1         |   File "/app/api/core/plugin/impl/base.py", line 278, in _request_with_plugin_daemon_response_stream
worker-1         |     self._handle_plugin_daemon_error(error.error_type, error.message)
worker-1         |   File "/app/api/core/plugin/impl/base.py", line 302, in _handle_plugin_daemon_error
worker-1         |     raise InvokeBadRequestError(description=args.get("description"))
worker-1         | core.model_runtime.errors.invoke.InvokeBadRequestError: [models] Bad Request Error, 500 Server Error: Internal Server Error for url: http://host.docker.internal:11434/api/embed
worker-1         | 2025-11-19 02:29:29,974 INFO sqlalchemy.engine.Engine UPDATE documents SET stopped_at=%(stopped_at)s, indexing_status=%(indexing_status)s, updated_at=CURRENT_TIMESTAMP WHERE documents.id = %(documents_id)s::UUID
worker-1         | 2025-11-19 02:29:29,974 INFO sqlalchemy.engine.Engine [cached since 620.6s ago] {'stopped_at': datetime.datetime(2025, 11, 19, 2, 29, 29, 973637), 'indexing_status': 'error', 'documents_id': 'a3f842e2-7104-41e9-b096-e3b0415d5ab0'}
worker-1         | 2025-11-19 02:29:29,975 INFO sqlalchemy.engine.Engine COMMIT
```
### ✔️ Expected Behavior

Expect it work well for text embedding.

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-03-18T01:04:12Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> > @用户 和dify没啥关系，是ollama的并发的bug。降级到0.11以下或者升到最新的版本 0.17.6+
>
> 感谢大佬的回复！我的ollama版本应该挺新的了，请问大佬是否还有啥折中的方式去解决不，我看有说Xinference去做的。
>
> [图片]

## 评论（展示 10 / 人工评论 18 / 全部 32，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-11-19T02:50:24Z`

I tried in local, it worked well.
```
(base) ultradawn@用户 icons % curl http://localhost:11434/api/embed \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"model": "bge-m3:latest", "input": "测试嵌入功能"}'
{"model":"bge-m3:latest","embeddings":[[-0.018313738,0.026298653,-0.017895468,0.028055957,-0.0048372564,0.023662053,0.046266757,0.0043402235,0.015202443,0.014072624,0.0023214272,0.0059754853,0.047008265,-0.0018187817,-0.0012102135,-0.0028347115,-0.016957078,0.0070978133,0.044083077,-0.031513564,0.01593499,-0.015963936,0.03499993,0.007108782,0.018842455,0.037168495,-0.031596594,-0.009931582,0.01485514,0.0022956014,0.05327481,-0.027934179,-0.021438122,-0.06466618,-0.04152425,-0.06397449,0.023952566,0.014903791,-0.033257775,0.015770398,-0.050712865,0.005153508,0.010628951,-0.030030971,-0.00053314527,-0.020355377,0.0029920873,-0.01838029,-0.0188168,0.034190223,0.01738198,0.00007626173,0.01109848,0.0049996087,0.00721683
```

It worked in plugin_demo docker too. But not worked If I trigger it from web UI @用户

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2025-11-19T03:16:39Z`

I don't think it's the network issue. Please check it. The API call worked in API container too. @用户
[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2025-11-19T11:30:36Z`

Do you have a plan to fix it? @用户

### 评论 4

- 作者角色：`community`
- 时间：`2025-11-20T03:51:32Z`

This issue not happeneed in 1.8,  so it's still the dify issue. could you add to tracking plan to fix it? [图片]  @用户

### 评论 5

- 作者角色：`community`
- 时间：`2025-11-20T03:54:40Z`

4.2._值表达式_Segmented.md [附件]  I upload the test file.

[图片]

### 评论 6

- 作者角色：`community`
- 时间：`2025-11-20T05:01:43Z`

I suppose it's caused by Dify triggered too much concurrent embedding API calling, how to reduce the max concurrent trheads?  @用户

### 评论 7

- 作者角色：`community`
- 时间：`2025-11-20T06:53:43Z`

I have solved this issue with downgrade the ollama version to 0.11.11. It's ollama issue by concurrent api calling. You can close this ticket. @用户

### 评论 8

- 作者角色：`community`
- 时间：`2026-03-17T08:59:57Z`

> 我已经通过将 Ollama 版本降级到 0.11.11 解决了这个问题。这是 Ollama 并发 API 调用导致的问题。您可以关闭此工单了。@用户

你好，请问你是怎么解决这个问题的呢？我遇到了跟你一样的问题，我的dify的版本是Version1.13.0。并且我在.env设置了并发的控制，还是出问题了，并且我并不知道它是否生效了，因为我是问了GLM5得到的回复。
~~~bash
# 控制ollama模型embeding时候并发过大，导致的崩溃
EMBEDDING_MAX_BATCH_SIZE=10
EMBEDDING_CONCURRENCY=1
~~~
我的文档也是执行了部分后就失败了

[图片]

并且我在docker中，看到了前面的文档在embeding过程中是成功的，只是后面的报错了。

[图片]

下面是我在dify的配置，请你看下非常的感谢！！！

[图片]

### 评论 9

- 作者角色：`community`
- 时间：`2026-03-17T10:23:33Z`

@用户 和dify没啥关系，是ollama的并发的bug。降级到0.11以下或者升到最新的版本 0.17.6+

### 评论 10

- 作者角色：`community`
- 时间：`2026-03-18T01:04:12Z`

> @用户 和dify没啥关系，是ollama的并发的bug。降级到0.11以下或者升到最新的版本 0.17.6+

感谢大佬的回复！我的ollama版本应该挺新的了，请问大佬是否还有啥折中的方式去解决不，我看有说Xinference去做的。

[图片]
