import { ApiError } from "./errors";
import type { ApiEnvelope, FieldErrorsData, ValidationIssue } from "./types";

export type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE" | "PUT";

export type QueryValue = string | number | boolean | null | undefined | Array<string | number>;

export type QueryParams = Record<string, QueryValue>;

export interface ApiRequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: QueryParams;
  /** 是否附带 Authorization 请求头，默认 true */
  auth?: boolean;
  /** 401 时是否仍按登录失效处理；修改密码等“验证旧凭据”的接口应设为 true 以免误登出 */
  skipUnauthorized?: boolean;
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

/** 空字符串表示同源请求（开发环境由 Vite 代理 /api 到后端）。 */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

let tokenGetter: () => string | null = () => null;
let unauthorizedHandler: () => void = () => undefined;

/** 在应用入口注入 token 读取与 401 处理，避免 http 层直接依赖状态库。 */
export function configureHttp(options: {
  getToken: () => string | null;
  onUnauthorized: () => void;
}): void {
  tokenGetter = options.getToken;
  unauthorizedHandler = options.onUnauthorized;
}

export function getAccessToken(): string | null {
  return tokenGetter();
}

export function triggerUnauthorized(): void {
  unauthorizedHandler();
}

/** 生成带 Bearer 的请求头，供 SSE / Blob 等非 JSON 请求复用。 */
export function buildAuthHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = tokenGetter();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : { ...extra };
}

export function buildQueryString(query?: QueryParams): string {
  if (!query) return "";
  const search = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    if (Array.isArray(value)) {
      value.forEach((item) => search.append(key, String(item)));
    } else {
      search.append(key, String(value));
    }
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

function extractFieldErrors(data: unknown): ValidationIssue[] {
  if (!data || typeof data !== "object") return [];
  const errors = (data as FieldErrorsData).errors;
  return Array.isArray(errors) ? errors : [];
}

function unwrapEnvelope<T>(
  status: number,
  envelope: ApiEnvelope<unknown> | null,
  hadAuth: boolean,
  allowUnauthorizedHandling = true,
): T {
  if (status >= 200 && status < 300 && envelope?.code === "OK") {
    return envelope.data as T;
  }
  const body: ApiEnvelope<unknown> = envelope ?? {
    code: "HTTP_ERROR",
    message: `请求失败（HTTP ${status}）`,
    data: null,
  };
  const error = new ApiError({
    status,
    code: body.code || "HTTP_ERROR",
    message: body.message || "请求失败，请稍后重试",
    fieldErrors: extractFieldErrors(body.data),
  });
  if (status === 401 && hadAuth && allowUnauthorizedHandling) {
    unauthorizedHandler();
  }
  throw error;
}

async function parseJsonEnvelope(response: Response): Promise<ApiEnvelope<unknown> | null> {
  try {
    const contentType = response.headers.get("content-type") ?? "";
    if (contentType.includes("json")) {
      return (await response.json()) as ApiEnvelope<unknown>;
    }
    const text = await response.text();
    return text ? (JSON.parse(text) as ApiEnvelope<unknown>) : null;
  } catch {
    return null;
  }
}

/**
 * 统一 JSON 请求入口。
 * - 自动拼接 API_BASE_URL / 查询参数 / Authorization
 * - 解析 ApiEnvelope，只在 code=OK 且 2xx 时返回 data
 * - 401 且请求带鉴权时触发全局登出处理（skipUnauthorized=true 的请求除外）
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { method = "GET", body, query, auth = true, skipUnauthorized = false, headers = {}, signal } = options;
  const token = auth ? tokenGetter() : null;

  const url = /^https?:\/\//i.test(path)
    ? `${path}${buildQueryString(query)}`
    : `${API_BASE_URL}${path}${buildQueryString(query)}`;

  const finalHeaders: Record<string, string> = {
    Accept: "application/json",
    ...headers,
  };
  if (auth && token) {
    finalHeaders.Authorization = `Bearer ${token}`;
  }

  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    // 浏览器需要自动生成 multipart boundary，不能手动设置 Content-Type。
    payload = body;
  } else if (body !== undefined) {
    finalHeaders["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: finalHeaders,
      body: payload,
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      message: "无法连接到服务，请检查网络或确认后端已启动",
    });
  }

  const envelope = await parseJsonEnvelope(response);
  return unwrapEnvelope<T>(response.status, envelope, auth, !skipUnauthorized);
}

/**
 * 获取受保护二进制资源（例如 `GET /api/v1/images/{image_id}`）。
 * 调用方应传入 `GET` 路径并通过 Blob URL 渲染，禁止把 JWT 拼到 URL 查询参数。
 */
export async function apiBlob(path: string, signal?: AbortSignal): Promise<Blob> {
  const url = /^https?:\/\//i.test(path) ? path : `${API_BASE_URL}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: buildAuthHeaders({ Accept: "image/*" }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      message: "图片请求失败，请检查网络或服务状态",
    });
  }
  if (!response.ok) {
    const envelope = await parseJsonEnvelope(response);
    return unwrapEnvelope<Blob>(response.status, envelope, true);
  }
  return response.blob();
}
