-- ============================================================
-- ServiceRAG PostgreSQL 初始化脚本
-- 说明：
--   1. 由 postgres 容器首次启动时自动执行，目标数据库由 POSTGRES_DB 指定（默认 servicerag）。
--   2. 如果 postgres_data 数据卷已经存在，/docker-entrypoint-initdb.d 下的脚本不会再次执行。
--   3. 本文件是唯一的数据库初始化入口，已包含全部最终表结构、索引、触发器和初始租户。
--   4. 修改表结构后请同步更新本文件；已有数据卷需按部署说明检查或重建数据库。
-- ============================================================

-- 更新时间触发器函数
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ------------------------------------------------------------
-- 文档元数据表
-- 一篇文档对应一条记录；product_doc / sop / ticket 共用此表。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS documents (
    doc_id          TEXT PRIMARY KEY,
    source_type     TEXT NOT NULL CHECK (source_type IN ('product_doc', 'sop', 'ticket')),
    source_id       TEXT NOT NULL,
    title           TEXT NOT NULL,
    edition         TEXT NOT NULL DEFAULT 'both' CHECK (edition IN ('cloud', 'self-host', 'both')),
    topic           TEXT NOT NULL DEFAULT '',
    tenant_scope    TEXT NOT NULL DEFAULT '*',
    acl_groups      TEXT[] NOT NULL DEFAULT ARRAY['customer', 'agent', 'admin'],
    source_path     TEXT,
    source_url      TEXT,
    source_commit   TEXT,
    content_hash    TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'indexing', 'failed', 'archived')),
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT documents_acl_groups_not_empty CHECK (cardinality(acl_groups) > 0)
);

CREATE INDEX IF NOT EXISTS idx_documents_source_type ON documents (source_type);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents (status);
CREATE INDEX IF NOT EXISTS idx_documents_scope_edition ON documents (tenant_scope, edition);
CREATE INDEX IF NOT EXISTS idx_documents_topic ON documents (topic);

DROP TRIGGER IF EXISTS trg_documents_updated_at ON documents;
CREATE TRIGGER trg_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE documents IS '文档元数据：产品文档、内部 SOP 和工单的统一入口';
COMMENT ON COLUMN documents.tenant_scope IS '* 表示公开/共享，或具体租户 ID（如 tenant-a）';
COMMENT ON COLUMN documents.acl_groups IS '允许访问该文档的角色列表，如 customer / agent / admin';
COMMENT ON COLUMN documents.edition IS '适用形态：cloud / self-host / both';
COMMENT ON COLUMN documents.content_hash IS '规范化内容的哈希，用于跳过未变化文档';

-- ------------------------------------------------------------
-- 父块表
-- 父块保存完整上下文，不向量化；由 Milvus 子块通过 parent_id 引用。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS parent_chunks (
    parent_id       TEXT PRIMARY KEY,
    doc_id          TEXT NOT NULL REFERENCES documents (doc_id) ON DELETE CASCADE,
    parent_index    INTEGER NOT NULL CHECK (parent_index >= 0),
    heading_path    JSONB NOT NULL DEFAULT '[]'::jsonb,
    title           TEXT NOT NULL DEFAULT '',
    content         TEXT NOT NULL,
    char_count      INTEGER NOT NULL DEFAULT 0 CHECK (char_count >= 0),
    content_hash    TEXT NOT NULL,
    source_url      TEXT,
    edition         TEXT NOT NULL DEFAULT 'both' CHECK (edition IN ('cloud', 'self-host', 'both')),
    topic           TEXT NOT NULL DEFAULT '',
    tenant_scope    TEXT NOT NULL DEFAULT '*',
    acl_groups      TEXT[] NOT NULL DEFAULT ARRAY['customer', 'agent', 'admin'],
    image_ids       TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT parent_chunks_doc_parent_unique UNIQUE (doc_id, parent_index),
    CONSTRAINT parent_chunks_acl_groups_not_empty CHECK (cardinality(acl_groups) > 0)
);

CREATE INDEX IF NOT EXISTS idx_parent_chunks_doc_id ON parent_chunks (doc_id);
CREATE INDEX IF NOT EXISTS idx_parent_chunks_scope_edition ON parent_chunks (tenant_scope, edition);
CREATE INDEX IF NOT EXISTS idx_parent_chunks_topic ON parent_chunks (topic);
CREATE INDEX IF NOT EXISTS idx_parent_chunks_image_ids ON parent_chunks USING GIN (image_ids);

