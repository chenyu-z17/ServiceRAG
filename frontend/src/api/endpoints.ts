/**
 * 接口路径集中定义：与 `docs/api-documentation.md` 一一对应。
 * 这里只保存相对路径，具体 API 地址由 http.ts 根据 VITE_API_BASE_URL 拼接。
 */
export const ENDPOINTS = {
  health: "/health",
  auth: {
    register: "/api/v1/auth/register",
    login: "/api/v1/auth/login",
    me: "/api/v1/auth/me",
    activate: "/api/v1/auth/activate",
    changePassword: "/api/v1/auth/change-password",
    logout: "/api/v1/auth/logout",
    avatar: "/api/v1/auth/me/avatar",
  },
  search: "/api/v1/search",
  chat: "/api/v1/chat",
  chatSessions: "/api/v1/chat/sessions",
  chatSession: (sessionId: string) =>
    `/api/v1/chat/sessions/${encodeURIComponent(sessionId)}`,
  uploads: {
    images: "/api/v1/uploads/images",
  },
  documents: {
    upload: "/api/v1/documents/upload",
    list: "/api/v1/documents",
    detail: (docId: string) => `/api/v1/documents/${encodeURIComponent(docId)}`,
  },
  ingest: {
    trigger: "/api/v1/ingest",
  },
  images: {
    detail: (imageId: string) => `/api/v1/images/${encodeURIComponent(imageId)}`,
  },
  feedback: "/api/v1/feedback",
  audit: "/api/v1/audit-logs",
  eval: {
    run: "/api/v1/eval/run",
    runs: "/api/v1/eval/runs",
    runDetail: (runId: string) => `/api/v1/eval/runs/${encodeURIComponent(runId)}`,
  },
  admin: {
    tenants: "/api/v1/admin/tenants",
    tenant: (tenantId: string) =>
      `/api/v1/admin/tenants/${encodeURIComponent(tenantId)}`,
  },
  tenant: {
    members: "/api/v1/tenant/members",
    member: (userId: number) => `/api/v1/tenant/members/${encodeURIComponent(String(userId))}`,
    memberActivation: (userId: number) =>
      `/api/v1/tenant/members/${encodeURIComponent(String(userId))}/activation`,
  },
} as const;
