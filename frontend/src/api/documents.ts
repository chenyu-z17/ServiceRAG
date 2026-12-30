import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type {
  DocumentDetailResponse,
  DocumentSummary,
  ListDocumentsParams,
  PageResult,
  TriggerIngestRequest,
  TriggerIngestResponse,
  UpdateDocumentStatusRequest,
} from "./types";

export const documentsApi = {
  list(
    params: ListDocumentsParams = {},
    signal?: AbortSignal,
  ): Promise<PageResult<DocumentSummary>> {
    return apiRequest<PageResult<DocumentSummary>>(ENDPOINTS.documents.list, {
      query: {
        page: params.page,
        page_size: params.page_size,
        source_type: params.source_type,
        status: params.status,
        q: params.q,
      },
      signal,
    });
  },

  detail(docId: string, signal?: AbortSignal): Promise<DocumentDetailResponse> {
    return apiRequest<DocumentDetailResponse>(ENDPOINTS.documents.detail(docId), { signal });
  },

  /** 归档或恢复文档：PATCH /api/v1/documents/{doc_id} */
  updateStatus(docId: string, body: UpdateDocumentStatusRequest): Promise<DocumentSummary> {
    return apiRequest<DocumentSummary>(ENDPOINTS.documents.detail(docId), {
      method: "PATCH",
      body,
    });
  },

  /** 删除文档：DELETE /api/v1/documents/{doc_id} */
  remove(docId: string): Promise<null> {
    return apiRequest<null>(ENDPOINTS.documents.detail(docId), { method: "DELETE" });
  },

  triggerIngest(body: TriggerIngestRequest): Promise<TriggerIngestResponse> {
    return apiRequest<TriggerIngestResponse>(ENDPOINTS.ingest.trigger, {
      method: "POST",
      body,
    });
  },
};
