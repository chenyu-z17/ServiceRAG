---
ticket_id: DFY-ISSUE-5790
title: LLM error occurred on Azure GPT-4o
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/5790
topic: model_providers
status: closed
state_reason: completed
labels:
- 🙏 help wanted
created_at: '2024-07-01T00:38:18Z'
closed_at: '2024-08-06T07:38:00Z'
comments_total: 46
human_comments_total: 45
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2024-07-26T15:51:54Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# LLM error occurred on Azure GPT-4o

> 脱敏历史工单 · `DFY-ISSUE-5790` · 主题 `model_providers` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-5790` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/5790> |
| topic | `model_providers` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🙏 help wanted` |
| created_at | `2024-07-01T00:38:18Z` |
| closed_at | `2024-08-06T07:38:00Z` |
| comments_total | 46 |
| human_comments_total | 45 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2024-07-26T15:51:54Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.6.12-fix1
This issue does not occur in version 0.6.11 or earlier on my environment.

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

I have implemented a workflow using Azure OpenAI GPT-4o to generate responses. The initial part of the text generation process, where the text is streamed, runs without any issues. However, during the streaming, I encounter an interruption in the generation process with the following error, causing the processing at the LLM node to halt:

[azure_openai] Error: 'NoneType' object has no attribute 'tool_calls'

### ✔️ Expected Behavior

The generation by the LLM should complete and proceed to the next node in the workflow.

### ❌ Actual Behavior

The generation by the LLM is interrupted, and the workflow stops.

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2024-07-26T15:51:54Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> @用户 I have applied this change. After it is merged, please monitor if it works correctly. I'm looking forward to your feedback.

## 评论（展示 10 / 人工评论 45 / 全部 46，已截断）

### 评论 1

- 作者角色：`maintainer`
- 时间：`2024-07-01T09:57:12Z`

Could you provide us with a minimal DSL that would cause this exception?

### 评论 2

- 作者角色：`community`
- 时间：`2024-07-01T10:27:35Z`

@用户 
Thank you for addressing the issue.
This is a minimal workflow.

```yaml
app:
  description: ''
  icon: "\U0001F916"
  icon_background: '#FFEAD5'
  mode: workflow
  name: Buggy Workflow
workflow:
  features:
    file_upload:
      image:
        enabled: false
        number_limits: 3
        transfer_methods:
        - local_file
        - remote_url
    opening_statement: ''
    retriever_resource:
      enabled: true
    sensitive_word_avoidance:
      enabled: false
    speech_to_text:
      enabled: false
    suggested_questions: []
    suggested_questions_after_answer:
      enabled: false
    text_to_speech:
      enabled: false
      language: ''
      voice: ''
  graph:
    edges:
    - data:
        isInIteration: false
        sourceType: start
        targetType: llm
      id: 1719829040418-source-1719829045310-target
      source: '1719829040418'
      sourceHandle: source
      target: '1719829045310'
      targetHandle: target
      type: custom
      zIndex: 0
    - data:
        isInIteration: false
        sourceType: llm
        targetType: end
      id: 1719829045310-source-1719829102839-target
      source: '1719829045310'
      sourceHandle: source
      target: '1719829102839'
      targetHandle: target
      type: custom
      zIndex: 0
    nodes:
    - data:
        desc: ''
        selected: false
        title: Start
        type: start
        variables:
        - label: text
          max_length: 48
          options: []
          required: true
          type: text-input
          variable: text
      height: 90
      id: '1719829040418'
      position:
        x: 80
        y: 282
      positionAbsolute:
        x: 80
        y: 282
      selected: true
      sourcePosition: right
      targetPosition: left
      type: custom
      width: 244
    - data:
        context:
          enabled: true
          variable_selector:
          - '1719829040418'
          - text
        desc: ''
        model:
          completion_params:
            temperature: 0.7
          mode: chat
          name: gpt-4o
          provider: azure_openai
        prompt_template:
        - id: 2676b1db-c839-44a9-b0eb-7589e741d8ad
          role: system
          text: '{{#context#}}'
        selected: false
        title: LLM
        type: llm
        variables: []
        vision:
          configs:
            detail: high
          enabled: true
      height: 98
      id: '1719829045310'
      position:
        x: 384
        y: 282
      positionAbsolute:
        x: 384
        y: 282
      selected: false
      sourcePosition: right
      targetPosition: left
      type: custom
      width: 244
    - data:
        desc: ''
        outputs: []
        selected: false
        title: End
        type: end
      height: 54
      id: '1719829102839'
      position:
        x: 688
...[已截断]

```
### 评论 3

