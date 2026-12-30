---
doc_id: dify-cloud-knowledge-create-knowledge-introduction
title: 创建即用型知识库
sidebarTitle: 概述
description: ''
edition: cloud
topic: ingestion
language: zh
source_path: zh/cloud/use-dify/knowledge/create-knowledge/introduction.mdx
source_url: https://docs.dify.ai/zh/cloud/use-dify/knowledge/create-knowledge/introduction
source_commit: 86c55d550bb46912bcb3989d899498640af97305
fetched_at: '2026-12-25T04:08:10+00:00'
---

> 本文档由 AI 自动翻译。如有任何不准确之处，请参考 [英文原版](/en/cloud/use-dify/knowledge/create-knowledge/introduction)。

创建即用型知识库的步骤如下：

1. 点击 **知识库** > **创建** > **创建即用型知识库**。然后，[上传本地文件](/zh/cloud/use-dify/knowledge/create-knowledge/import-text-data/readme)、[从 Notion 导入数据](/zh/cloud/use-dify/knowledge/create-knowledge/import-text-data/sync-from-notion)、[从网页导入数据](/zh/cloud/use-dify/knowledge/create-knowledge/import-text-data/sync-from-website)，或创建一个空的知识库。

2. [指定分段设置](/zh/cloud/use-dify/knowledge/create-knowledge/chunking-and-cleaning-text)。该阶段是内容的预处理与数据结构化过程，长文本将会被划分为多个内容分段。你可以在此环节预览文本的分段效果。

3. [指定索引方式和检索设置](/zh/cloud/use-dify/knowledge/create-knowledge/setting-indexing-methods)。知识库在接收到用户查询问题后，按照预设的检索方式在已有的文档内查找相关内容，提取出高度相关的信息片段供语言模型生成高质量答案。

4. 等待数据处理完成，完成知识库的创建。

![完成知识库的创建](../images/create-knowledge-embedding-completed.png)