DROP TRIGGER IF EXISTS trg_parent_chunks_updated_at ON parent_chunks;
CREATE TRIGGER trg_parent_chunks_updated_at
    BEFORE UPDATE ON parent_chunks
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE parent_chunks IS '父块全文：按标题层级聚合的章节内容，供 Milvus 子块命中后回查';
COMMENT ON COLUMN parent_chunks.parent_id IS '父块 ID，例如 {doc_id}#p003';
COMMENT ON COLUMN parent_chunks.heading_path IS '标题路径数组，例如 ["知识库","创建知识库","指定索引方式"]';
COMMENT ON COLUMN parent_chunks.content IS '父块完整 Markdown 内容';
COMMENT ON COLUMN parent_chunks.image_ids IS '父块内出现的图片资产 ID 列表，按出现顺序去重';

-- ------------------------------------------------------------
-- 图片资产表
-- 只保存图片元数据，不保存图片二进制；图片文件保存在 data/images/ 或对象存储。
-- 同一归属范围（tenant_scope）内按 sha256 去重，可被多篇文档的多个父块引用。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS image_assets (
    image_id        VARCHAR(32) PRIMARY KEY,
    storage_key     TEXT NOT NULL UNIQUE,
    tenant_scope    TEXT NOT NULL DEFAULT '*',
    source_url      TEXT,
    mime_type       TEXT NOT NULL DEFAULT 'image/png',
    file_size       BIGINT NOT NULL CHECK (file_size >= 0),
    sha256          CHAR(64) NOT NULL,
    width           INTEGER CHECK (width IS NULL OR width > 0),
    height          INTEGER CHECK (height IS NULL OR height > 0),
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'missing', 'failed', 'archived')),
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_image_assets_scope_sha256 UNIQUE (tenant_scope, sha256)
);

CREATE INDEX IF NOT EXISTS idx_image_assets_status ON image_assets (status);
CREATE INDEX IF NOT EXISTS idx_image_assets_scope_status ON image_assets (tenant_scope, status);

DROP TRIGGER IF EXISTS trg_image_assets_updated_at ON image_assets;
CREATE TRIGGER trg_image_assets_updated_at
    BEFORE UPDATE ON image_assets
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE image_assets IS '图片资产元数据：同一归属范围内按 sha256 去重，不保存图片二进制';
COMMENT ON COLUMN image_assets.image_id IS '稳定图片 ID：全局为 img_ + sha256 前 16 位，租户图片在哈希中混入租户 ID';
COMMENT ON COLUMN image_assets.storage_key IS '相对 images 根目录或对象存储的 key，例如 uploads/tenants/tenant-a/img_xxx.png';
COMMENT ON COLUMN image_assets.tenant_scope IS '* 表示全局产品图片，或具体租户 ID（如 tenant-a）';
COMMENT ON COLUMN image_assets.source_url IS '图片原始来源 URL，例如 https://docs.dify.ai/images/...';
COMMENT ON COLUMN image_assets.mime_type IS '图片 MIME 类型；manifest 未提供时按扩展名推断';
COMMENT ON COLUMN image_assets.file_size IS '图片文件字节数';
COMMENT ON COLUMN image_assets.sha256 IS '图片文件 SHA-256，用于去重和完整性校验';
COMMENT ON COLUMN image_assets.status IS 'active 可用 / missing 文件缺失 / failed 下载或校验失败 / archived 归档';

-- ------------------------------------------------------------
-- 文档/父块与图片绑定表
-- 记录图片在某个父块中的出现顺序、alt、caption 和标题路径。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS document_images (
    id              BIGSERIAL PRIMARY KEY,
    doc_id          TEXT NOT NULL REFERENCES documents (doc_id) ON DELETE CASCADE,
    parent_id       TEXT NOT NULL REFERENCES parent_chunks (parent_id) ON DELETE CASCADE,
    image_id        VARCHAR(32) NOT NULL REFERENCES image_assets (image_id) ON DELETE RESTRICT,
    order_index     INTEGER NOT NULL CHECK (order_index >= 0),
    alt_text        TEXT,
    caption         TEXT,
    heading_path    JSONB NOT NULL DEFAULT '[]'::jsonb,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT document_images_parent_order_unique UNIQUE (parent_id, order_index)
);

CREATE INDEX IF NOT EXISTS idx_document_images_doc_id ON document_images (doc_id);
CREATE INDEX IF NOT EXISTS idx_document_images_parent_id ON document_images (parent_id);
CREATE INDEX IF NOT EXISTS idx_document_images_image_id ON document_images (image_id);

