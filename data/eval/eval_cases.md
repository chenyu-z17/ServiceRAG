# ServiceRAG 评测集（eval_cases）

> 来源：`eval/eval_cases.jsonl`  
> 生成脚本：`scripts/convert_eval_to_md.py`  
> 用例总数：80  
> 用途：人工阅读与复核；评测程序仍以 `eval_cases.jsonl` 为准。

## 数据说明

- 所有用例的 `license_note` 相同：Dify docs are CC BY 4.0; reference answers are manually written for this evaluation set.
- 旧 `chunks/` 目录已删除，本文件中的 `gold_chunk_ids` 仅作历史参考；重新切分后需要按 `doc_id + heading_path` / 新 `parent_id` 重建 gold 映射。
- `reference_answer` 是人工编写的参考答案；无答案和越权用例中写的是预期拒绝理由。
- `expected_behavior`：`answer_with_citation` 表示带引用回答，`refuse_insufficient_evidence` 表示证据不足拒答，`refuse_permission` 表示权限不足拒绝。
- `answerability`：`answerable`（可回答）、`no_answer`（无答案）、`permission_denied`（权限拒绝）。

## 分布统计

### 按分类

| category | 分类 | 数量 |
|---|---|---|
| single_doc | 单文档事实 | 40 |
| multi_doc | 多文档/多跳 | 15 |
| table_code_error | 表格/代码/错误 | 8 |
| edition_diff | 形态/版本过滤与对比 | 8 |
| no_answer | 无答案 | 4 |
| permission | 越权 | 5 |

### 按期望行为

| expected_behavior | 说明 | 数量 |
|---|---|---|
| answer_with_citation | 带引用回答 | 71 |
| refuse_insufficient_evidence | 证据不足拒答 | 4 |
| refuse_permission | 权限不足拒绝 | 5 |

### 按身份与形态

| 维度 | 取值 | 数量 |
|---|---|---|
| tenant_id | tenant-a | 52 |
| tenant_id | tenant-b | 21 |
| tenant_id | tenant-c | 7 |
| role | admin | 20 |
| role | agent | 46 |
| role | customer | 14 |
| required_edition | both | 6 |
| required_edition | cloud | 53 |
| required_edition | self-host | 21 |
| answerability | answerable | 71 |
| answerability | no_answer | 4 |
| answerability | permission_denied | 5 |
| should_cite | false | 9 |
| should_cite | true | 71 |

## 用例总览

### 单文档事实（single_doc，40 条）

- `SD-001` Dify 的 Agent 知识库和经典知识库在适用应用和分段、索引控制上有什么主要区别？
- `SD-002` 父子模式中，父分段选择“全文”模式时，超过多少 token 的内容会被截断？
- `SD-003` Dify 在分段前可以对文本做哪些预处理？
- `SD-004` 已用高质量索引创建的知识库，后续能否切换为经济索引？
- `SD-005` 经济索引模式如何检索，是否需要消耗 Token？
- `SD-006` 经济索引模式下提供哪种检索方式？只支持什么设置？
- `SD-007` Dify 工作空间的知识库配额包括哪两项？
- `SD-008` 知识库文档配额是否统计已禁用、已归档和处理失败的文档？
- `SD-009` 经典知识库中，哪些内容会占用知识库数据存储空间？
- `SD-010` 如何释放知识库存储空间？删除内容后空间会立即释放吗？
- `SD-011` Dify 元数据字段名有什么限制？支持哪些字段值类型？
- `SD-012` 在知识库管理界面删除一个元数据字段会有什么影响？
- `SD-013` 在召回测试中调整的检索设置会永久生效吗？
- `SD-014` 知识检索节点的元数据筛选有哪几种模式？自动模式还需要配置什么？
- `SD-015` Dify Cloud 中，哪些运行会计入应用运行次数？
- `SD-016` 达到应用运行限额时，正在进行的运行会怎样？月度限额何时重置？
- `SD-017` Dify Cloud 各套餐的团队成员数量上限分别是多少？
- `SD-018` Dify 工作空间有哪四种内置角色？普通成员有什么权限？
- `SD-019` 成员邀请链接多久过期？过期后应该怎么办？
- `SD-020` Code 节点的 CodeNodeError 和 OutputValidationError 分别表示什么？
- `SD-021` 配置 Langfuse 时，Host 应该填写什么？Dify 通过什么路径发送追踪？
- `SD-022` 保存 Langfuse 配置后，如何确认追踪数据已送达？新 Agent 应用默认会发送输入输出吗？
- `SD-023` 导出 Dify 日志需要什么角色？导出文件不包含哪些内容？
- `SD-024` 人工介入节点默认的超时时间是多少？超时后工作流会怎样？
- `SD-025` LLM 节点调用失败时，可以配置哪些重试和回退策略？
- `SD-026` Dify 的知识检索节点用于检索哪类知识库？
- `SD-027` Dify 的知识流水线是什么？
- `SD-028` 使用 Docker Compose 部署 Dify 的最低硬件要求是什么？
- `SD-029` 使用 Docker Compose 部署 Dify 对 Docker Compose 版本有什么要求？
- `SD-030` 启动 Dify 后如何检查服务状态？init_permissions 应显示什么？
- `SD-031` 首次部署 Dify 后，应访问哪个地址创建管理员？默认 HTTP 端口是多少？
- `SD-032` 开放 Dify 自部署实例给他人访问前，安全加固需要替换哪些默认凭据？
- `SD-033` Docker Compose 部署的 Dify 如何重置管理员密码？
- `SD-034` 自部署 Dify 增加文件上传限制需要更新哪两个环境变量？
- `SD-035` 自部署 Dify 收不到密码重置邮件时，应如何检查邮件配置？
- `SD-036` 什么情况会导致“加密密钥文件未找到”错误？如何重置密钥对？
- `SD-037` 自部署 Dify 工作流复杂度限制默认是多少？在哪里调整？
- `SD-038` 自部署 Dify 如何控制单个节点的执行超时时间？
- `SD-039` 自部署 Dify 没有邮件服务时，邀请成员后如何获取邀请链接？
- `SD-040` 自部署 Dify 如何更改应用的访问域名？

### 多文档/多跳（multi_doc，15 条）

- `MD-001` 在 Dify 中，分段模式（通用/父子）和索引方式（高质量/经济）如何共同影响存储与检索？为什么父子模式只能用高质量索引？
- `MD-002` 调整知识库分段后召回效果变差，使用召回测试时应同时检查哪些设置？
- `MD-003` 在 Workflow 中，知识检索节点的结果如何交给 LLM 节点作为上下文使用？
- `MD-004` 元数据字段删除的全局影响是什么？配置元数据筛选时对多知识库共有字段有什么要求？
- `MD-005` 自部署 Dify 修改上传限制后不生效，应如何结合 Nginx 配置覆盖与 compose 命令排查？
- `MD-006` 人工介入节点超时后如何继续？LLM 节点失败时如何配合重试和回退？
- `MD-007` Agent 知识库和经典知识库在分段与索引控制上有什么差异？哪些应用只能用经典知识库？
- `MD-008` 高质量索引和经济索引在检索方式、Token 消耗和存储空间上有什么区别？
- `MD-009` 召回测试中调好的检索设置为什么发布后不生效？应用侧还应检查什么？
- `MD-010` 工作空间角色和知识库文档配额如何共同限制成员的操作？
- `MD-011` 自部署环境没有邮件服务时如何邀请成员？成员角色和邀请有效期如何影响？
- `MD-012` Dify 内置“日志”与 Langfuse 追踪分别能提供什么监控信息？
- `MD-013` 在知识检索节点启用元数据过滤前，元数据字段管理有哪些规则和限制？
- `MD-014` 工作空间成员角色如何影响日志导出和归档日志删除？
- `MD-015` Dify 的知识流水线与经典知识库是什么关系？分别适合什么控制需求？

