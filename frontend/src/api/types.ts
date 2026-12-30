/**
 * 与 `docs/api-documentation.md` 对齐的接口类型定义。
 * 字段命名保持后端 snake_case，避免在 API 层做隐式转换。
 */

export type ApiCode = string;

export interface ApiEnvelope<T> {
  code: ApiCode;
  message: string;
  data: T;
}

/** GET /health 的 data 结构 */
export interface HealthData {
  status: string;
  app: string;
  env: string;
}

export interface ValidationIssue {
  field: string;
  message: string;
}

export interface FieldErrorsData {
  errors?: ValidationIssue[];
}

export interface PageResult<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

// ---------------------------------------------------------------------------
// 身份、租户与权限
// ---------------------------------------------------------------------------

export type TenantRole = "customer" | "agent" | "admin";
export type UserRole = TenantRole | "platform_admin";
export type Edition = "cloud" | "self-host";
export type DocumentEdition = Edition | "both";

export interface UserInfo {
  id: number;
  username: string;
  email: string;
  display_name: string | null;
  /** 受保护头像地址；未设置头像时为 null */
  avatar_url: string | null;
  tenant_id: string;
  role: UserRole;
  editions: Edition[];
}

export interface AuthData {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserInfo;
}

export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface ActivateRequest {
  activation_token: string;
  new_password: string;
}

export interface ChangePasswordRequest {
  old_password: string;
  new_password: string;
}

export interface UpdateProfileRequest {
  display_name?: string | null;
  email?: string;
}

// ---------------------------------------------------------------------------
// 检索与引用
// ---------------------------------------------------------------------------

export interface ImageRef {
  image_id: string;
  url: string;
  alt: string | null;
  caption: string | null;
  parent_id: string;
}

export interface Citation {
  index: number;
  doc_id: string;
  parent_id: string;
  title: string;
  source_type: string;
  edition: string;
  heading_path: string[];
  source_url: string | null;
  quote: string | null;
}

export interface SearchRequest {
  query: string;
  k?: number;
}

export interface SearchResultItem {
  parent_id: string;
  doc_id: string;
  source_type: string;
  title: string;
  heading_path: string[];
  content: string;
  score: number;
  child_id: string;
  child_text: string;
  edition: string;
  topic: string;
  source_url: string | null;
}

export interface SearchResponse {
  query: string;
  trace_id: string;
  results: SearchResultItem[];
  images: ImageRef[];
}

// ---------------------------------------------------------------------------
// 问答与反馈
// ---------------------------------------------------------------------------

export type RefusalReason = "insufficient_evidence" | "permission_denied";

export interface ChatRequest {
  question: string;
  session_id?: string;
  stream?: boolean;
}

export interface ChatResponse {
  session_id: string;
  answer: string;
  citations: Citation[];
  images: ImageRef[];
  refused: boolean;
  refusal_reason: RefusalReason | null;
  trace_id: string;
}

/** 服务端保存的对话消息（GET /api/v1/chat/sessions/{session_id}） */
export interface ChatSessionMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  citations: Citation[];
  images: ImageRef[];
  refused: boolean;
  refusal_reason: RefusalReason | null;
  trace_id: string | null;
}

