import type { ValidationIssue } from "./types";

export interface ApiErrorInit {
  status: number;
  code: string;
  message: string;
  fieldErrors?: ValidationIssue[];
}

/** 统一业务/网络异常；页面直接展示 message，并可用 code/fieldErrors 做进一步处理。 */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fieldErrors: ValidationIssue[];

  constructor({ status, code, message, fieldErrors = [] }: ApiErrorInit) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }

  get isForbidden(): boolean {
    return this.status === 403;
  }
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message || "请求失败，请稍后重试";
  return "请求失败，请稍后重试";
}

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

export function asApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof DOMException && error.name === "AbortError") {
    return new ApiError({ status: 0, code: "ABORTED", message: "请求已取消" });
  }
  const message = error instanceof Error ? error.message : "请求失败，请稍后重试";
  return new ApiError({ status: 0, code: "NETWORK_ERROR", message });
}
