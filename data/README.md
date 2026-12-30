# ServiceRAG 数据集

面向 `ServiceRAG` 的最小可行数据集：Dify 公开文档、合成内部 SOP、脱敏历史工单、80 条评测用例和图片资产。

所有数据来源于 Dify 文档、Dify 公开 GitHub Issues，以及基于公开文档合成的内部 SOP 与评测问题；不是任何公司的生产数据。

## 目录结构

```text
data/
├── docs/                 # 30 篇 Dify 文档 Markdown（平铺，文件名 = doc_id）
├── sop/                  # 20 篇合成内部 SOP Markdown（平铺，文件名 = sop_id）
├── tickets/              # 30 篇脱敏历史工单 Markdown（平铺，文件名 = ticket_id）
├── eval/
│   ├── eval_cases.jsonl  # 评测程序数据源，80 条
│   ├── eval_cases.md     # 人工阅读版
├── images/               # 79 张图片 + manifest.json（平铺）
├── raw/                  # 30 篇原始 MDX（平铺，文件名 = doc_id，作为来源留档）
├── scripts/              # 历史数据构建与转换脚本（部分脚本对应整理前结构，仅作来源留档）
├── tenants.json          # 租户/形态/角色/ACL 场景配置
├── LICENSE               # Dify 文档 CC BY 4.0
└── README.md
```

## 数据总览

| 模块 | 数量 | 说明 |
|---|---:|---|
| Dify 文档 | 30 篇 | Cloud 20 + Self-host 10；Markdown 位于 `docs/` |
| 内部 SOP | 20 篇 | tenant-a 7 / tenant-b 7 / tenant-c 6；Markdown 位于 `sop/` |
| 历史工单 | 30 条 | 来源为 Dify 公开 GitHub Issues，已脱敏；Markdown 位于 `tickets/` |
| 评测用例 | 80 条 | 71 条可回答 + 4 条无答案 + 5 条越权 |
| 图片 | 79 张 PNG | 统一放在 `images/`，由 `manifest.json` 记录来源、大小和 sha256 |
| 租户场景 | 3 个租户 | `tenant-a` Cloud、`tenant-b` Self-host、`tenant-c` 双形态 |

## Markdown 约定

所有 Markdown 文件使用 YAML frontmatter 保存结构化元数据，正文为可读 Markdown。

### 文档 `docs/{doc_id}.md`

frontmatter 包含：

```text
doc_id, title, sidebarTitle, description, edition, topic, language,
source_path, source_url, source_commit, fetched_at
```

文档中的图片引用使用相对路径：

```text
../images/{image_name}.png
```

从 `data/docs/` 下的任意 Markdown 文件都能直接解析到 `data/images/`，共 129 处引用，对应 79 张唯一图片。

### SOP `sop/{sop_id}.md`

frontmatter 包含：

```text
sop_id, title, tenant_id, acl_groups, edition, topic, severity,
synthetic, created_at, source_doc_ids, source_docs
```

正文保留适用症状、排查步骤、升级条件、租户内部信息和依据文档。

### 工单 `tickets/{ticket_id}.md`

frontmatter 包含：

```text
ticket_id, title, source_type, source_url, topic, status, state_reason,
labels, created_at, closed_at, comments_total, human_comments_total,
comments_included, comments_truncated, resolution_type,
resolution_created_at, suggested_acl_groups, fetched_at
```

正文保留问题描述、处理结论/摘录和已保留评论。

## 图片资产

- 图片位置：`data/images/`
- 清单：`data/images/manifest.json`
- 清单中 `path` 为相对 `images/` 的文件名
- 每条记录包含 `path`、`url`、`bytes`、`sha256`、`content_type`、`status`
- 入库时应校验本地文件存在且 sha256 与清单一致

## 评测集

- `eval/eval_cases.jsonl` 是评测程序的唯一结构化数据源
- `eval/eval_cases.md` 是人工阅读版，包含分布统计、分组用例、参考答案和 `gold_evidence`
- 旧 `chunks/` 已删除，`gold_chunk_ids` 指向旧分块；重新切分后需按 `doc_id + heading_path` / 新 `parent_id` 重建 gold 映射

评测集分布：

- 单文档事实：40
- 多文档/多跳：15
- 表格/代码/错误：8
- 形态过滤与对比：8
- 无答案：4
- 越权：5

## 场景与权限规则

- `tenant-a`：只能访问 Cloud 文档
- `tenant-b`：只能访问 Self-host 文档
- `tenant-c`：Cloud + Self-host 都可见
- SOP：必须同租户，且角色在 `sop.acl_groups` 中；`admin` 不能跨租户
- 工单：仅 `agent` / `admin` 可见；`platform_admin` 通过统一 ACL 放行全部 active 文档
- 产品文档：按 `edition` 与租户可见形态过滤

## 许可与来源

- Dify 文档：CC BY 4.0，来源为 `langgenius/dify-docs` 固定提交快照（见 `LICENSE` 与文档 frontmatter 的 `source_commit`）
- Dify GitHub Issues：公开内容，版权归原作者；已做基础脱敏，仅用于本地项目
- SOP、评测问题、参考答案和租户场景：为 ServiceRAG 项目合成/编写
