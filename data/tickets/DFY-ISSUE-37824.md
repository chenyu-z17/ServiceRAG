---
ticket_id: DFY-ISSUE-37824
title: 'Langfuse: message_trace generations dropped (no cost/latency) for Chatbot/Agent/Completion
  apps since 1.14.0 — generation created without an observation id'
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/37824
topic: observability
status: closed
state_reason: completed
labels:
- project#dify
created_at: '2026-06-23T13:38:42Z'
closed_at: '2026-11-04T10:04:26Z'
comments_total: 5
human_comments_total: 4
comments_included: 4
comments_truncated: false
resolution_type: maintainer_comment
resolution_created_at: '2026-11-04T10:04:26Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Langfuse: message_trace generations dropped (no cost/latency) for Chatbot/Agent/Completion apps since 1.14.0 — generation created without an observation id

> 脱敏历史工单 · `DFY-ISSUE-37824` · 主题 `observability` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-37824` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/37824> |
| topic | `observability` |
| status | `closed` |
| state_reason | `completed` |
| labels | `project#dify` |
| created_at | `2026-06-23T13:38:42Z` |
| closed_at | `2026-11-04T10:04:26Z` |
| comments_total | 5 |
| human_comments_total | 4 |
| comments_included | 4 |
| comments_truncated | `false` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2026-11-04T10:04:26Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.14.2 (root cause also present on `main`; latest commit to the affected file at time of writing: `f15a8f02e`)

### Cloud or Self Hosted

Self Hosted (Docker / Kubernetes)

### Steps to reproduce

1. Self-host Dify 1.14.x.
2. Create any **non-workflow** app — a **Chatbot** (basic *or* Agent mode) or a **Completion** app.
3. Enable Langfuse tracing for that app (Monitoring → Tracing → Langfuse; public key, secret key, host).
4. Send a chat message so a `message` record is produced.
5. Open the resulting trace in Langfuse.

### ✔️ Expected Behavior

The trace contains an `llm` **generation** observation carrying `model` + token `usage`, so Langfuse computes **cost** and **latency** — the same way Workflow / Advanced-Chat (chatflow) apps do.

### ❌ Actual Behavior

The trace has **only the top-level `message` node** — no child generation. Token counts appear only as plain fields inside the trace **input** payload (`message_tokens`, `answer_tokens`), not as a generation's `usage`. Because there is no generation observation, **Total Cost is blank and Latency shows 0.00s**. Workflow / Advanced-Chat (chatflow) apps are **not** affected.

---

#### Root cause

File: `api/providers/trace/trace-langfuse/src/dify_trace_langfuse/langfuse_trace.py`

`message_trace()` creates the trace (with `id=trace_id`) and then an `llm` generation — but the generation is built **without an `id`**:

```python
langfuse_generation_data = LangfuseGeneration(
    name="llm",
    trace_id=trace_id,
    start_time=trace_info.start_time,
    ...
    # <-- no id= is passed
)
self.add_generation(langfuse_generation_data)
```

`LangfuseGeneration.id` defaults to `None`. `add_generation()` then sends the event through the **low-level ingestion API**, and `filter_none_values` strips the `None` id:

```python
data = filter_none_values(langfuse_generation_data.model_dump())  # drops the None "id"
body = CreateGenerationBody(id=data.get("id"), ...)               # id is None
event = IngestionEvent_GenerationCreate(body=body, ...)
self.langfuse_client.api.ingestion.batch(batch=[event])
```

So the generation event reaches Langfuse with **no observation `id`** and is dropped, while the trace (which has its own id) is accepted — hence "trace but no generation, no cost, 0.00s latency".

`workflow_trace()` is **not** affected because it always passes an explicit id:

```python
node_generation_data = LangfuseGeneration(id=node_execution_id, ...)
```

#### Why it regressed

Before 1.14 (e.g. `1.13.3`), `add_generation()` used the **high-level SDK**, which auto-generates a client-side observation id when none is supplied:

```python
self.langfuse_client.generation(**format_generation_data)
```

