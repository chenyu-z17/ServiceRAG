import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { resolveLandingPath } from "@/api/demoAccounts";
import type { AuthData } from "@/api/types";
import { useAuthStore } from "@/stores/authStore";

/** 登录 / 注册 / 激活成功后的统一会话写入和跳转逻辑。 */
export function useCompleteAuth() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const setSession = useAuthStore((state) => state.setSession);

  return useCallback(
    (auth: AuthData, nextPath?: string | null) => {
      setSession(auth);
      queryClient.setQueryData(["auth", "me"], auth.user);
      // 只有当前角色可访问的 from 路径才回跳，否则回到角色默认首页
      navigate(resolveLandingPath(auth.user.role, nextPath), { replace: true });
    },
    [navigate, queryClient, setSession],
  );
}