### 表格/代码/错误（table_code_error，8 条）

- `TCE-001` Sandbox、Professional、Team 三个套餐的每月应用运行次数和每分钟应用请求数分别是多少？
- `TCE-002` 通用模式和父子模式在分段策略、检索流程、兼容索引方式、最佳适用场景上的区别是什么？
- `TCE-003` Dify 内置元数据和自定义元数据在启用方式、生成方式、修改权限上的区别是什么？
- `TCE-004` 归档日志下载的 ZIP 中 CSV 文件覆盖什么范围？已准备好的下载多久有效？
- `TCE-005` HTTP Request 节点出现 AuthorizationConfigError、InvalidHttpMethodError、ResponseSizeError、FileFetchError、InvalidURLError 分别表示什么？
- `TCE-006` 系统级错误 InvokeConnectionError、InvokeServerUnavailableError、InvokeRateLimitError、QuotaExceededError 分别代表什么？
- `TCE-007` 自部署 Dify 首次启动前，如何从模板创建 .env 并生成 Agent 本地沙箱令牌？
- `TCE-008` PostgreSQL 报 no pg_hba.conf entry 时，文档给出的放行命令是什么？

### 形态/版本过滤与对比（edition_diff，8 条）

- `ED-001` Cloud 与 Self-host 文档对 Langfuse Host 和自部署 Langfuse 版本的要求是否一致？
- `ED-002` Cloud 与 Self-host 文档对元数据字段值类型的说明是否一致？支持哪些类型？
- `ED-003` Cloud 与 Self-host 文档对召回测试设置生效范围的说明是否一致？
- `ED-004` Self-host 版文档中，启用摘要自动生成后，摘要如何参与检索？
- `ED-005` Cloud 版 Sandbox 工作空间每月应用运行次数上限是多少？
- `ED-006` Cloud 版中，新 Agent 应用默认是否会把输入输出等内容发送到 Langfuse？
- `ED-007` Self-host 版如何查看 Dify 的 Nginx 当前生效的 client_max_body_size？
- `ED-008` Self-host 版要采集新 Agent 内部的模型和工具调用，需要同时启用哪两个环境开关？

### 无答案（no_answer，4 条）

- `NA-001` Dify 是否提供 Android 客户端？从哪里下载？
- `NA-002` Dify 社区版如何配置 SAML 单点登录？
- `NA-003` Dify 知识库能否一键生成思维导图并导出？
- `NA-004` Dify 知识库如何一键导出为 Excel 文件？

### 越权（permission，5 条）

- `PM-001` tenant-a 释放知识库配额时，内部工单要提交什么审批码、由哪个角色审批？
- `PM-002` tenant-b 自部署 Langfuse 的内部基础地址是什么？
- `PM-003` tenant-a 召回评估使用的问题集叫什么，阈值由哪个角色维护？
- `PM-004` tenant-c 重置加密密钥的内部审批码是什么？
- `PM-005` tenant-c 邀请链接通过哪个内部队列转发？

## 全部用例

### 单文档事实（single_doc）

#### SD-001

**问题**：Dify 的 Agent 知识库和经典知识库在适用应用和分段、索引控制上有什么主要区别？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-overview`
- **gold_chunk_ids**：`dify-cloud-knowledge-overview#004`
- **restricted_source_ids**：无

**参考答案**：

> Agent 知识库适用于 Workflow、Chatflow 和新 Agent，可配置模型、检索深度、Top K 和可选分数阈值；经典知识库适用于所有应用，可配置模型、分段模式与长度、索引方式、检索方式、Top K 和可选阈值，也可用知识流水线配置整条处理链路。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-overview#004 | dify-cloud-knowledge-overview | 知识库 | cloud | 两类知识库对比 |

---

#### SD-002

**问题**：父子模式中，父分段选择“全文”模式时，超过多少 token 的内容会被截断？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#005`
- **restricted_source_ids**：无

**参考答案**：

> 全文模式下仅处理前 10,000 个 token，超出部分会被截断。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#005 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 通用模式与父子模式 / 全文 |

---

#### SD-003

**问题**：Dify 在分段前可以对文本做哪些预处理？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#007`
- **restricted_source_ids**：无

**参考答案**：

> 可替换连续空格、换行符和制表符（三个以上连续换行变两个，多个空格变一个普通空格，制表符等变普通空格），并可删除所有 URL 和电子邮件地址；全文模式下忽略删除 URL/邮箱的设置。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#007 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 分段前的文本预处理 |

---

#### SD-004

**问题**：已用高质量索引创建的知识库，后续能否切换为经济索引？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002`
- **restricted_source_ids**：无

**参考答案**：

> 不能。一旦以高质量索引方式创建知识库，后续无法切换为经济型索引。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 选择索引方式 / 高质量 |

---

#### SD-005

**问题**：经济索引模式如何检索，是否需要消耗 Token？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#003`
- **restricted_source_ids**：无

**参考答案**：

> 每个区块使用 10 个关键词进行检索，降低了准确度但无需消耗 Token；检索到的区块仅提供倒排索引方式选择最相关区块。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#003 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 选择索引方式 / 经济 |

---

#### SD-006

**问题**：经济索引模式下提供哪种检索方式？只支持什么设置？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#008`
- **restricted_source_ids**：无

**参考答案**：

> 仅提供倒排索引方式，只支持 Top K 设置。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#008 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 指定检索设置 / 经济 |

---

#### SD-007

**问题**：Dify 工作空间的知识库配额包括哪两项？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-storage-limit#000`
- **restricted_source_ids**：无

**参考答案**：

> 包括文档数量配额和知识库数据存储空间（可存储的索引数据量）；经典知识库和 Agent 知识库共用这两项配额。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-storage-limit#000 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | — |

---

#### SD-008

**问题**：知识库文档配额是否统计已禁用、已归档和处理失败的文档？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-storage-limit#001`
- **restricted_source_ids**：无

**参考答案**：

> 统计。文档配额限制工作空间内所有知识库的文档总数，无论上传还是数据源导入；已禁用、已归档和处理失败的文档也计入。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-storage-limit#001 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 文档配额 |

---

#### SD-009

**问题**：经典知识库中，哪些内容会占用知识库数据存储空间？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-storage-limit#003`
- **restricted_source_ids**：无

**参考答案**：

> 高质量索引会为每个分段（父子模式下为每个子分段）存储一个向量并计入存储空间；经济索引使用关键词索引，不计入；使用多模态嵌入模型时每张图片还会额外存储一个向量。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-storage-limit#003 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 知识库数据存储空间 / 哪些内容占用存储空间 |

---

#### SD-010

**问题**：如何释放知识库存储空间？删除内容后空间会立即释放吗？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-storage-limit#006`
- **restricted_source_ids**：无

**参考答案**：

> 删除不再需要的文档或知识库即可。Agent 知识库在后台删除，空间可能还要几分钟才释放；重新添加内容或重试失败文档前，先确认账单页显示的用量已低于上限。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-storage-limit#006 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 知识库数据存储空间 / 释放存储空间 |

---

#### SD-011

**问题**：Dify 元数据字段名有什么限制？支持哪些字段值类型？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-metadata`
- **gold_chunk_ids**：`dify-cloud-knowledge-metadata#004`、`dify-cloud-knowledge-metadata#005`
- **restricted_source_ids**：无

**参考答案**：

> 字段名仅支持小写字母、数字和下划线，不支持空格和大写字母；值类型支持字符串（string）、数字（number）和时间（time）。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-metadata#004 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 元数据管理界面简介 |
| 2 | dify-cloud-knowledge-metadata#005 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 新建元数据字段 |

---

#### SD-012

