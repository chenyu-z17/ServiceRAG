import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type { HealthData } from "./types";

export const healthApi = {
  /** 健康检查：GET /health（公开接口，不携带 Authorization） */
  check(signal?: AbortSignal): Promise<HealthData> {
    return apiRequest<HealthData>(ENDPOINTS.health, {
      auth: false,
      signal,
    });
  },
};