/** 对话记录摘要（GET /api/v1/chat/sessions） */
export interface ChatSessionSummary {
  session_id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

/** 对话记录详情（GET /api/v1/chat/sessions/{session_id}） */
export interface ChatSessionDetail extends ChatSessionSummary {
  messages: ChatSessionMessage[];
}

export interface ListChatSessionsParams {
  page?: number;
  page_size?: number;
}

export type FeedbackRating = "up" | "down";
export type FeedbackReason =
  | "incorrect_answer"
  | "insufficient_evidence"
  | "citation_error"
  | "irrelevant"
  | "permission_issue"
  | "other";

export interface FeedbackRequest {
  trace_id: string;
  rating: FeedbackRating;
  reason?: FeedbackReason;
  comment?: string;
}

export interface FeedbackResponse {
  feedback_id: number;
  trace_id: string;
  created_at: string;
}

// ---------------------------------------------------------------------------
// 图片、文档与入库
// ---------------------------------------------------------------------------

export type SourceType = "product_doc" | "sop" | "ticket";
export type DocumentStatus = "active" | "indexing" | "failed" | "archived";
export type IngestResultStatus = "indexed" | "skipped" | "failed";

export interface UploadedImageItem {
  image_id: string;
  file_name: string;
  mime_type: string;
  file_size: number;
  sha256: string;
  width: number | null;
  height: number | null;
  url: string;
  duplicate: boolean;
}

export interface UploadImagesResponse {
  items: UploadedImageItem[];
}

export interface UploadDocumentParams {
  file: File;
  source_type: SourceType;
  force?: boolean;
}

export interface UploadDocumentResult {
  doc_id: string;
  source_type: SourceType;
  tenant_scope: string;
  status: "indexed" | "skipped";
  stats: {
    parent_count: number;
    child_count: number;
    image_count: number;
  };
}

export interface TriggerIngestRequest {
  doc_ids: string[];
  force?: boolean;
}

export interface IngestTriggerResultItem {
  doc_id: string;
  status: IngestResultStatus;
  parent_count: number;
  child_count: number;
  image_count: number;
  error_message: string | null;
}

export interface TriggerIngestResponse {
  total: number;
  indexed: number;
  skipped: number;
  failed: number;
  results: IngestTriggerResultItem[];
}

export interface DocumentSummary {
  doc_id: string;
  source_type: SourceType;
  title: string;
  edition: DocumentEdition;
  topic: string;
  tenant_scope: string;
  acl_groups: TenantRole[];
  status: DocumentStatus;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetailDocument extends DocumentSummary {
  source_url: string | null;
}

export interface DocumentDetailResponse {
  document: DocumentDetailDocument;
  parent_count: number;
  child_count: number;
  image_count: number;
}

export interface ListDocumentsParams {
  page?: number;
  page_size?: number;
  source_type?: SourceType;
  status?: DocumentStatus;
  q?: string;
}

export interface UpdateDocumentStatusRequest {
  status: "active" | "archived";
}

// ---------------------------------------------------------------------------
// 离线评测
// ---------------------------------------------------------------------------

export type EvalCategory =
  | "single_doc"
  | "multi_doc"
  | "table_code_error"
  | "edition_diff"
  | "no_answer"
  | "permission";

export type EvalRunStatus = "pending" | "running" | "completed" | "failed";

export interface EvalRunRequest {
  categories?: EvalCategory[];
  k?: number;
}

export interface EvalRunAccepted {
  run_id: string;
  status: EvalRunStatus;
  total_cases: number;
}

export interface EvalMetrics {
  recall_at_k: number;
  mrr: number;
  ndcg: number;
  answer_accuracy: number;
  faithfulness: number;
  citation_accuracy: number;
  no_answer_accuracy: number;
  acl_leakage_rate: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  token_cost: number;
}

export interface EvalRunDetail {
  run_id: string;
  status: EvalRunStatus;
  total_cases: number;
  metrics: EvalMetrics | null;
  started_at: string | null;
  finished_at: string | null;
}

/** 评测记录摘要（GET /api/v1/eval/runs）；指标通过详情接口查询 */
export interface EvalRunSummary {
  run_id: string;
  status: EvalRunStatus;
  total_cases: number;
  categories: EvalCategory[];
  k: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ListEvalRunsParams {
  page?: number;
  page_size?: number;
}

// ---------------------------------------------------------------------------
// 成员与租户开通
// ---------------------------------------------------------------------------

export type TenantStatus = "active" | "disabled";

export type TenantAdminActivationStatus = "active" | "pending_activation" | "disabled" | "none";

export type MemberStatus = "active" | "disabled" | "pending_activation";

export interface MemberInfo {
  id: number;
  username: string;
  email: string;
  display_name: string | null;
  role: TenantRole;
  status: MemberStatus;
  created_at: string;
}

export interface ActivationInfo {
  activation_token: string;
  expires_at: string;
}

export interface ListMembersParams {
  page?: number;
  page_size?: number;
  role?: TenantRole;
  status?: "active" | "disabled";
}

export interface CreateMemberRequest {
  username: string;
  email: string;
  display_name?: string;
  role: TenantRole;
}

export interface CreateMemberResponse {
  member: MemberInfo;
  activation: ActivationInfo;
}

export interface UpdateMemberRequest {
  role?: TenantRole;
  status?: "active" | "disabled";
}

export interface TenantInfo {
  tenant_id: string;
  display_name: string;
  editions: Edition[];
  status: TenantStatus;
}

export interface TenantSummary extends TenantInfo {
  member_count: number;
  admin_activation_status: TenantAdminActivationStatus;
  created_at: string;
  updated_at: string;
}

export interface ListTenantsParams {
  page?: number;
  page_size?: number;
  status?: TenantStatus;
  q?: string;
}

export interface UpdateTenantRequest {
  status: TenantStatus;
}

export interface CreateTenantRequest {
  tenant_id: string;
  display_name: string;
  editions: Edition[];
  admin: {
    username: string;
    email: string;
    display_name?: string;
  };
  activation_ttl_minutes?: number;
}

export interface CreateTenantResponse {
  tenant: TenantInfo;
  admin: {
    id: number;
    username: string;
    email: string;
    role: "admin";
    status: "pending_activation";
  };
  activation: ActivationInfo;
}

// ---------------------------------------------------------------------------
// 审计日志
// ---------------------------------------------------------------------------

export type AuditAction =
  | "tenant.created"
  | "tenant.status_updated"
  | "member.created"
  | "member.updated"
  | "member.activation_resent"
  | "member.activated";

export interface AuditLogItem {
  id: number;
  tenant_id: string;
  actor_user_id: number | null;
  actor_username: string;
  actor_role: string;
  action: AuditAction;
  target_type: "tenant" | "member";
  target_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ListAuditLogsParams {
  page?: number;
  page_size?: number;
  action?: AuditAction;
}
