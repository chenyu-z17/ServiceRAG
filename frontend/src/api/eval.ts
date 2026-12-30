import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type {
  EvalRunAccepted,
  EvalRunDetail,
  EvalRunRequest,
  EvalRunSummary,
  ListEvalRunsParams,
  PageResult,
} from "./types";

export const evalApi = {
  /** 评测记录列表：GET /api/v1/eval/runs */
  listRuns(
    params: ListEvalRunsParams = {},
    signal?: AbortSignal,
  ): Promise<PageResult<EvalRunSummary>> {
    return apiRequest<PageResult<EvalRunSummary>>(ENDPOINTS.eval.runs, {
      query: {
        page: params.page ?? 1,
        page_size: params.page_size ?? 20,
      },
      signal,
    });
  },

  run(body: EvalRunRequest): Promise<EvalRunAccepted> {
    const payload: EvalRunRequest = {};
    if (body.categories && body.categories.length > 0) payload.categories = body.categories;
    if (body.k !== undefined) payload.k = body.k;
    return apiRequest<EvalRunAccepted>(ENDPOINTS.eval.run, {
      method: "POST",
      body: payload,
    });
  },

  getRun(runId: string, signal?: AbortSignal): Promise<EvalRunDetail> {
    return apiRequest<EvalRunDetail>(ENDPOINTS.eval.runDetail(runId), { signal });
  },
};
