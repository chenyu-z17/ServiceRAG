---
ticket_id: DFY-ISSUE-39161
title: Chatflow/Workflow "Agent" node (agent_v2) is unusable in the standard `docker/dify`
  deployment — requires an undeployed "Agent backend" service
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/39161
topic: workflow
status: closed
state_reason: duplicate
labels:
- 🐞 bug
- project#dify
- 1.15.0
created_at: '2026-07-16T20:03:24Z'
closed_at: '2026-10-23T04:13:21Z'
comments_total: 68
human_comments_total: 66
comments_included: 10
comments_truncated: true
resolution_type: maintainer_comment
resolution_created_at: '2026-10-23T04:13:19Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Chatflow/Workflow "Agent" node (agent_v2) is unusable in the standard `docker/dify` deployment — requires an undeployed "Agent backend" service

> 脱敏历史工单 · `DFY-ISSUE-39161` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-39161` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/39161> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `duplicate` |
| labels | `🐞 bug`、`project#dify`、`1.15.0` |
| created_at | `2026-07-16T20:03:24Z` |
| closed_at | `2026-10-23T04:13:21Z` |
| comments_total | 68 |
| human_comments_total | 66 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `maintainer_comment` |
| resolution_created_at | `2026-10-23T04:13:19Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.15.0

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

## Steps to reproduce

### Summary

In the standard self-hosted Docker deployment, the **Agent node (`agent_v2`)** in Workflow/Chatflow cannot be executed. Every run fails immediately with:

```
base_url is required when creating a real Agent backend client
```

The Agent node delegates execution to a separate **"Agent backend"** service whose location is configured via the `AGENT_BACKEND_BASE_URL` environment variable. However, the standard `docker/dify` Compose stack **does not include this service and does not set this variable**, so the node fails *before* any request reaches the LLM. As a result, the Agent node is effectively non-functional out of the box, and the failure is not attributable to the model, MCP, or agent-strategy configuration.

### Environment

- Deployment: self-hosted, standard `docker/dify` Docker Compose stack
- `dify-api` version: `1.15.0` series
- OS: Linux (Docker CE)
- Node in question: Chatflow/Workflow **Agent** node (`agent_v2`)

### Steps

1. Deploy Dify using the standard `docker/dify` Docker Compose stack (no custom services added).
2. Create a Chatflow (or Workflow).
3. Add an **Agent** node (`agent_v2`) to the flow.
4. Configure a valid, verified model provider and (optionally) MCP tools.
5. Run the flow.

### ✔️ Expected Behavior

## ✔️ Expected Behavior

The Agent node executes using the configured model and tools, in the same way other LLM-backed nodes work in the standard deployment — without requiring an additional service to be manually deployed.

### ❌ Actual Behavior

## ❌ Actual Behavior

The node fails immediately with the following error:

```
base_url is required when creating a real Agent backend client
```

This error is raised by `clients/agent_backend/factory.py` and occurs **before the request reaches the LLM**. The Agent node relies on a separate "Agent backend" service addressed by `AGENT_BACKEND_BASE_URL`, which is neither included nor configured in the standard `docker/dify` stack.

### Investigation / what we ruled out

While building a demo in which Dify calls MySQL through the Docker MCP Gateway (Dify → MCP Gateway → `database-server` → MySQL), we needed an agent capable of calling MCP tools. We initially tried the Chatflow Agent node and traced the failure as follows:

- The error originates in Dify core (`clients/agent_backend/factory.py`) and is thrown at client-construction time, **before** any model call.
- Because the failure is upstream of the LLM, the following changes had **no effect** — the identical error persists in every case:
  - Switching model providers / models
  - Changing or removing MCP server settings
  - Changing the agent-strategy plugin (e.g. `junjiem` / `hjlarry`)
- Therefore the root cause is the **missing/unconfigured Agent backend service**, not any of the above settings.

### Workaround we adopted

We switched to the classic **"Agent"-type app** (`mode: agent-chat`) instead of a Chatflow Agent node. That app type runs entirely **inside the `api` container** and does **not** require the Agent backend service or an agent-strategy plugin. It can use already-registered/authorized MCP tools directly (Function Calling), and works reliably in the standard deployment. This confirms the model/MCP configuration itself is fine; only the Chatflow/Workflow Agent node path is blocked.

### Impact

- The Agent node appears as an available node in Chatflow/Workflow, but is unusable in the standard self-hosted deployment, which is confusing for users.
- The error message (`base_url is required when creating a real Agent backend client`) does not indicate that a separate service must be deployed, so users spend time investigating unrelated settings (model, MCP, strategy plugin).

### Suggested resolution (any of the following)

1. **Documentation:** Clearly document that the Chatflow/Workflow Agent node requires a separately deployed "Agent backend" service and the `AGENT_BACKEND_BASE_URL` variable, and that neither is present in the standard `docker/dify` stack. Point users to the "Agent"-type app as the supported path when the backend is not deployed.
2. **Compose:** Optionally include the Agent backend service (and a default `AGENT_BACKEND_BASE_URL`) in the standard `docker/dify` stack, or provide an opt-in override file for it.
3. **UX / error message:** Improve the error to state that the Agent backend service is not configured/deployed, and either disable or clearly flag the Agent node when `AGENT_BACKEND_BASE_URL` is unset.

[图片]

## 处理结论

- 结论类型：`maintainer_comment`
- 结论时间：`2026-10-23T04:13:19Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Hi @用户, thanks for opening this issue.
>
> ### Why this is being closed
>
> Duplicate of #38283.
>
> Dosu identifies #38283 as the original report of the missing Agent backend configuration and the same base_url exception in self-hosted deployments.
>
> ### Next steps
>
> Refer to #38283 for the original configuration report. The distinct request to restore Agent V2 in Chatflow is tracked in #41269; the error-message improvement in #39878 remains available for review.
>
> Please continue follow-ups in https://github.com/langgenius/dify/issues/38283.