- 作者角色：`maintainer`
- 时间：`2024-07-26T14:28:22Z`

> @用户 Based on the previous discussion, it appears to be related to the `Asynchronous Filter` feature on Azure. Please try enabling this feature to see if the issue can be reproduced. Thank you for addressing this problem.

We've tried this option, with the same region, and the same model, but we still cannot reproduce :(

### 评论 4

- 作者角色：`community`
- 时间：`2024-07-26T15:35:06Z`

I downloaded the latest [llm.py](https://raw.githubusercontent.com/langgenius/dify/main/api/core/model_runtime/model_providers/azure_openai/llm/llm.py) file, then added a simple condition on line 379~380 to resolve this error. I tested both the conversation and tool calls, and they worked fine.

```python
            if delta.delta is None:
                continue
```

[图片]

### 评论 5

- 作者角色：`maintainer`
- 时间：`2024-07-26T15:51:54Z`

@用户 I have applied this change. After it is merged, please monitor if it works correctly. I'm looking forward to your feedback.

### 评论 6

- 作者角色：`community`
- 时间：`2024-07-26T16:08:23Z`

> @用户 I have applied this change. After it is merged, please monitor if it works correctly. I'm looking forward to your feedback.

Sure, I'll test the new version once it's released and provide feedback.

### 评论 7

- 作者角色：`community`
- 时间：`2024-08-06T04:27:05Z`

@用户 @用户 Hi, In the latest version [0.6.16](https://github.com/langgenius/dify/releases/tag/0.6.16) ([the second build](https://github.com/langgenius/dify/issues/6979)), testing has shown that this problem has been fixed. Thx.

### 评论 8

- 作者角色：`community`
- 时间：`2024-08-06T09:40:59Z`

> @用户 @用户 Hi, In the latest version [0.6.16](https://github.com/langgenius/dify/releases/tag/0.6.16) ([the second build](https://github.com/langgenius/dify/issues/6979)), testing has shown that this problem has been fixed. Thx.

The issue still persists, there is a problem with the code logic. For gpt-40, if `delta.delta` is None, then accessing `delta.delta.content` and `delta.delta.function_call` will cause an error!

[图片]

### 评论 9

- 作者角色：`community`
- 时间：`2024-08-07T02:25:03Z`

> > @用户 @用户 Hi, In the latest version [0.6.16](https://github.com/langgenius/dify/releases/tag/0.6.16) ([the second build](https://github.com/langgenius/dify/issues/6979)), testing has shown that this problem has been fixed. Thx.
> 
> The issue still persists, there is a problem with the code logic. For gpt-40, if `delta.delta` is None, then accessing `delta.delta.content` and `delta.delta.function_call` will cause an error!
> 
> [图片]

@用户 I also tested with GPT-4o, and the issue is resolved on my end. If the problem continues, more information may be needed.

### 评论 10

- 作者角色：`community`
- 时间：`2024-08-08T12:46:58Z`

Hi guys, 
I've just tested the latest version, 0.6.16, on both cloud and self-hosted platforms. While regular text conversations and tool usage are functioning well, I encountered a timeout error message when attempting to use the vision feature with GPT-4o.

[图片]