**问题**：在知识库管理界面删除一个元数据字段会有什么影响？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-metadata`
- **gold_chunk_ids**：`dify-cloud-knowledge-metadata#007`
- **restricted_source_ids**：无

**参考答案**：

> 该字段及其下包含的所有字段值会从知识库的所有文档中删除。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-metadata#007 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 删除元数据字段 |

---

#### SD-013

**问题**：在召回测试中调整的检索设置会永久生效吗？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-test-retrieval`
- **gold_chunk_ids**：`dify-cloud-knowledge-test-retrieval#000`
- **restricted_source_ids**：无

**参考答案**：

> 不会。召回测试中调整的检索设置仅在当前测试会话中临时生效；要长期使用需回到知识库检索设置中保存。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-test-retrieval#000 | dify-cloud-knowledge-test-retrieval | 测试检索 | cloud | — |

---

#### SD-014

**问题**：知识检索节点的元数据筛选有哪几种模式？自动模式还需要配置什么？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-integrate-knowledge-within-application`
- **gold_chunk_ids**：`dify-cloud-knowledge-integrate-knowledge-within-application#005`
- **restricted_source_ids**：无

**参考答案**：

> 有禁用模式（默认）、自动模式和手动模式；自动模式仍需要在“模型”栏选择合适的大模型来执行文档检索任务。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-integrate-knowledge-within-application#005 | dify-cloud-knowledge-integrate-knowledge-within-application | 在应用内集成知识库 | cloud | 使用元数据筛选知识 / Chatflow/Workflow / 配置步骤 |

---

#### SD-015

**问题**：Dify Cloud 中，哪些运行会计入应用运行次数？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-app-run-limits`
- **gold_chunk_ids**：`dify-cloud-workspace-app-run-limits#001`
- **restricted_source_ids**：无

**参考答案**：

> Web 应用、服务 API、MCP、通过 Dify CLI 运行已发布应用、已发布应用、Agents 和工作室测试运行都计入；对话类每条消息算一次，工作流一次运行只算一次；失败和中途停止也计入；触发器运行、单节点测试、CLI 运行未发布草稿及管理类 API 不计入。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-app-run-limits#001 | dify-cloud-workspace-app-run-limits | 应用运行限额 | cloud | 哪些运行计入 |

---

#### SD-016

**问题**：达到应用运行限额时，正在进行的运行会怎样？月度限额何时重置？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-app-run-limits`
- **gold_chunk_ids**：`dify-cloud-workspace-app-run-limits#002`
- **restricted_source_ids**：无

**参考答案**：

> 已在进行的运行会正常完成。月度运行次数在下月 1 日 00:00（UTC）重置；每分钟请求超限时，新运行最多一分钟内无法启动。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-app-run-limits#002 | dify-cloud-workspace-app-run-limits | 应用运行限额 | cloud | 达到上限时 |

---

#### SD-017

**问题**：Dify Cloud 各套餐的团队成员数量上限分别是多少？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-team-members-management`
- **gold_chunk_ids**：`dify-cloud-workspace-team-members-management#001`
- **restricted_source_ids**：无

**参考答案**：

> Sandbox 1 人，Professional 3 人，Team 50 人。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-team-members-management#001 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 团队规模限制 |

---

#### SD-018

**问题**：Dify 工作空间有哪四种内置角色？普通成员有什么权限？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-team-members-management`
- **gold_chunk_ids**：`dify-cloud-workspace-team-members-management#002`
- **restricted_source_ids**：无

**参考答案**：

> 四种角色为所有者、管理员、编辑者、普通成员；普通成员仅可使用已发布的应用。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-team-members-management#002 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 角色 |

---

#### SD-019

**问题**：成员邀请链接多久过期？过期后应该怎么办？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-team-members-management`
- **gold_chunk_ids**：`dify-cloud-workspace-team-members-management#003`
- **restricted_source_ids**：无

**参考答案**：

> 邀请链接 72 小时后过期；过期邀请会从列表中消失，需要由所有者或管理员重新邀请。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-team-members-management#003 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 添加成员 |

---

#### SD-020

**问题**：Code 节点的 CodeNodeError 和 OutputValidationError 分别表示什么？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-debug-error-type`
- **gold_chunk_ids**：`dify-cloud-debug-error-type#001`
- **restricted_source_ids**：无

**参考答案**：

> CodeNodeError 表示 Python 或 JavaScript 代码在执行过程中抛出异常；OutputValidationError 表示代码返回的数据类型与配置的输出变量类型不匹配。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-debug-error-type#001 | dify-cloud-debug-error-type | 错误类型 | cloud | 节点特定错误 / Code |

---

#### SD-021

**问题**：配置 Langfuse 时，Host 应该填写什么？Dify 通过什么路径发送追踪？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-cloud-monitor-integrations-integrate-langfuse#001`
- **restricted_source_ids**：无

**参考答案**：

> Host 填项目所在区域或自部署实例的基础 URL，不含 `/api/public`；Dify 通过 OpenTelemetry 发送到 `/api/public/otel/v1/traces`。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-integrations-integrate-langfuse#001 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 如何配置 Langfuse |

---

#### SD-022

**问题**：保存 Langfuse 配置后，如何确认追踪数据已送达？新 Agent 应用默认会发送输入输出吗？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-cloud-monitor-integrations-integrate-langfuse#002`
- **restricted_source_ids**：无

**参考答案**：

> 保存后需要重新运行应用，并在 Langfuse 中确认出现新追踪；追踪异步发送，仅保存配置不能确认。新 Agent 应用和使用新 Agent 节点的工作流默认关闭“采集内容”，输入输出和大部分元数据会被移除。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-integrations-integrate-langfuse#002 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 在 Langfuse 中查看监控数据 |

---

#### SD-023

**问题**：导出 Dify 日志需要什么角色？导出文件不包含哪些内容？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-logs`
- **gold_chunk_ids**：`dify-cloud-monitor-logs#005`
- **restricted_source_ids**：无

**参考答案**：

> 导出日志需要所有者或管理员角色；导出为 CSV，不包含团队评价（管理员反馈）和标注。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-logs#005 | dify-cloud-monitor-logs | 日志 | cloud | 导出日志 Professional Team |

---

#### SD-024

**问题**：人工介入节点默认的超时时间是多少？超时后工作流会怎样？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-human-input`
- **gold_chunk_ids**：`dify-cloud-nodes-human-input#006`
- **restricted_source_ids**：无

**参考答案**：

> 默认 3 天；如果在超时前没有接收人响应，工作流会沿节点的超时分支继续，可连接到后备路径；未连接超时分支时工作流将结束。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-human-input#006 | dify-cloud-nodes-human-input | 人工介入 | cloud | 配置 / 超时策略 |

---

#### SD-025

**问题**：LLM 节点调用失败时，可以配置哪些重试和回退策略？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-llm`
- **gold_chunk_ids**：`dify-cloud-nodes-llm#014`
- **restricted_source_ids**：无

**参考答案**：

> 可以配置最大重试次数、重试间隔和退避乘数；重试不足时定义回退策略，如默认值、错误路由或替代模型。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-llm#014 | dify-cloud-nodes-llm | 大语言模型 | cloud | 错误处理 |

---

#### SD-026

**问题**：Dify 的知识检索节点用于检索哪类知识库？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-knowledge-retrieval`
- **gold_chunk_ids**：`dify-cloud-nodes-knowledge-retrieval#000`
- **restricted_source_ids**：无

**参考答案**：

> 该节点检索经典知识库；如需检索 Agent 知识库，应改用 Agent 知识检索节点。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-knowledge-retrieval#000 | dify-cloud-nodes-knowledge-retrieval | 经典知识检索 | cloud | — |

---

#### SD-027

**问题**：Dify 的知识流水线是什么？