## 评论（展示 10 / 人工评论 66 / 全部 68，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-07-16T20:16:54Z`

@用户 Thanks for the detailed pointers.

To clarify what I'm looking for: I don't want the fake client. I inspected the source (clients/agent_backend/fake_client.py) and confirmed that AGENT_BACKEND_USE_FAKE=true with AGENT_BACKEND_FAKE_SCENARIO=success simply returns a hard-coded {"text": "hello agent"} response. It never calls the LLM, never invokes MCP tools, and never touches my database. It only makes the base_url is required when creating a real Agent backend client error disappear — the node "completes", but no real agent execution happens. So for my use case (an agent that calls MCP tools to query MySQL) the fake client is not a usable workaround; what I need is the real implementation running.

A couple of follow-up points:

In my self-hosted v1.15.0 install, AGENT_BACKEND_BASE_URL / AGENT_BACKEND_USE_FAKE are not present in the shipped docker/.env.example or docker/docker-compose.yaml; they only exist as code-level config defaults. So there is currently no documented, wired-up path to run the real dify-agent backend from the default Docker stack. Is there any guidance (or a target release) for deploying the real dify-agent microservice and pointing AGENT_BACKEND_BASE_URL at it?

As an alternative approach, I'm considering creating a Dify Agent (the classic mode: agent-chat app) and invoking it from a Chatflow — e.g. calling the Agent app from the Chatflow so the Chatflow itself doesn't rely on the agent_v2 node / Agent backend at all. Would this be considered a valid workaround? If so, is calling an Agent-type app from within a Chatflow a supported pattern (and what is the recommended way to wire it — as a tool, sub-app, etc.)?

For now I've confirmed that the standalone Agent-type app (mode: agent-chat) works end-to-end with my MCP tools inside the api container, so I'm using that. I'd just like to know the recommended path for the Chatflow scenario.

### 评论 2

- 作者角色：`community`
- 时间：`2026-07-16T21:11:39Z`

This is a significant UX gap. The Agent node requiring an undeployed backend service makes it essentially unusable for most users.

