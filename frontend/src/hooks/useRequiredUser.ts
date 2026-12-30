import type { UserInfo } from "@/api/types";
import { useAuthStore } from "@/stores/authStore";

/** 受保护页面内使用：RequireAuth 已确保当前用户存在。 */
export function useRequiredUser(): UserInfo {
  const user = useAuthStore((state) => state.user);
  if (!user) {
    throw new Error("useRequiredUser 只能在已登录的受保护路由中使用");
  }
  return user;
}