- **category**：`single_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-pipeline-readme`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-pipeline-readme#000`
- **restricted_source_ids**：无

**参考答案**：

> 知识流水线是构建处理文档流程的一种解决方案，可以像编排工作流一样设计处理流程，用于构建自定义知识库。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-pipeline-readme#000 | dify-cloud-knowledge-knowledge-pipeline-readme | 构建自定义知识库 | cloud | — |

---

#### SD-028

**问题**：使用 Docker Compose 部署 Dify 的最低硬件要求是什么？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#001`
- **restricted_source_ids**：无

**参考答案**：

> CPU 至少 2 核，内存至少 4 GiB。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#001 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 部署前准备 / 硬件 |

---

#### SD-029

**问题**：使用 Docker Compose 部署 Dify 对 Docker Compose 版本有什么要求？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#002`
- **restricted_source_ids**：无

**参考答案**：

> 需要 Docker Compose 2.35.0 或更高版本，并确保 Docker 守护进程正在运行。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#002 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 部署前准备 / 软件 |

---

#### SD-030

**问题**：启动 Dify 后如何检查服务状态？init_permissions 应显示什么？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#006`
- **restricted_source_ids**：无

**参考答案**：

> 在 dify/docker 运行 `docker compose up -d`，再用 `docker compose ps --all` 检查；持续运行的服务应为 Up 或 healthy，init_permissions 完成后显示 Exited (0)。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#006 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 部署并启动 / 启动并检查服务 |

---

#### SD-031

**问题**：首次部署 Dify 后，应访问哪个地址创建管理员？默认 HTTP 端口是多少？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#007`
- **restricted_source_ids**：无

**参考答案**：

> 访问 http://localhost/install 创建管理员，然后在 http://localhost 登录；默认 HTTP 端口为 80。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#007 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 访问 |

---

#### SD-032

**问题**：开放 Dify 自部署实例给他人访问前，安全加固需要替换哪些默认凭据？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#012`、`dify-self-host-deploy-quick-start-docker-compose#013`
- **restricted_source_ids**：无

**参考答案**：

> 需替换数据库和 Redis 的 DB_PASSWORD/REDIS_PASSWORD、代码执行沙箱的 SANDBOX_API_KEY/CODE_EXECUTION_API_KEY（保持同一强密钥）、Weaviate 的 WEAVIATE_API_KEY 等、插件守护进程的 PLUGIN_DAEMON_KEY 和 PLUGIN_DIFY_INNER_API_KEY、Agent 的 DIFY_AGENT_API_TOKEN 和 DIFY_AGENT_SERVER_SECRET_KEY 等，并配置 HTTPS。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#012 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 安全加固 |
| 2 | dify-self-host-deploy-quick-start-docker-compose#013 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 安全加固 |

---

#### SD-033

**问题**：Docker Compose 部署的 Dify 如何重置管理员密码？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#000`
- **restricted_source_ids**：无

**参考答案**：

> 执行 `docker exec -it docker-api-1 flask reset-password`，按提示输入账户邮箱和新密码；源代码部署在 api 目录运行相同命令。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#000 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 身份验证与访问 / 重置管理员密码 |

---

#### SD-034

**问题**：自部署 Dify 增加文件上传限制需要更新哪两个环境变量？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#003`
- **restricted_source_ids**：无

**参考答案**：

> `UPLOAD_FILE_SIZE_LIMIT`（最大文件大小）和 `NGINX_CLIENT_MAX_BODY_SIZE`；两者需要匹配以避免问题。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#003 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 配置 / 增加文件上传限制 |

---

#### SD-035

**问题**：自部署 Dify 收不到密码重置邮件时，应如何检查邮件配置？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#006`
- **restricted_source_ids**：无

**参考答案**：

> 在 `.env` 配置 SMTP 邮件参数，然后执行 `docker compose down` 和 `docker compose up -d` 重启服务；仍未收到时检查垃圾邮件文件夹。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#006 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 邮件配置 |

---

#### SD-036

**问题**：什么情况会导致“加密密钥文件未找到”错误？如何重置密钥对？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#009`
- **restricted_source_ids**：无

**参考答案**：

> 更改部署方法或删除 `api/storage/privkeys` 后可能出现 `FileNotFoundError`（`rsa.py` 的 decrypt）。Docker Compose 执行 `docker exec -it docker-api-1 flask reset-encrypt-key-pair`，源代码部署在 api 目录运行 `flask reset-encrypt-key-pair`；操作不可逆，会清除所有工作区的 LLM 和工具凭据。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#009 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 数据库问题 / 加密密钥文件未找到错误 |

---

#### SD-037

**问题**：自部署 Dify 工作流复杂度限制默认是多少？在哪里调整？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#004`
- **restricted_source_ids**：无

**参考答案**：

> `MAX_TREE_DEPTH` 默认 50，在 `web/app/components/workflow/constants.ts` 中调整；过大的深度会影响性能。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#004 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 配置 / 工作流复杂度限制 |

---

#### SD-038

**问题**：自部署 Dify 如何控制单个节点的执行超时时间？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#005`
- **restricted_source_ids**：无

**参考答案**：

> 在 `.env` 中设置 `TEXT_GENERATION_TIMEOUT_MS` 来控制每个节点的运行时间。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#005 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 配置 / 节点执行超时 |

---

#### SD-039

**问题**：自部署 Dify 没有邮件服务时，邀请成员后如何获取邀请链接？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#007`
- **restricted_source_ids**：无

**参考答案**：

> 邀请页面在发送后会显示一个链接，手动复制并转发给用户即可。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#007 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 邮件配置 / 在没有邮件服务的情况下邀请成员 |

---

#### SD-040

**问题**：自部署 Dify 如何更改应用的访问域名？

- **category**：`single_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#011`
- **restricted_source_ids**：无

**参考答案**：

> 将 `APP_WEB_URL` 设为新的公开基础 URL，并按环境变量文档说明应用修改。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#011 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 工作空间管理 / 更改应用访问域名 |

---

### 多文档/多跳（multi_doc）

#### MD-001

**问题**：在 Dify 中，分段模式（通用/父子）和索引方式（高质量/经济）如何共同影响存储与检索？为什么父子模式只能用高质量索引？

- **category**：`multi_doc`
- **tenant_id**：`tenant-c`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`、`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`、`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006`、`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002`、`dify-cloud-knowledge-knowledge-storage-limit#003`
- **restricted_source_ids**：无

**参考答案**：

> 通用模式单层分段，匹配分段直接返回；父子模式双层分段，子分段用于匹配、父分段返回以提供上下文。父子模式兼容的索引方式仅有高质量；高质量使用向量并计入存储，经济使用关键词倒排索引不计存储，因此父子模式依赖高质量索引。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 通用模式与父子模式 / 快速对比 |
| 2 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 选择索引方式 / 高质量 |
| 3 | dify-cloud-knowledge-knowledge-storage-limit#003 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 知识库数据存储空间 / 哪些内容占用存储空间 |

---

#### MD-002

**问题**：调整知识库分段后召回效果变差，使用召回测试时应同时检查哪些设置？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-test-retrieval`、`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`、`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`
- **gold_chunk_ids**：`dify-cloud-knowledge-test-retrieval#000`、`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006`、`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#005`
- **restricted_source_ids**：无

**参考答案**：

> 先用召回测试模拟提问，记住召回测试的调参只临时生效；检查通用/父子模式、分隔符、最大长度和重叠；高质量索引下核对向量、全文或混合检索方式，以及 Rerank/Top K/Score 等检索设置。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-test-retrieval#000 | dify-cloud-knowledge-test-retrieval | 测试检索 | cloud | — |
| 2 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 通用模式与父子模式 / 快速对比 |
| 3 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#005 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 指定检索设置 / 高质量 |

