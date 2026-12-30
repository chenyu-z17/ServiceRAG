---
ticket_id: DFY-ISSUE-14352
title: 404 error when I sumbit apikey of Gemini
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14352
topic: model_providers
status: closed
state_reason: completed
labels:
- 🐞 bug
- cloud
created_at: '2025-02-25T23:44:29Z'
closed_at: '2025-02-27T10:05:00Z'
comments_total: 33
human_comments_total: 32
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-07-03T10:28:41Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# 404 error when I sumbit apikey of Gemini

> 脱敏历史工单 · `DFY-ISSUE-14352` · 主题 `model_providers` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14352` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14352> |
| topic | `model_providers` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug`、`cloud` |
| created_at | `2025-02-25T23:44:29Z` |
| closed_at | `2025-02-27T10:05:00Z` |
| comments_total | 33 |
| human_comments_total | 32 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-07-03T10:28:41Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.15.3

### Cloud or Self Hosted

Cloud

### Steps to reproduce

On the website https://cloud.dify.ai/, when submitting the API key for the Gemini model, the system returned the following error: '404 models/gemini-pro is not found for API version v1beta, or is not supported for generateContent. Call ListModels to see the list of available models and their supported methods.' How can this be resolved?

### ✔️ Expected Behavior

_No response_

### ❌ Actual Behavior

_No response_

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-07-03T10:28:41Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> I had the same issue, but reinstalling the plugin fixed it.
>
> ## Solution Steps
>
> 1. Click on the plugin icon in the top right corner of the screen
> [图片]
>
> 3. Remove the Gemini plugin
> [图片]
>
> 5. Search for "gemini" from "Explore Marketplace" and reinstall the plugin
> [图片]
>
> This allowed me to set up the API key successfully.

## 评论（展示 10 / 人工评论 32 / 全部 33，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-02-26T01:11:17Z`

I've checked the availability of the api key and my same gemini key, works fine in the Cherry studio client, so it shouldn't be a key issue. There really isn't anything else I can troubleshoot with cloud dify.

### 评论 2

- 作者角色：`community`
- 时间：`2025-02-26T01:33:52Z`

The issue arises because Dify uses the `gemini-pro` model to validate your API key, but this model has been deprecated. It will be resolved in the upcoming version.

### 评论 3

- 作者角色：`community`
- 时间：`2025-02-28T09:12:22Z`

> > > Issues persist after updating to the latest version.
> > > Gemini API integrates without errors, but calling Gemini 2.0 Pro results in an error.
> > > [图片]
> >
> >
> > sorry for this, a PR has been submitted to address it: [langgenius/dify-official-plugins#324](https://github.com/langgenius/dify-official-plugins/pull/324)
>
> Problem solved. Many thx!

After several function calls, the issue again persists.

### 评论 4

- 作者角色：`community`
- 时间：`2025-02-28T14:47:26Z`

I have been trying this problem on Cloud Dify for the past two days, but it seems that I still get an error 404

### 评论 5

- 作者角色：`community`
- 时间：`2025-03-04T13:53:08Z`

bonjour , j ai eu le meme probleme et j ai pue le ressoudre

le probleme c est que le modele gemini-pro a ete modifie par gemini-2.0-flash

alor dans votre code il suffit de change le models utilise par gemini-2.0-flash

`const model = genAI.getGenerativeModel({ model: "gemini-pro" });    ===>  const model = genAI.getGenerativeModel({ model: "gemini-2.0-flash" });`

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-06T16:32:29Z`

> bonjour , j ai eu le meme probleme et j ai pue le ressoudre
>
> le probleme c est que le modele gemini-pro a ete modifie par gemini-2.0-flash
>
> alor dans votre code il suffit de change le models utilise par gemini-2.0-flash
>
> `const model = genAI.getGenerativeModel({ model: "gemini-pro" }); ===> const model = genAI.getGenerativeModel({ model: "gemini-2.0-flash" });`

Où se trouve le fichier à modifier et quel est le nom du fichier ?

### 评论 7

- 作者角色：`community`
- 时间：`2025-03-13T18:58:26Z`

I have also faced the same issue first I was using the "gemini-pro" model but when I changed it to "gemini-1.5-flash" this resolved my issue.
I think this was due to the new update because this was working when I first implemented it in Oct 2024.

### 评论 8

- 作者角色：`community`
- 时间：`2025-06-23T02:14:00Z`

Hi, I'm using Dify Cloud and the problem persists:

404 models/gemini-pro is not found for API version v1beta, or is not supported for generateContent. Call ListModels to see the list of available models and their supported methods.

I'm not currently using Gemini in any chat. Is there any forecast for a definitive fix? Why does Dify validate the list of models when registering the API Key? @用户

### 评论 9

- 作者角色：`community`
- 时间：`2025-06-25T13:38:36Z`

Hi, to this day the problem persist, im using the docker installation and i can not add the gemini api key due to this error

### 评论 10

- 作者角色：`community`
- 时间：`2025-07-03T10:28:41Z`

I had the same issue, but reinstalling the plugin fixed it.

## Solution Steps

1. Click on the plugin icon in the top right corner of the screen
[图片]

3. Remove the Gemini plugin
[图片]

5. Search for "gemini" from "Explore Marketplace" and reinstall the plugin
[图片]

This allowed me to set up the API key successfully.