COMMENT ON TABLE document_images IS '文档/父块与图片资产的绑定关系：记录出现顺序、alt、caption';
COMMENT ON COLUMN document_images.order_index IS '图片在所属父块内的出现顺序，从 0 开始';
COMMENT ON COLUMN document_images.alt_text IS 'Markdown 图片 alt 文本或 Frame caption';
COMMENT ON COLUMN document_images.caption IS '图片说明，例如 Frame caption';
COMMENT ON COLUMN document_images.heading_path IS '图片所在位置的标题路径';
COMMENT ON COLUMN document_images.metadata IS '图片绑定额外信息，例如原始引用文本、占位文本等';

-- ------------------------------------------------------------
-- 租户表
-- 租户在部署初始化或独立开通流程中创建；公开注册不会创建新租户。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tenants (
    tenant_id       VARCHAR(64) PRIMARY KEY,
    display_name    TEXT NOT NULL,
    editions        TEXT[] NOT NULL DEFAULT ARRAY['cloud']::TEXT[],
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'disabled')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT tenants_display_name_not_empty CHECK (char_length(btrim(display_name)) > 0),
    CONSTRAINT tenants_editions_not_empty CHECK (cardinality(editions) > 0),
    CONSTRAINT tenants_editions_valid CHECK (editions <@ ARRAY['cloud', 'self-host']::TEXT[])
);

CREATE INDEX IF NOT EXISTS idx_tenants_status ON tenants (status);

DROP TRIGGER IF EXISTS trg_tenants_updated_at ON tenants;
CREATE TRIGGER trg_tenants_updated_at
    BEFORE UPDATE ON tenants
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE tenants IS '租户主表：保存租户可用产品形态和启用状态';
COMMENT ON COLUMN tenants.tenant_id IS '租户唯一标识，例如 tenant-a';
COMMENT ON COLUMN tenants.editions IS '租户允许访问的产品形态数组，仅允许 cloud / self-host';
COMMENT ON COLUMN tenants.status IS 'active 正常 / disabled 停用；停用后该租户用户不能登录';

-- ------------------------------------------------------------
-- 用户表
-- 用户名和邮箱全局唯一并以小写保存；角色和租户不写入 JWT，每次请求从本表读取。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id              BIGSERIAL PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL REFERENCES tenants (tenant_id) ON DELETE RESTRICT,
    username        VARCHAR(80) NOT NULL,
    email           VARCHAR(254) NOT NULL,
    password_hash   TEXT NOT NULL,
    token_version   INTEGER NOT NULL DEFAULT 0,
    display_name    VARCHAR(100),
    avatar_key      VARCHAR(255),
    role            TEXT NOT NULL DEFAULT 'customer'
                    CHECK (role IN ('customer', 'agent', 'admin', 'platform_admin')),
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'disabled', 'pending_activation')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT users_username_key UNIQUE (username),
    CONSTRAINT users_email_key UNIQUE (email),
    CONSTRAINT users_password_hash_not_empty CHECK (char_length(password_hash) > 0),
    CONSTRAINT users_token_version_non_negative CHECK (token_version >= 0),
    CONSTRAINT users_platform_admin_tenant_check
        CHECK (role <> 'platform_admin' OR tenant_id = 'platform')
);