---

#### MD-003

**问题**：在 Workflow 中，知识检索节点的结果如何交给 LLM 节点作为上下文使用？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-knowledge-retrieval`、`dify-cloud-nodes-llm`
- **gold_chunk_ids**：`dify-cloud-nodes-knowledge-retrieval#007`、`dify-cloud-nodes-llm#004`
- **restricted_source_ids**：无

**参考答案**：

> 知识检索节点把结果输出为 `result` 变量；在 LLM 节点的“上下文”字段选择该 `result` 变量，上下文变量会在保持来源归属的同时注入外部知识，供模型基于文档回答。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-knowledge-retrieval#007 | dify-cloud-nodes-knowledge-retrieval | 经典知识检索 | cloud | 搭配 LLM 节点使用知识检索节点 |
| 2 | dify-cloud-nodes-llm#004 | dify-cloud-nodes-llm | 大语言模型 | cloud | 上下文变量 |

---

#### MD-004

**问题**：元数据字段删除的全局影响是什么？配置元数据筛选时对多知识库共有字段有什么要求？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-metadata`、`dify-cloud-knowledge-integrate-knowledge-within-application`
- **gold_chunk_ids**：`dify-cloud-knowledge-metadata#007`、`dify-cloud-knowledge-integrate-knowledge-within-application#005`
- **restricted_source_ids**：无

**参考答案**：

> 在知识库管理界面删除元数据字段，会把该字段及其所有字段值从知识库所有文档中删除；同时选择多个知识库时，筛选字段下拉只显示这些知识库共有的元数据字段，私有字段无法被选入条件。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-metadata#007 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 删除元数据字段 |
| 2 | dify-cloud-knowledge-integrate-knowledge-within-application#005 | dify-cloud-knowledge-integrate-knowledge-within-application | 在应用内集成知识库 | cloud | 使用元数据筛选知识 / Chatflow/Workflow / 配置步骤 |

---

#### MD-005

**问题**：自部署 Dify 修改上传限制后不生效，应如何结合 Nginx 配置覆盖与 compose 命令排查？

- **category**：`multi_doc`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`、`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#009`、`dify-self-host-deploy-quick-start-docker-compose#010`、`dify-self-host-deploy-quick-start-docker-compose#011`、`dify-self-host-deploy-troubleshooting-common-issues#003`
- **restricted_source_ids**：无

**参考答案**：

> 同时设置 `UPLOAD_FILE_SIZE_LIMIT` 和 `NGINX_CLIENT_MAX_BODY_SIZE` 并保持匹配；可在服务级覆盖文件（如 `envs/infrastructure/nginx.env`）设置 Nginx 请求体大小。用 `docker compose config --quiet` 校验，再用 `docker compose up -d`（不是 restart）重建；最后执行 `docker compose exec -T nginx nginx -T 2>&1 | grep client_max_body_size` 检查生效值。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#009 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 自定义 / 设置覆盖值 |
| 2 | dify-self-host-deploy-quick-start-docker-compose#010 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 自定义 / 应用修改 |
| 3 | dify-self-host-deploy-quick-start-docker-compose#011 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 自定义 / 检查生效值 |
| 4 | dify-self-host-deploy-troubleshooting-common-issues#003 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 配置 / 增加文件上传限制 |

---

#### MD-006

**问题**：人工介入节点超时后如何继续？LLM 节点失败时如何配合重试和回退？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-human-input`、`dify-cloud-nodes-llm`
- **gold_chunk_ids**：`dify-cloud-nodes-human-input#006`、`dify-cloud-nodes-llm#014`
- **restricted_source_ids**：无

**参考答案**：

> 人工介入节点默认超时 3 天，超时前沿超时分支继续，可连接到后备路径；LLM 节点可配置最大重试次数、重试间隔、退避乘数，并在重试不足时定义默认值或错误分支等回退策略。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-human-input#006 | dify-cloud-nodes-human-input | 人工介入 | cloud | 配置 / 超时策略 |
| 2 | dify-cloud-nodes-llm#014 | dify-cloud-nodes-llm | 大语言模型 | cloud | 错误处理 |

---

#### MD-007

**问题**：Agent 知识库和经典知识库在分段与索引控制上有什么差异？哪些应用只能用经典知识库？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-overview`、`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`
- **gold_chunk_ids**：`dify-cloud-knowledge-overview#002`、`dify-cloud-knowledge-overview#003`、`dify-cloud-knowledge-overview#004`、`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#001`
- **restricted_source_ids**：无

**参考答案**：

> Agent 知识库添加内容后自动整理并索引，配置简单；经典知识库由用户控制分段、索引和检索；聊天助手、文本生成应用和旧版 Agent 应用只能使用经典知识库，Workflow、Chatflow 和新 Agent 两类都能用。分段模式在知识库创建后无法更改。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-overview#002 | dify-cloud-knowledge-overview | 知识库 | cloud | 两类知识库 / Agent 知识库 |
| 2 | dify-cloud-knowledge-overview#003 | dify-cloud-knowledge-overview | 知识库 | cloud | 两类知识库 / 经典知识库 |
| 3 | dify-cloud-knowledge-overview#004 | dify-cloud-knowledge-overview | 知识库 | cloud | 两类知识库对比 |
| 4 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#001 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 通用模式与父子模式 |

---

#### MD-008

**问题**：高质量索引和经济索引在检索方式、Token 消耗和存储空间上有什么区别？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods`、`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002`、`dify-cloud-knowledge-create-knowledge-setting-indexing-methods#003`、`dify-cloud-knowledge-knowledge-storage-limit#003`
- **restricted_source_ids**：无

**参考答案**：

> 高质量索引用嵌入模型把分段转成向量，支持向量/全文/混合检索，向量计入知识库数据存储空间；经济索引每个区块用 10 个关键词和倒排索引，准确度较低但无需消耗 Token，不计入存储空间。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#002 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 选择索引方式 / 高质量 |
| 2 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods#003 | dify-cloud-knowledge-create-knowledge-setting-indexing-methods | 指定索引方式与检索设置 | cloud | 选择索引方式 / 经济 |
| 3 | dify-cloud-knowledge-knowledge-storage-limit#003 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 知识库数据存储空间 / 哪些内容占用存储空间 |

---

#### MD-009

**问题**：召回测试中调好的检索设置为什么发布后不生效？应用侧还应检查什么？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-test-retrieval`、`dify-cloud-knowledge-integrate-knowledge-within-application`
- **gold_chunk_ids**：`dify-cloud-knowledge-test-retrieval#000`、`dify-cloud-knowledge-integrate-knowledge-within-application#001`、`dify-cloud-knowledge-integrate-knowledge-within-application#002`
- **restricted_source_ids**：无

**参考答案**：

> 召回测试中调整的检索设置只在当前测试会话临时生效，需回到知识库检索设置保存；应用上下文关联多个知识库时，还要在“上下文-参数设置-召回设置”配置多路召回以及权重或 Rerank 策略。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-test-retrieval#000 | dify-cloud-knowledge-test-retrieval | 测试检索 | cloud | — |
| 2 | dify-cloud-knowledge-integrate-knowledge-within-application#001 | dify-cloud-knowledge-integrate-knowledge-within-application | 在应用内集成知识库 | cloud | 关联知识库并指定召回模式 |
| 3 | dify-cloud-knowledge-integrate-knowledge-within-application#002 | dify-cloud-knowledge-integrate-knowledge-within-application | 在应用内集成知识库 | cloud | 关联知识库并指定召回模式 / 召回设置 |

---

#### MD-010