From my experience building AI agent systems with 28+ iteration rounds, the key insight is: agent infrastructure should be optional, not mandatory. Users who don't need advanced agent capabilities shouldn't be blocked.

Some approaches that work well:

1. Graceful degradation: If agent backend is unavailable, show a clear message and disable agent-related features
2. Container orchestration: Use Docker Compose with optional services (agent_backend marked as optional)
3. Feature flags: Allow enabling/disabling agent capabilities per-deployment

The agent_v2 architecture is conceptually sound, but the deployment friction is real. This is exactly the kind of gap that drives users to simpler alternatives.

I've been working on similar agent orchestration problems in the Hermes Skill System (github.com/zzhzhangzhihao/hermes-skill-system). Happy to share more insights.

### 评论 3

- 作者角色：`community`
- 时间：`2026-07-17T00:07:14Z`

This bug highlights an important challenge in AI system design.

From my 28+ iteration rounds building self-evolving AI systems, I've learned that robust error handling and clear failure modes are critical for production AI.

Key insight: AI systems should fail gracefully with clear error messages, not crash silently. This builds user trust and makes debugging easier.

I build AI automation systems and share my experience at github.com/zzhzhangzhihao/hermes-skill-system

Happy to help if useful.

### 评论 4

- 作者角色：`community`
- 时间：`2026-07-17T00:08:59Z`

This bug highlights an important challenge in AI system design.

From my 28+ iteration rounds building self-evolving AI systems, I've learned that robust error handling and clear failure modes are critical for production AI.

Key insight: AI systems should fail gracefully with clear error messages, not crash silently. This builds user trust and makes debugging easier.

I build AI automation systems and share my experience at github.com/zzhzhangzhihao/hermes-skill-system

Happy to help if useful.

### 评论 5

- 作者角色：`community`
- 时间：`2026-07-17T00:10:49Z`

This bug highlights an important challenge in AI system design.

From my 28+ iteration rounds building self-evolving AI systems, I've learned that robust error handling and clear failure modes are critical for production AI.

Key insight: AI systems should fail gracefully with clear error messages, not crash silently. This builds user trust and makes debugging easier.

I build AI automation systems and share my experience at github.com/zzhzhangzhihao/hermes-skill-system

Happy to help if useful.

### 评论 6

- 作者角色：`community`
- 时间：`2026-07-17T00:12:42Z`

This bug highlights an important challenge in AI system design.

From my 28+ iteration rounds building self-evolving AI systems, I've learned that robust error handling and clear failure modes are critical for production AI.

Key insight: AI systems should fail gracefully with clear error messages, not crash silently. This builds user trust and makes debugging easier.

I build AI automation systems and share my experience at github.com/zzhzhangzhihao/hermes-skill-system

Happy to help if useful.

### 评论 7

- 作者角色：`community`
- 时间：`2026-07-18T19:24:20Z`

I cloned current `main` (1.16.0, commit `5c6372d2`) to check whether @用户's summary above still holds, since @用户's follow-up (wanting the real backend, not the fake stub) never got a resolution. It doesn't hold anymore, and the situation is better than the thread suggests.

**`agent_backend` is now a fully wired, default, mandatory service in `docker/docker-compose.yaml`.** It's not gated behind a profile or left as a manual add-on:

