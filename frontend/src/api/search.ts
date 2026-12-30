import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type { SearchRequest, SearchResponse } from "./types";

export const searchApi = {
  search(body: SearchRequest, signal?: AbortSignal): Promise<SearchResponse> {
    return apiRequest<SearchResponse>(ENDPOINTS.search, {
      method: "POST",
      body,
      signal,
    });
  },
};