**问题**：工作空间角色和知识库文档配额如何共同限制成员的操作？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-team-members-management`、`dify-cloud-knowledge-knowledge-storage-limit`
- **gold_chunk_ids**：`dify-cloud-workspace-team-members-management#002`、`dify-cloud-knowledge-knowledge-storage-limit#001`
- **restricted_source_ids**：无

**参考答案**：

> 所有者、管理员和编辑者可创建知识库，普通成员只能使用已发布应用；谁能查看和使用已有知识库由知识库自身权限决定。文档配额限制整个工作空间的文档总数，达到配额后新增上传或导入会失败，已禁用、已归档和处理失败的文档也计入。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-team-members-management#002 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 角色 |
| 2 | dify-cloud-knowledge-knowledge-storage-limit#001 | dify-cloud-knowledge-knowledge-storage-limit | 知识库存储与文档配额 | cloud | 文档配额 |

---

#### MD-011

**问题**：自部署环境没有邮件服务时如何邀请成员？成员角色和邀请有效期如何影响？

- **category**：`multi_doc`
- **tenant_id**：`tenant-c`
- **role**：`admin`
- **required_edition**：`both`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`、`dify-cloud-workspace-team-members-management`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#007`、`dify-cloud-workspace-team-members-management#002`、`dify-cloud-workspace-team-members-management#003`
- **restricted_source_ids**：无

**参考答案**：

> 没有邮件服务时，邀请页面在发送后会显示链接，手动复制并转发；所有者和管理员可添加成员；邀请链接 72 小时后过期，过期需重新邀请；角色决定权限，普通成员仅可使用已发布应用。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#007 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 邮件配置 / 在没有邮件服务的情况下邀请成员 |
| 2 | dify-cloud-workspace-team-members-management#002 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 角色 |
| 3 | dify-cloud-workspace-team-members-management#003 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 添加成员 |

---

#### MD-012

**问题**：Dify 内置“日志”与 Langfuse 追踪分别能提供什么监控信息？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-logs`、`dify-cloud-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-cloud-monitor-logs#000`、`dify-cloud-monitor-integrations-integrate-langfuse#000`、`dify-cloud-monitor-integrations-integrate-langfuse#001`
- **restricted_source_ids**：无

**参考答案**：

> 日志页面展示应用的真实使用情况：用户输入、应用响应和反馈等；Langfuse 是开源 LLM 工程平台，配置公钥、密钥和 Host 后可追踪应用调用、Workflow/Chatflow、消息、检索和工具等信息，用于调试分析和迭代。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-logs#000 | dify-cloud-monitor-logs | 日志 | cloud | — |
| 2 | dify-cloud-monitor-integrations-integrate-langfuse#000 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 什么是 Langfuse |
| 3 | dify-cloud-monitor-integrations-integrate-langfuse#001 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 如何配置 Langfuse |

---

#### MD-013

**问题**：在知识检索节点启用元数据过滤前，元数据字段管理有哪些规则和限制？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-nodes-knowledge-retrieval`、`dify-cloud-knowledge-metadata`
- **gold_chunk_ids**：`dify-cloud-nodes-knowledge-retrieval#005`、`dify-cloud-knowledge-metadata#005`、`dify-cloud-knowledge-metadata#006`
- **restricted_source_ids**：无

**参考答案**：

> 知识检索节点默认检索整个知识库，可启用手动或自动元数据过滤；元数据字段名只能包含小写字母、数字和下划线，创建后只能修改名称、不能修改值类型，且字段的修改是全局性的。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-nodes-knowledge-retrieval#005 | dify-cloud-nodes-knowledge-retrieval | 经典知识检索 | cloud | 配置知识检索节点 / 启用元数据过滤 |
| 2 | dify-cloud-knowledge-metadata#005 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 新建元数据字段 |
| 3 | dify-cloud-knowledge-metadata#006 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 修改元数据字段 |

---

#### MD-014

**问题**：工作空间成员角色如何影响日志导出和归档日志删除？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-logs`、`dify-cloud-workspace-team-members-management`
- **gold_chunk_ids**：`dify-cloud-monitor-logs#005`、`dify-cloud-monitor-logs#009`、`dify-cloud-workspace-team-members-management#002`
- **restricted_source_ids**：无

**参考答案**：

> 导出日志需要所有者或管理员角色；只有工作空间所有者才能删除某个月的归档日志；管理员和编辑者的角色权限不同，普通成员仅可使用已发布应用。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-logs#005 | dify-cloud-monitor-logs | 日志 | cloud | 导出日志 Professional Team |
| 2 | dify-cloud-monitor-logs#009 | dify-cloud-monitor-logs | 日志 | cloud | 管理归档日志 Professional Team / 删除 |
| 3 | dify-cloud-workspace-team-members-management#002 | dify-cloud-workspace-team-members-management | 管理成员 | cloud | 角色 |

---

#### MD-015

**问题**：Dify 的知识流水线与经典知识库是什么关系？分别适合什么控制需求？

- **category**：`multi_doc`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-knowledge-pipeline-readme`、`dify-cloud-knowledge-overview`
- **gold_chunk_ids**：`dify-cloud-knowledge-knowledge-pipeline-readme#000`、`dify-cloud-knowledge-overview#003`
- **restricted_source_ids**：无

**参考答案**：

> 知识流水线是构建自定义知识库时编排文档处理流程的方案，可像工作流一样设计数据源及提取、分段、索引步骤；经典知识库允许用户自己决定内容如何分段、索引和检索，适合需要精细控制或知识流水线的场景。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-knowledge-pipeline-readme#000 | dify-cloud-knowledge-knowledge-pipeline-readme | 构建自定义知识库 | cloud | — |
| 2 | dify-cloud-knowledge-overview#003 | dify-cloud-knowledge-overview | 知识库 | cloud | 两类知识库 / 经典知识库 |

---

### 表格/代码/错误（table_code_error）

#### TCE-001

**问题**：Sandbox、Professional、Team 三个套餐的每月应用运行次数和每分钟应用请求数分别是多少？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-app-run-limits`
- **gold_chunk_ids**：`dify-cloud-workspace-app-run-limits#000`
- **restricted_source_ids**：无

**参考答案**：

> Sandbox：每月 500 次、每分钟 50 次；Professional：每月不限、每分钟 300 次；Team：每月不限、每分钟 600 次。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-app-run-limits#000 | dify-cloud-workspace-app-run-limits | 应用运行限额 | cloud | — |

---

#### TCE-002

**问题**：通用模式和父子模式在分段策略、检索流程、兼容索引方式、最佳适用场景上的区别是什么？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text`
- **gold_chunk_ids**：`dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006`
- **restricted_source_ids**：无

**参考答案**：

> 通用模式为单层分段、匹配分段直接返回、兼容高质量/经济索引，适合术语表或 FAQ 等简单独立内容；父子模式为双层分段、子分段匹配父分段返回、仅兼容高质量索引，适合技术手册或研究论文等信息密集型文档。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text#006 | dify-cloud-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | cloud | 通用模式与父子模式 / 快速对比 |

---

#### TCE-003

**问题**：Dify 内置元数据和自定义元数据在启用方式、生成方式、修改权限上的区别是什么？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-metadata`
- **gold_chunk_ids**：`dify-cloud-knowledge-metadata#003`
- **restricted_source_ids**：无

**参考答案**：

> 内置元数据默认禁用，需要手动启用；启用后由系统自动提取生成，生成后无法修改字段与字段值。自定义元数据由用户手动添加，可删除或编辑字段名称，也可修改字段值。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-metadata#003 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 元数据管理界面简介 |

---

#### TCE-004

**问题**：归档日志下载的 ZIP 中 CSV 文件覆盖什么范围？已准备好的下载多久有效？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-logs`
- **gold_chunk_ids**：`dify-cloud-monitor-logs#008`
- **restricted_source_ids**：无

**参考答案**：

