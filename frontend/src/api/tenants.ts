import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type {
  CreateTenantRequest,
  CreateTenantResponse,
  ListTenantsParams,
  PageResult,
  TenantSummary,
  UpdateTenantRequest,
} from "./types";

export const tenantsApi = {
  list(params: ListTenantsParams = {}, signal?: AbortSignal): Promise<PageResult<TenantSummary>> {
    return apiRequest<PageResult<TenantSummary>>(ENDPOINTS.admin.tenants, {
      query: {
        page: params.page,
        page_size: params.page_size,
        status: params.status,
        q: params.q,
      },
      signal,
    });
  },

  create(body: CreateTenantRequest): Promise<CreateTenantResponse> {
    return apiRequest<CreateTenantResponse>(ENDPOINTS.admin.tenants, {
      method: "POST",
      body,
    });
  },

  /** 启用或停用租户：PATCH /api/v1/admin/tenants/{tenant_id} */
  updateStatus(tenantId: string, body: UpdateTenantRequest): Promise<TenantSummary> {
    return apiRequest<TenantSummary>(ENDPOINTS.admin.tenant(tenantId), {
      method: "PATCH",
      body,
    });
  },
};
