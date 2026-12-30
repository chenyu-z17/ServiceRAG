import type { TenantRole, UserRole } from "./types";

export const ROLE_LABELS: Record<UserRole, string> = {
  customer: "客户",
  agent: "售后坐席",
  admin: "租户管理员",
  platform_admin: "平台管理员",
};

export const TENANT_ROLE_LABELS: Record<TenantRole, string> = {
  customer: "客户",
  agent: "售后坐席",
  admin: "租户管理员",
};

/** 所有角色的默认首页与登录落地页统一为问答工作台。 */
export function defaultRouteForRole(_role: UserRole): string {
  return "/workspace";
}

/**
 * 计算登录、注册或激活后的落地页：
 * 每次登录后始终进入问答页，不按 from 回跳。
 */
export function resolveLandingPath(_role: UserRole, _nextPath?: string | null): string {
  return "/workspace";
}