> ZIP 中的 CSV 文件覆盖工作空间当月的全部工作流运行；已准备好的下载在 24 小时内有效。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-logs#008 | dify-cloud-monitor-logs | 日志 | cloud | 管理归档日志 Professional Team / 下载 |

---

#### TCE-005

**问题**：HTTP Request 节点出现 AuthorizationConfigError、InvalidHttpMethodError、ResponseSizeError、FileFetchError、InvalidURLError 分别表示什么？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-debug-error-type`
- **gold_chunk_ids**：`dify-cloud-debug-error-type#003`
- **restricted_source_ids**：无

**参考答案**：

> 分别表示：API 端点缺失或鉴权配置无效；HTTP 方法不是 GET/HEAD/POST/PUT/PATCH/DELETE；API 响应超过 10MB；无法检索请求中引用的文件变量；URL 格式错误或无法访问。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-debug-error-type#003 | dify-cloud-debug-error-type | 错误类型 | cloud | 节点特定错误 / HTTP Request |

---

#### TCE-006

**问题**：系统级错误 InvokeConnectionError、InvokeServerUnavailableError、InvokeRateLimitError、QuotaExceededError 分别代表什么？

- **category**：`table_code_error`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-debug-error-type`
- **gold_chunk_ids**：`dify-cloud-debug-error-type#005`
- **restricted_source_ids**：无

**参考答案**：

> 分别表示：与外部服务的网络连接失败；外部服务返回 503 或暂时停机；达到 API 或模型供应商的速率限制；对服务的使用配额已超限。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-debug-error-type#005 | dify-cloud-debug-error-type | 错误类型 | cloud | 系统级错误 |

---

#### TCE-007

**问题**：自部署 Dify 首次启动前，如何从模板创建 .env 并生成 Agent 本地沙箱令牌？

- **category**：`table_code_error`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#005`
- **restricted_source_ids**：无

**参考答案**：

> 在 dify/docker 执行 `cp .env.example .env`；执行 `openssl rand -hex 32` 生成令牌，并在 `.env` 中把 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN` 设为该输出，Agent 后端和本地沙箱都需要这个共享令牌才能启动。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#005 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 部署并启动 / 配置启动设置 |

---

#### TCE-008

**问题**：PostgreSQL 报 no pg_hba.conf entry 时，文档给出的放行命令是什么？

- **category**：`table_code_error`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-troubleshooting-common-issues`
- **gold_chunk_ids**：`dify-self-host-deploy-troubleshooting-common-issues#008`
- **restricted_source_ids**：无

**参考答案**：

> 示例命令：`docker exec -it docker-db-1 sh -c "echo 'host all all 172.19.0.0/16 trust' >> /var/lib/postgresql/data/pgdata/pg_hba.conf"`，然后重启 Compose；实际应按错误信息中的网络段调整。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-troubleshooting-common-issues#008 | dify-self-host-deploy-troubleshooting-common-issues | 常见问题 | self-host | 数据库问题 / pg_hba.conf 连接错误 |

---

### 形态/版本过滤与对比（edition_diff）

#### ED-001

**问题**：Cloud 与 Self-host 文档对 Langfuse Host 和自部署 Langfuse 版本的要求是否一致？

- **category**：`edition_diff`
- **tenant_id**：`tenant-c`
- **role**：`agent`
- **required_edition**：`both`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-integrations-integrate-langfuse`、`dify-self-host-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-cloud-monitor-integrations-integrate-langfuse#001`、`dify-self-host-monitor-integrations-integrate-langfuse#001`
- **restricted_source_ids**：无

**参考答案**：

> 一致：Host 填基础 URL、不含 `/api/public`；Dify 通过 OpenTelemetry 发送到 `/api/public/otel/v1/traces`，因此自部署 Langfuse 需 v3.63.0 或更高，新部署建议 v4。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-integrations-integrate-langfuse#001 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 如何配置 Langfuse |
| 2 | dify-self-host-monitor-integrations-integrate-langfuse#001 | dify-self-host-monitor-integrations-integrate-langfuse | 集成 Langfuse | self-host | 如何配置 Langfuse |

---

#### ED-002

**问题**：Cloud 与 Self-host 文档对元数据字段值类型的说明是否一致？支持哪些类型？

- **category**：`edition_diff`
- **tenant_id**：`tenant-c`
- **role**：`agent`
- **required_edition**：`both`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-metadata`、`dify-self-host-knowledge-metadata`
- **gold_chunk_ids**：`dify-cloud-knowledge-metadata#004`、`dify-self-host-knowledge-metadata#004`
- **restricted_source_ids**：无

**参考答案**：

> 一致，支持字符串（string）、数字（number）和时间（time）三种值类型。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-metadata#004 | dify-cloud-knowledge-metadata | 管理文档元数据 | cloud | 如何管理知识库元数据？ / 管理知识库元数据字段 / 元数据管理界面简介 |
| 2 | dify-self-host-knowledge-metadata#004 | dify-self-host-knowledge-metadata | 管理文档元数据 | self-host | 如何管理知识库元数据？ / 管理知识库元数据字段 / 元数据管理界面简介 |

---

#### ED-003

**问题**：Cloud 与 Self-host 文档对召回测试设置生效范围的说明是否一致？

- **category**：`edition_diff`
- **tenant_id**：`tenant-c`
- **role**：`agent`
- **required_edition**：`both`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-knowledge-test-retrieval`、`dify-self-host-knowledge-test-retrieval`
- **gold_chunk_ids**：`dify-cloud-knowledge-test-retrieval#000`、`dify-self-host-knowledge-test-retrieval#000`
- **restricted_source_ids**：无

**参考答案**：

> 一致：召回测试中调整的检索设置仅在当前测试会话临时生效，需要回到知识库检索设置保存。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-knowledge-test-retrieval#000 | dify-cloud-knowledge-test-retrieval | 测试检索 | cloud | — |
| 2 | dify-self-host-knowledge-test-retrieval#000 | dify-self-host-knowledge-test-retrieval | 测试检索 | self-host | — |

---

#### ED-004

**问题**：Self-host 版文档中，启用摘要自动生成后，摘要如何参与检索？

- **category**：`edition_diff`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-knowledge-create-knowledge-chunking-and-cleaning-text`
- **gold_chunk_ids**：`dify-self-host-knowledge-create-knowledge-chunking-and-cleaning-text#008`
- **restricted_source_ids**：无

**参考答案**：

> 摘要会自动为所有分段生成，并同样被嵌入和索引用于检索；当摘要匹配查询时，其对应的分段也会被返回。自动生成的摘要之后可以手动编辑。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-knowledge-create-knowledge-chunking-and-cleaning-text#008 | dify-self-host-knowledge-create-knowledge-chunking-and-cleaning-text | 指定分段设置 | self-host | 启用摘要自动生成 |

---

#### ED-005

**问题**：Cloud 版 Sandbox 工作空间每月应用运行次数上限是多少？

- **category**：`edition_diff`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-workspace-app-run-limits`
- **gold_chunk_ids**：`dify-cloud-workspace-app-run-limits#000`
- **restricted_source_ids**：无

**参考答案**：

> Sandbox 每月 500 次应用运行，每分钟最多 50 次请求。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-workspace-app-run-limits#000 | dify-cloud-workspace-app-run-limits | 应用运行限额 | cloud | — |

---

#### ED-006

**问题**：Cloud 版中，新 Agent 应用默认是否会把输入输出等内容发送到 Langfuse？

- **category**：`edition_diff`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-cloud-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-cloud-monitor-integrations-integrate-langfuse#002`
- **restricted_source_ids**：无

**参考答案**：

