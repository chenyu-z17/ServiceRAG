import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type { AuditLogItem, ListAuditLogsParams, PageResult } from "./types";

export const auditApi = {
  /** 审计日志列表：GET /api/v1/audit-logs */
  list(
    params: ListAuditLogsParams = {},
    signal?: AbortSignal,
  ): Promise<PageResult<AuditLogItem>> {
    return apiRequest<PageResult<AuditLogItem>>(ENDPOINTS.audit, {
      query: {
        page: params.page ?? 1,
        page_size: params.page_size ?? 20,
        action: params.action,
      },
      signal,
    });
  },
};