The trace-provider refactor (#35144) / Langfuse v3-SDK migration switched to the raw ingestion API, which does **not** auto-generate an id — but `message_trace` was never updated to supply one. This broke generation export for every `message_trace` app type (Chatbot, Agent, Completion) from 1.14.0 onward, and it is still present on `main`.

#### Suggested fix

Pass an explicit `id` to the `LangfuseGeneration` created in `message_trace` (and to the other `message`-path observations in this file that currently omit it — `suggested_question_trace`, `moderation_trace`, `dataset_retrieval_trace`, `tool_trace`), e.g.:

```python
langfuse_generation_data = LangfuseGeneration(
    id=str(uuid.uuid4()),
    name="llm",
    trace_id=trace_id,
    ...
)
```

#### Notes

- The same `MessageTraceInfo` flow is shared by other trace providers (e.g. Opik), so it's worth checking whether they have the same missing-id pattern on their low-level ingestion paths.
- Possibly related: #35421 (incorrect token counts on the same `message_trace` path).

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2026-11-04T10:04:26Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Fixed in https://github.com/langgenius/dify/pull/44673.

## 评论（展示 4 / 人工评论 4 / 全部 5）

### 评论 1

- 作者角色：`community`
- 时间：`2026-07-13T07:56:52Z`

I adopted this solution, explicitly adding `id=str(uuid.uuid4())` during the creation of `LangfuseGeneration` and `LangfuseSpan` in the project source code. However, in the evaluator function of `langfuse`, I still cannot capture the node logs.

### 评论 2

- 作者角色：`community`
- 时间：`2026-09-17T01:47:33Z`

Hello — stepping in for @用户, I'm working with him on the same project.

**Yes, this is still live.** It reproduces on Dify `hotfix-1.17.0-fix.14` (plugin-daemon `0.6.10-local`, Langfuse Python SDK v3) — three minor versions past 1.14.0. We believe #37833 is the right fix — can it please be reviewed, merged, and released ASAP? Adding a production repro below, plus a correction to the current scoping.

**Correction: advanced-chat / chatflow apps ARE affected.** The recap here says *"Workflow and advanced-chat apps do not appear to be affected."* On our instance an advanced-chat (chatflow) app — `agent_based = false`, and it carries a `workflow_run_id` — emits a broken message trace on **every** turn. Dify traces each turn twice:

- a **workflow-run trace** (has `workflow_run_id`; node spans + priced `GENERATION`s) — correct; and
- a **message-level trace** (trace id = `message_id`, with the **same** `conversation_id` and `workflow_run_id`) — **0 observations, `totalCost = 0`, `latency = 0`**.

The two are paired 1:1 by shared `conversation_id` + `workflow_run_id`. So the `message_trace` path is broken independently of app type — it hits any app that produces message records, chatflows included, not just Chatbot / Agent / Completion.

**Scale.** In a 100-trace sample, 80 were message-level traces; **41 (51%) had `totalCost = 0` and `latency = 0`** — the broken half of each pair.

**Mechanism (redacted empty traces).** Each has `status = normal`, `observations = 0` (no `GENERATION`), and token counts only as plain fields in the trace **input**, never as a generation's `usage`:

| input.message_tokens | input.answer_tokens | input.total_tokens | cost |
|---|---|---|---|
| 1,125 | 5 | 1,130 | $0 |
| 6,773 | 419 | 7,192 | $0 |
| — | — | 43,323 | $0 |
| — | — | **47,843** | $0 |

The paired workflow-run traces price their generations correctly on the same instance, so this is not a pricing/setup problem — it is isolated to the message-level trace, which is created without a generation observation id.

**Impact.** Real usage is large (tens of thousands of tokens per turn), but Langfuse reports $0 for ~half of all message traffic, so cost/latency dashboards structurally understate spend.

### 评论 3

- 作者角色：`community`
- 时间：`2026-09-25T00:39:42Z`

@用户  @用户  Any thoughts here?

### 评论 4

- 作者角色：`maintainer`
- 时间：`2026-11-04T10:04:26Z`

Fixed in https://github.com/langgenius/dify/pull/44673.
