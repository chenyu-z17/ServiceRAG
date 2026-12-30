import type {
  AuditAction,
  DocumentEdition,
  DocumentStatus,
  EvalCategory,
  FeedbackReason,
  FeedbackRating,
  IngestResultStatus,
  MemberStatus,
  RefusalReason,
  SourceType,
  TenantAdminActivationStatus,
  TenantStatus,
} from "@/api/types";

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  product_doc: "产品文档",
  sop: "内部 SOP",
  ticket: "历史工单",
};

export const SOURCE_TYPE_OPTIONS: Array<{ value: SourceType; label: string }> = [
  { value: "product_doc", label: "产品文档" },
  { value: "sop", label: "内部 SOP" },
  { value: "ticket", label: "历史工单" },
];

export const DOCUMENT_STATUS_LABELS: Record<DocumentStatus, string> = {
  active: "正常",
  indexing: "入库中",
  failed: "失败",
  archived: "已归档",
};

export const INGEST_RESULT_STATUS_LABELS: Record<IngestResultStatus, string> = {
  indexed: "已重建",
  skipped: "已跳过",
  failed: "失败",
};

export const MEMBER_STATUS_LABELS: Record<MemberStatus, string> = {
  active: "正常",
  disabled: "已停用",
  pending_activation: "待激活",
};

export const TENANT_STATUS_LABELS: Record<TenantStatus, string> = {
  active: "正常",
  disabled: "已停用",
};

export const TENANT_ADMIN_ACTIVATION_STATUS_LABELS: Record<TenantAdminActivationStatus, string> = {
  active: "已激活",
  pending_activation: "待激活",
  disabled: "已停用",
  none: "无管理员",
};

export const REFUSAL_REASON_LABELS: Record<RefusalReason, string> = {
  insufficient_evidence: "证据不足",
  permission_denied: "权限范围受限",
};

export function editionLabel(edition: DocumentEdition | string): string {
  if (edition === "cloud") return "Cloud";
  if (edition === "self-host") return "Self-host";
  if (edition === "both") return "Cloud + Self-host";
  return edition || "-";
}

export const FEEDBACK_REASON_OPTIONS: Array<{ value: FeedbackReason; label: string }> = [
  { value: "incorrect_answer", label: "回答内容不正确" },
  { value: "insufficient_evidence", label: "证据不足却给出了回答" },
  { value: "citation_error", label: "引用与原文不匹配" },
  { value: "irrelevant", label: "回答与问题无关" },
  { value: "permission_issue", label: "权限范围或数据范围异常" },
  { value: "other", label: "其他问题" },
];

export const EVAL_CATEGORY_OPTIONS: Array<{ value: EvalCategory; label: string; hint: string }> = [
  { value: "single_doc", label: "单文档问答", hint: "single_doc" },
  { value: "multi_doc", label: "跨文档综合", hint: "multi_doc" },
  { value: "table_code_error", label: "表格与代码错误", hint: "table_code_error" },
  { value: "edition_diff", label: "版本差异", hint: "edition_diff" },
  { value: "no_answer", label: "应当拒答", hint: "no_answer" },
  { value: "permission", label: "权限隔离", hint: "permission" },
];

export const FEEDBACK_RATING_LABELS: Record<FeedbackRating, string> = {
  up: "有帮助",
  down: "需要改进",
};

export const AUDIT_ACTION_LABELS: Record<AuditAction, string> = {
  "tenant.created": "开通租户",
  "tenant.status_updated": "变更租户状态",
  "member.created": "创建成员",
  "member.updated": "调整成员",
  "member.activation_resent": "重发激活令牌",
  "member.activated": "成员激活",
};

export const AUDIT_ACTION_OPTIONS: Array<{ value: AuditAction | ""; label: string }> = [
  { value: "", label: "全部事件" },
  ...(Object.keys(AUDIT_ACTION_LABELS) as AuditAction[]).map((value) => ({
    value,
    label: `${AUDIT_ACTION_LABELS[value]} · ${value}`,
  })),
];
