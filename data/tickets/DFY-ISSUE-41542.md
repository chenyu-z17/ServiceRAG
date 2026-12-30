---
ticket_id: DFY-ISSUE-41542
title: Langfuse v4 events_only mode silently drops all Dify traces (legacy ingestion
  API)
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/41542
topic: observability
status: closed
state_reason: completed
labels:
- 1.17.0
- 'review: low'
created_at: '2026-08-31T13:33:25Z'
closed_at: '2026-11-05T07:30:40Z'
comments_total: 3
human_comments_total: 3
comments_included: 3
comments_truncated: false
resolution_type: community_comment
resolution_created_at: '2026-11-05T01:32:35Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Langfuse v4 events_only mode silently drops all Dify traces (legacy ingestion API)

> 脱敏历史工单 · `DFY-ISSUE-41542` · 主题 `observability` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-41542` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/41542> |
| topic | `observability` |
| status | `closed` |
| state_reason | `completed` |
| labels | `1.17.0`、`review: low` |
| created_at | `2026-08-31T13:33:25Z` |
| closed_at | `2026-11-05T07:30:40Z` |
| comments_total | 3 |
| human_comments_total | 3 |
| comments_included | 3 |
| comments_truncated | `false` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-11-05T01:32:35Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

## Dify version

1.17.0 (also reproduces on current `main`)

## Cloud or Self Hosted

Self Hosted (Docker/Helm), Langfuse self-hosted v4 (tested 4.10-4.18)

## Steps to reproduce

1. Self-host Langfuse v4 with the documented end-state configuration: `LANGFUSE_MIGRATION_V4_WRITE_MODE=events_only` (the default) and `LANGFUSE_MIGRATION_V4_NATIVE_OTEL_BEHAVIOUR=direct`.
2. Configure Langfuse tracing for any Dify app and run a chat / workflow.
3. Look for the trace in Langfuse.

## ✔️ Expected Behavior

Traces (message, workflow, tool, moderation, dataset retrieval, suggested question, conversation-name generation) appear in Langfuse.

## ❌ Actual Behavior

No traces ever appear, with no error surfaced in Dify. The provider (`api/providers/trace/trace-langfuse/src/dify_trace_langfuse/langfuse_trace.py`) posts every write as legacy batch events (`IngestionEvent_TraceCreate` / `SpanCreate` / `GenerationCreate`) to `POST /api/public/ingestion`. Per the [Langfuse v3→v4 migration guide](https://langfuse.com/self-hosting/upgrade/upgrade-guides/upgrade-v3-to-v4#api-changes), in `events_only` mode that endpoint keeps returning `207` but answers `400` for every event type except `score-create`/`sdk-log` — so Dify's writes are rejected per-event while the batch call itself "succeeds", and the traces are silently lost. Keeping Langfuse in `dual` write mode works but forces double writes into ClickHouse indefinitely and is documented as a migration state, not an end state.

The fix is to write through the Langfuse Python SDK v4 OpenTelemetry path (`/api/public/otel`), which is the only supported v4 write path. Notes for anyone picking this up: the SDK has no public API for backdated span start times (see langfuse/langfuse#9404), so post-hoc logging of completed executions needs raw OTel spans created via the SDK tracer, and deterministic trace/observation ids (Dify upserts on message/workflow-run/node-execution ids) need a custom OTel id generator.

I have a working implementation, verified end-to-end against Langfuse 4.18 in `events_only` + `direct` across all seven trace flows — PR to follow.

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-11-05T01:32:35Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Hi @用户, thank you for the reminder, we will schedule an upgrade as soon as possible.

## 评论（展示 3 / 人工评论 3 / 全部 3）

### 评论 1

- 作者角色：`community`
- 时间：`2026-10-24T18:55:45Z`

Additional confirmation on Dify Cloud 1.17.1 with a newly created Langfuse Cloud organization (US region, v4.70.0): tracing is enabled and the Langfuse provider is active. Project authentication succeeds (HTTP 200).

Using the same credentials, a diagnostic trace-create batch sent to /api/public/ingestion returns HTTP 207 with an empty successes array and a per-event 400 rejection stating that legacy trace/observation writes are no longer accepted for this organization. A separate, explicitly synthetic OTLP diagnostic sent to /api/public/otel/v1/traces succeeds and is readable through Observations API v2.

The 1.17.1 Langfuse provider still uses ingestion.batch. We have not captured Dify Cloud's own outgoing request or worker logs, so the independent probe is not presented as a Dify execution.

Is an OTEL-compatible Langfuse provider available or scheduled for Dify Cloud, or is there a supported Cloud-side workaround? No model calls were made for these connectivity probes.

### 评论 2

- 作者角色：`community`
- 时间：`2026-11-04T19:53:53Z`

@用户, @用户, @用户 Langfuse founder here. Any chance you could ship this in the near term? We have a hard cut on our old APIs on Nov 16th which will essentially break this integration.

### 评论 3

- 作者角色：`community`
- 时间：`2026-11-05T01:32:35Z`

Hi @用户, thank you for the reminder, we will schedule an upgrade as soon as possible.