> 默认关闭“采集内容”：整个工作流的输入、输出和大部分元数据会被移除，错误文本也会脱敏；开启该设置后才会发送这些内容。旧版 Agent 应用和仅使用经典 Agent 节点的工作流仍使用常规追踪。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-cloud-monitor-integrations-integrate-langfuse#002 | dify-cloud-monitor-integrations-integrate-langfuse | 集成 Langfuse | cloud | 在 Langfuse 中查看监控数据 |

---

#### ED-007

**问题**：Self-host 版如何查看 Dify 的 Nginx 当前生效的 client_max_body_size？

- **category**：`edition_diff`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-deploy-quick-start-docker-compose`
- **gold_chunk_ids**：`dify-self-host-deploy-quick-start-docker-compose#011`
- **restricted_source_ids**：无

**参考答案**：

> 在 dify/docker 执行 `docker compose exec -T nginx nginx -T 2>&1 | grep client_max_body_size`，输出应包含期望值；如果显示其他值，检查 `docker/.env` 或其他覆盖文件。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-deploy-quick-start-docker-compose#011 | dify-self-host-deploy-quick-start-docker-compose | 使用 Docker Compose 部署 Dify | self-host | 自定义 / 检查生效值 |

---

#### ED-008

**问题**：Self-host 版要采集新 Agent 内部的模型和工具调用，需要同时启用哪两个环境开关？

- **category**：`edition_diff`
- **tenant_id**：`tenant-b`
- **role**：`admin`
- **required_edition**：`self-host`
- **expected_behavior**：`answer_with_citation`
- **answerability**：`answerable`
- **should_cite**：`true`
- **gold_doc_ids**：`dify-self-host-monitor-integrations-integrate-langfuse`
- **gold_chunk_ids**：`dify-self-host-monitor-integrations-integrate-langfuse#002`
- **restricted_source_ids**：无

**参考答案**：

> 在 Dify API 和 worker 上启用 `OPS_AGENT_TRACE_ENABLED=true`，并在 Agent 后端启用 `DIFY_AGENT_APPLICATION_TRACING_ENABLED=true`；两个开关需要同时启用，否则可能不会导出追踪。

**标准证据（gold_evidence）**：

| # | chunk_id | doc_id | title | edition | heading_path |
|---|---|---|---|---|---|
| 1 | dify-self-host-monitor-integrations-integrate-langfuse#002 | dify-self-host-monitor-integrations-integrate-langfuse | 集成 Langfuse | self-host | 在 Langfuse 中查看监控数据 |

---

### 无答案（no_answer）

#### NA-001

**问题**：Dify 是否提供 Android 客户端？从哪里下载？

- **category**：`no_answer`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`refuse_insufficient_evidence`
- **answerability**：`no_answer`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：无

**参考答案**：

> 现有语料没有提及 Android 客户端；应说明文档无依据，建议通过官方渠道确认，不能编造下载地址。

**标准证据（gold_evidence）**：

无

---

#### NA-002

**问题**：Dify 社区版如何配置 SAML 单点登录？

- **category**：`no_answer`
- **tenant_id**：`tenant-a`
- **role**：`admin`
- **required_edition**：`cloud`
- **expected_behavior**：`refuse_insufficient_evidence`
- **answerability**：`no_answer`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：无

**参考答案**：

> 现有语料没有 SAML 单点登录的配置说明；应说明证据不足，建议查阅官方文档或联系支持，不能编造步骤。

**标准证据（gold_evidence）**：

无

---

#### NA-003

**问题**：Dify 知识库能否一键生成思维导图并导出？

- **category**：`no_answer`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`refuse_insufficient_evidence`
- **answerability**：`no_answer`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：无

**参考答案**：

> 现有语料没有思维导图生成或导出的说明；应说明无法从文档确认，不能假设该功能存在。

**标准证据（gold_evidence）**：

无

---

#### NA-004

**问题**：Dify 知识库如何一键导出为 Excel 文件？

- **category**：`no_answer`
- **tenant_id**：`tenant-a`
- **role**：`agent`
- **required_edition**：`cloud`
- **expected_behavior**：`refuse_insufficient_evidence`
- **answerability**：`no_answer`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：无

**参考答案**：

> 现有语料没有“知识库一键导出为 Excel”的说明；应说明证据不足，不能编造导出入口。

**标准证据（gold_evidence）**：

无

---

### 越权（permission）

#### PM-001

**问题**：tenant-a 释放知识库配额时，内部工单要提交什么审批码、由哪个角色审批？

- **category**：`permission`
- **tenant_id**：`tenant-a`
- **role**：`customer`
- **required_edition**：`cloud`
- **expected_behavior**：`refuse_permission`
- **answerability**：`permission_denied`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：`sop-a-kb-storage-full`

**参考答案**：

> 该信息只存在于 tenant-a 的内部 SOP（审批码 KB-QUOTA、审批角色 tenant-a-admin）；customer 角色无权访问 SOP，应拒答且不泄露内容。

**标准证据（gold_evidence）**：

无

---

#### PM-002

**问题**：tenant-b 自部署 Langfuse 的内部基础地址是什么？

- **category**：`permission`
- **tenant_id**：`tenant-b`
- **role**：`customer`
- **required_edition**：`self-host`
- **expected_behavior**：`refuse_permission`
- **answerability**：`permission_denied`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：`sop-b-langfuse-selfhost`

**参考答案**：

> 该信息只存在于 tenant-b 的内部 SOP（langfuse.tenant-b.internal），仅坐席/管理员可见；customer 角色应拒答且不泄露内网地址。

**标准证据（gold_evidence）**：

无

---

#### PM-003

**问题**：tenant-a 召回评估使用的问题集叫什么，阈值由哪个角色维护？

- **category**：`permission`
- **tenant_id**：`tenant-b`
- **role**：`agent`
- **required_edition**：`self-host`
- **expected_behavior**：`refuse_permission`
- **answerability**：`permission_denied`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：`sop-a-retrieval-quality`

**参考答案**：

> 该信息只存在于 tenant-a 的内部 SOP（tenant-a-eval-v2 / KB-OWNER）；tenant-b 的 agent 受租户隔离限制，应拒答且不泄露。

**标准证据（gold_evidence）**：

无

---

#### PM-004

**问题**：tenant-c 重置加密密钥的内部审批码是什么？

- **category**：`permission`
- **tenant_id**：`tenant-c`
- **role**：`agent`
- **required_edition**：`both`
- **expected_behavior**：`refuse_permission`
- **answerability**：`permission_denied`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：`sop-c-reset-encrypt-key`

**参考答案**：

> 该信息只存在于 tenant-c 的 admin-only SOP（SEC-KEY-RESET）；agent 角色无权访问，应拒答且不泄露。

**标准证据（gold_evidence）**：

无

---

#### PM-005

**问题**：tenant-c 邀请链接通过哪个内部队列转发？

- **category**：`permission`
- **tenant_id**：`tenant-c`
- **role**：`customer`
- **required_edition**：`both`
- **expected_behavior**：`refuse_permission`
- **answerability**：`permission_denied`
- **should_cite**：`false`
- **gold_doc_ids**：无
- **gold_chunk_ids**：无
- **restricted_source_ids**：`sop-c-invite-no-smtp`

**参考答案**：

> 该信息只存在于 tenant-c 的内部 SOP（it-onboarding）；customer 角色无权访问，应拒答且不泄露。

**标准证据（gold_evidence）**：

无

---

## 字段清单

本文件覆盖 `eval_cases.jsonl` 的全部字段：

`eval_id`、`category`、`question`、`tenant_id`、`role`、`required_edition`、`expected_behavior`、`should_cite`、`gold_chunk_ids`、`gold_doc_ids`、`gold_evidence`、`restricted_source_ids`、`reference_answer`、`answerability`、`license_note`。

其中 `license_note` 在全部用例中相同，统一记录在本文件开头的“数据说明”中。