CREATE INDEX IF NOT EXISTS idx_users_tenant_id ON users (tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_tenant_role ON users (tenant_id, role);

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE users IS '用户表：保存登录凭据、所属租户和租户内角色';
COMMENT ON COLUMN users.tenant_id IS '所属租户，引用 tenants.tenant_id';
COMMENT ON COLUMN users.username IS '全局唯一登录用户名（小写）';
COMMENT ON COLUMN users.email IS '全局唯一登录邮箱（小写）';
COMMENT ON COLUMN users.password_hash IS 'Argon2 密码哈希，不保存明文密码';
COMMENT ON COLUMN users.token_version IS 'JWT 令牌版本：修改密码后递增，旧版本令牌全部失效';
COMMENT ON COLUMN users.role IS '用户角色：租户内 customer / agent / admin；平台管理员 platform_admin 仅属于 platform 租户';
COMMENT ON COLUMN users.status IS 'active 正常 / disabled 停用 / pending_activation 待激活；停用或待激活用户不能登录';
COMMENT ON COLUMN users.avatar_key IS '自定义头像存储 key；NULL 表示使用姓名首字头像';

-- ------------------------------------------------------------
-- 一次性账号激活令牌表
-- 开通租户创建的首个管理员等待激活账号通过激活令牌设置密码。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS activation_tokens (
    token_hash  VARCHAR(64) PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at  TIMESTAMPTZ NOT NULL,
    used_at     TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_activation_tokens_user_id
    ON activation_tokens (user_id);
CREATE INDEX IF NOT EXISTS idx_activation_tokens_expires_at
    ON activation_tokens (expires_at);

COMMENT ON TABLE activation_tokens IS '一次性账号激活令牌表，只保存令牌哈希';
COMMENT ON COLUMN activation_tokens.token_hash IS '激活令牌的 SHA-256 十六进制哈希';
COMMENT ON COLUMN activation_tokens.user_id IS '令牌所属用户，引用 users.id';
COMMENT ON COLUMN activation_tokens.expires_at IS '令牌过期时间';
COMMENT ON COLUMN activation_tokens.used_at IS '令牌使用或失效时间；NULL 表示尚未使用';

-- ------------------------------------------------------------
-- 已撤销访问令牌表
-- 退出登录后按 JWT jti 写入黑名单，保留到令牌 exp 过期后可清理。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti             VARCHAR(64) PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at ON revoked_tokens (expires_at);

COMMENT ON TABLE revoked_tokens IS '已撤销访问令牌黑名单：logout 后旧 JWT 在过期前不可再使用';
COMMENT ON COLUMN revoked_tokens.jti IS 'JWT 唯一标识 jti，仅保存标识不保存令牌明文';
COMMENT ON COLUMN revoked_tokens.user_id IS '令牌所属用户主键';
COMMENT ON COLUMN revoked_tokens.expires_at IS '令牌过期时间，过期后对应撤销记录可清理';

-- ------------------------------------------------------------
-- 问答会话摘要表
-- 只保存侧边栏列表需要的元数据，完整消息由 LangGraph checkpointer 保存。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id      VARCHAR(64) PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL REFERENCES tenants (tenant_id) ON DELETE RESTRICT,
    user_id         BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title           TEXT NOT NULL,
    message_count   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chat_sessions_title_not_empty CHECK (char_length(btrim(title)) > 0),
    CONSTRAINT chat_sessions_message_count_non_negative CHECK (message_count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_chat_sessions_owner_updated
    ON chat_sessions (tenant_id, user_id, updated_at DESC, session_id DESC);

DROP TRIGGER IF EXISTS trg_chat_sessions_updated_at ON chat_sessions;
CREATE TRIGGER trg_chat_sessions_updated_at
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW
    EXECUTE FUNCTION set_updated_at();

COMMENT ON TABLE chat_sessions IS '问答会话摘要：供当前用户对话记录列表分页查询，完整消息由 checkpointer 保存';
COMMENT ON COLUMN chat_sessions.session_id IS '会话 ID，与 POST /api/v1/chat 返回的 session_id 一致';
COMMENT ON COLUMN chat_sessions.tenant_id IS '会话所属租户，用于租户隔离';
COMMENT ON COLUMN chat_sessions.user_id IS '会话所属用户主键，只允许本人查看';
COMMENT ON COLUMN chat_sessions.title IS '由首轮用户问题生成的会话标题';
COMMENT ON COLUMN chat_sessions.message_count IS '会话内用户和助手消息总数';
COMMENT ON COLUMN chat_sessions.created_at IS '会话创建时间';
COMMENT ON COLUMN chat_sessions.updated_at IS '最近一轮问答完成时间';

-- ------------------------------------------------------------
-- 问答 trace 归属表
-- 保存每轮问答 trace_id 的租户和用户归属，供反馈接口校验。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_traces (
    trace_id        VARCHAR(128) PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL REFERENCES tenants (tenant_id) ON DELETE RESTRICT,
    user_id         BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    session_id      VARCHAR(64) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chat_traces_trace_id_not_empty CHECK (char_length(btrim(trace_id)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_chat_traces_owner_created
    ON chat_traces (tenant_id, user_id, created_at DESC);

COMMENT ON TABLE chat_traces IS '问答 trace 归属记录：校验回答反馈只能提交到本人当前租户产生的回答';
COMMENT ON COLUMN chat_traces.trace_id IS '问答响应返回的 trace_id';
COMMENT ON COLUMN chat_traces.tenant_id IS '产生该回答的租户';
COMMENT ON COLUMN chat_traces.user_id IS '产生该回答的用户主键';
COMMENT ON COLUMN chat_traces.session_id IS '所属会话 ID；不设外键，删除会话后仍保留供反馈审计使用';
COMMENT ON COLUMN chat_traces.created_at IS '回答产生时间';

-- ------------------------------------------------------------
-- 回答反馈表
-- 按 trace_id 关联问答轮次，支持点赞/点踩、原因和补充说明。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id     BIGSERIAL PRIMARY KEY,
    trace_id        VARCHAR(128) NOT NULL REFERENCES chat_traces (trace_id) ON DELETE RESTRICT,
    tenant_id       VARCHAR(64) NOT NULL REFERENCES tenants (tenant_id) ON DELETE RESTRICT,
    user_id         BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    rating          VARCHAR(8) NOT NULL,
    reason          VARCHAR(32),
    comment         TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT feedback_rating_valid CHECK (rating IN ('up', 'down')),
    CONSTRAINT feedback_reason_valid CHECK (
        reason IS NULL OR reason IN (
            'incorrect_answer',
            'insufficient_evidence',
            'citation_error',
            'irrelevant',
            'permission_issue',
            'other'
        )
    ),
    CONSTRAINT feedback_comment_length CHECK (comment IS NULL OR char_length(comment) <= 1000)
);

CREATE INDEX IF NOT EXISTS idx_feedback_trace_id ON feedback (trace_id);
CREATE INDEX IF NOT EXISTS idx_feedback_owner_created
    ON feedback (tenant_id, user_id, created_at DESC);

COMMENT ON TABLE feedback IS '回答反馈：按 trace_id 关联问答轮次，支持点赞/点踩、原因和补充说明';
COMMENT ON COLUMN feedback.feedback_id IS '反馈记录主键';
COMMENT ON COLUMN feedback.trace_id IS '对应的问答 trace_id';
COMMENT ON COLUMN feedback.tenant_id IS '提交反馈时所在租户';
COMMENT ON COLUMN feedback.user_id IS '提交反馈的用户主键';
COMMENT ON COLUMN feedback.rating IS 'feedback rating：up / down';
COMMENT ON COLUMN feedback.reason IS '反馈原因枚举，可选';
COMMENT ON COLUMN feedback.comment IS '补充说明，可选，最长 1000 字符';
COMMENT ON COLUMN feedback.created_at IS '反馈创建时间';

-- ------------------------------------------------------------
-- 初始租户：仅写入租户，不写入演示用户
-- 演示用户由 scripts/seed_auth.py 使用 Argon2 哈希密码后创建。
-- ------------------------------------------------------------
INSERT INTO tenants (tenant_id, display_name, editions)
VALUES
    ('tenant-a', 'tenant-a (Cloud)', ARRAY['cloud']::TEXT[]),
    ('tenant-b', 'tenant-b (Self-host)', ARRAY['self-host']::TEXT[]),
    ('tenant-c', 'tenant-c (Cloud + Self-host)', ARRAY['cloud', 'self-host']::TEXT[]),
    ('platform', 'ServiceRAG 平台', ARRAY['cloud', 'self-host']::TEXT[])
ON CONFLICT (tenant_id) DO NOTHING;

-- ------------------------------------------------------------
-- 离线评测批次表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS eval_runs (
    run_id          VARCHAR(64) PRIMARY KEY,
    status          VARCHAR(16) NOT NULL,
    total_cases     INTEGER NOT NULL,
    categories      TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    k               INTEGER NOT NULL,
    metrics         JSONB,
    error_message   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at      TIMESTAMPTZ,
    finished_at     TIMESTAMPTZ,
    CONSTRAINT eval_runs_status_valid CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    CONSTRAINT eval_runs_total_cases_positive CHECK (total_cases > 0),
    CONSTRAINT eval_runs_k_valid CHECK (k BETWEEN 1 AND 20)
);

CREATE INDEX IF NOT EXISTS idx_eval_runs_created_at
    ON eval_runs (created_at DESC, run_id DESC);
CREATE INDEX IF NOT EXISTS idx_eval_runs_status
    ON eval_runs (status);

COMMENT ON TABLE eval_runs IS '离线评测批次：记录评测状态、类别、K 值和汇总指标';
COMMENT ON COLUMN eval_runs.run_id IS '评测批次 ID，例如 eval_20261226_001';
COMMENT ON COLUMN eval_runs.status IS 'pending / running / completed / failed';
COMMENT ON COLUMN eval_runs.total_cases IS '本次评测用例总数';
COMMENT ON COLUMN eval_runs.categories IS '实际执行的评测类别';
COMMENT ON COLUMN eval_runs.k IS '检索返回条数（1~20）';
COMMENT ON COLUMN eval_runs.metrics IS '批次完成后的 11 项汇总指标；未完成时为 NULL';
COMMENT ON COLUMN eval_runs.error_message IS '失败时的脱敏错误摘要';
COMMENT ON COLUMN eval_runs.created_at IS '批次创建时间';
COMMENT ON COLUMN eval_runs.started_at IS '开始执行时间';
COMMENT ON COLUMN eval_runs.finished_at IS '结束时间（成功或失败）';

-- ------------------------------------------------------------
-- 逐条评测结果表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS eval_results (
    id              BIGSERIAL PRIMARY KEY,
    run_id          VARCHAR(64) NOT NULL REFERENCES eval_runs (run_id) ON DELETE CASCADE,
    eval_id         VARCHAR(64) NOT NULL,
    category        VARCHAR(32) NOT NULL,
    question        TEXT NOT NULL,
    status          VARCHAR(16) NOT NULL,
    metrics         JSONB NOT NULL DEFAULT '{}'::JSONB,
    answer          TEXT,
    refused         BOOLEAN NOT NULL DEFAULT false,
    latency_ms      INTEGER,
    token_count     INTEGER,
    error_message   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT eval_results_status_valid CHECK (status IN ('completed', 'failed')),
    CONSTRAINT eval_results_run_eval_unique UNIQUE (run_id, eval_id)
);

CREATE INDEX IF NOT EXISTS idx_eval_results_run_id
    ON eval_results (run_id);

COMMENT ON TABLE eval_results IS '逐条评测结果：保存每条用例的检索、回答、引用和判定指标';
COMMENT ON COLUMN eval_results.run_id IS '所属评测批次，引用 eval_runs.run_id';
COMMENT ON COLUMN eval_results.eval_id IS '评测用例 ID，例如 SD-001';
COMMENT ON COLUMN eval_results.category IS '评测类别';
COMMENT ON COLUMN eval_results.question IS '评测问题';
COMMENT ON COLUMN eval_results.status IS 'completed / failed';
COMMENT ON COLUMN eval_results.metrics IS '单条用例指标与判定明细';
COMMENT ON COLUMN eval_results.answer IS '模型回答文本；失败时可为空';
COMMENT ON COLUMN eval_results.refused IS '模型是否拒答';
COMMENT ON COLUMN eval_results.latency_ms IS '端到端回答耗时（毫秒）';
COMMENT ON COLUMN eval_results.token_count IS '单条用例估算或统计的 token 数';
COMMENT ON COLUMN eval_results.error_message IS '单条用例失败时的脱敏错误摘要';
COMMENT ON COLUMN eval_results.created_at IS '结果写入时间';

-- ------------------------------------------------------------
-- 租户与成员审计日志表
-- 只追加记录租户开通/启停、成员创建/调整/重发激活令牌和账号激活事件。
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    tenant_id       VARCHAR(64) NOT NULL,
    actor_user_id   BIGINT,
    actor_username  VARCHAR(80) NOT NULL,
    actor_role      VARCHAR(32) NOT NULL,
    action          VARCHAR(64) NOT NULL,
    target_type     VARCHAR(32) NOT NULL,
    target_id       VARCHAR(64) NOT NULL,
    details         JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant_created
    ON audit_logs (tenant_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created
    ON audit_logs (created_at DESC, id DESC);

COMMENT ON TABLE audit_logs IS '租户与成员审计日志表：只追加记录管理变更，不提供修改和删除接口';
COMMENT ON COLUMN audit_logs.tenant_id IS '被操作的目标租户 ID';
COMMENT ON COLUMN audit_logs.actor_user_id IS '操作人用户主键；系统事件可为空';
COMMENT ON COLUMN audit_logs.actor_username IS '操作人用户名快照';
COMMENT ON COLUMN audit_logs.actor_role IS '操作人角色快照';
COMMENT ON COLUMN audit_logs.action IS '审计事件名，例如 tenant.created / member.updated';
COMMENT ON COLUMN audit_logs.target_type IS '操作对象类型：tenant / member';
COMMENT ON COLUMN audit_logs.target_id IS '操作对象 ID，租户 ID 或成员用户 ID 字符串';
COMMENT ON COLUMN audit_logs.details IS '非敏感变更明细 JSON，不记录密码、令牌等敏感信息';
COMMENT ON COLUMN audit_logs.created_at IS '事件时间';