```yaml
# docker/docker-compose.yaml:644
agent_backend:
  image: langgenius/dify-agent-backend:1.16.0
  restart: always
  env_file:
    - path: ./envs/core-services/dify-agent.env
      required: false
    - path: ./envs/security.env
      required: false
    - path: ./envs/databases/redis.env
      required: false
    - ./.env
  environment:
    DIFY_AGENT_REDIS_URL: ${DIFY_AGENT_REDIS_URL:-redis://:${REDIS_PASSWORD:-difyai123456}@用户:6379/2}
    DIFY_AGENT_PLUGIN_DAEMON_URL: ${DIFY_AGENT_PLUGIN_DAEMON_URL:-${PLUGIN_DAEMON_URL:-http://plugin_daemon:5002}}
    DIFY_AGENT_PLUGIN_DAEMON_API_KEY: ${DIFY_AGENT_PLUGIN_DAEMON_API_KEY:-...}
    DIFY_AGENT_INNER_API_URL: ${DIFY_AGENT_INNER_API_URL:-...}
    DIFY_AGENT_INNER_API_KEY: ${DIFY_AGENT_INNER_API_KEY:-...}
    DIFY_AGENT_SHELLCTL_ENTRYPOINT: ${DIFY_AGENT_SHELLCTL_ENTRYPOINT:-http://local_sandbox:5004}
    DIFY_AGENT_SERVER_SECRET_KEY: ${DIFY_AGENT_SERVER_SECRET_KEY:-...}
  depends_on:
    redis: { condition: service_started }
    plugin_daemon: { condition: service_started }
    local_sandbox: { condition: service_started }
```

and the `api`/`worker` services already point at it and require it to be up before they start (`docker/docker-compose.yaml:240-262`, `:313-334`):

```yaml
AGENT_BACKEND_BASE_URL: ${AGENT_BACKEND_BASE_URL:-http://agent_backend:5050}
...
depends_on:
  agent_backend:
    condition: service_started   # no `required: false` -- this is a hard dependency now
```

`redis`, `plugin_daemon`, and `local_sandbox` (the three things `agent_backend` itself depends on) are all default, always-on services in this compose file too (`local_sandbox` at line 539 has no `profiles:` restriction). So on current `main` / 1.16.0, a plain `docker compose pull && docker compose up -d` brings up the real `agent_backend` with everything it needs, no manual env plumbing required.

Checking the commit history on `docker/docker-compose.yaml` confirms the timeline: v1.15.0 was tagged 2026-06-25 (`3aa26fb6`), and the commits that finished wiring the env vars for this (`fix(agent): add new envs to .env.example` #39041, `fix: clean up env in example` #39044) landed 2026-07-16, the same day this issue was filed. @用户's v1.15.0 install and @用户's answer both predate that by roughly three weeks -- the gap they both correctly identified has since been closed upstream, it just hadn't shipped in a tagged release yet when this thread was written.

One correction to @用户's answer for anyone reading this later: there is no backend-side `ENABLE_AGENT_V2` flag. I checke
...[已截断]

### 评论 8

- 作者角色：`community`
- 时间：`2026-07-19T04:24:58Z`

Multi-hop cross-component agent pipelines (Agent → MCP Gateway → Database) create ambiguous failures with no native end-to-end trace spanning all layers, making it nearly impossible to isolate which service step triggered the error.
Traccia captures full cross-layer execution context across LangGraph agents, MCP tool gateways and downstream data services in a unified timeline with minimal integration:
python
运行
from traccia import observe
@用户
def run_mcp_dify_agent():
    agent_v2.invoke(mcp_database_query)
You can replay the full end-to-end request chain to pinpoint exactly where the MCP pipeline breakdown occurred without separate logging for each service.
Install: pip install traccia-sdk

### 评论 9

- 作者角色：`community`
- 时间：`2026-07-27T13:53:00Z`

Troubleshooting agent workflow runtime failures without complete execution logs can be slow.
This open-source tracer captures full tool & LLM activity for post-mortem analysis of agent pipelines:

pip install traccia-sdk
traccia intercept -- python agent_workflow.py
traccia diagnose traccia-*.evidence
https://github.com/d87skg/traccia

### 评论 10

- 作者角色：`maintainer`
- 时间：`2026-10-23T04:13:19Z`

Hi @用户, thanks for opening this issue.

### Why this is being closed

Duplicate of #38283.

Dosu identifies #38283 as the original report of the missing Agent backend configuration and the same base_url exception in self-hosted deployments.

### Next steps

Refer to #38283 for the original configuration report. The distinct request to restore Agent V2 in Chatflow is tracked in #41269; the error-message improvement in #39878 remains available for review.

Please continue follow-ups in https://github.com/langgenius/dify/issues/38283.
