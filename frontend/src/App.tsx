import { useEffect } from "react";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { authApi } from "@/api/auth";
import { defaultRouteForRole, resolveLandingPath } from "@/api/demoAccounts";
import type { UserRole } from "@/api/types";
import { AppShell } from "@/components/layout/AppShell";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { ActivatePage } from "@/pages/ActivatePage";
import { AuditLogsPage } from "@/pages/AuditLogsPage";
import { EvalPage } from "@/pages/EvalPage";
import { ForbiddenPage } from "@/pages/ForbiddenPage";
import { KnowledgePage } from "@/pages/KnowledgePage";
import { LoginPage } from "@/pages/LoginPage";
import { MembersPage } from "@/pages/MembersPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { PlatformTenantsPage } from "@/pages/PlatformTenantsPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { SearchPage } from "@/pages/SearchPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { WorkspacePage } from "@/pages/WorkspacePage";
import { useAuthStore } from "@/stores/authStore";

// 所有角色登录后都进入问答页，平台管理员同样可以访问问答工作台
const WORKSPACE_ROLES: UserRole[] = ["customer", "agent", "admin", "platform_admin"];
const STAFF_ROLES: UserRole[] = ["agent", "admin"];
const KNOWLEDGE_ROLES: UserRole[] = ["agent", "admin", "platform_admin"];

/** 应用启动时若已有本地令牌，调用 GET /api/v1/auth/me 刷新用户信息并校验会话。 */
function AuthBootstrap() {
  const token = useAuthStore((state) => state.accessToken);
  const setUser = useAuthStore((state) => state.setUser);

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: ({ signal }) => authApi.me(signal),
    enabled: Boolean(token),
    retry: false,
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    if (token && meQuery.data) setUser(meQuery.data);
  }, [token, meQuery.data, setUser]);

  return null;
}

function RequireAuth() {
  const accessToken = useAuthStore((state) => state.accessToken);
  const user = useAuthStore((state) => state.user);
  const location = useLocation();

  if (!accessToken || !user) {
    const from = `${location.pathname}${location.search}`;
    const target =
      from && from !== "/" ? `/login?from=${encodeURIComponent(from)}` : "/login";
    return <Navigate to={target} replace />;
  }
  return <Outlet />;
}

function GuestOnly() {
  const accessToken = useAuthStore((state) => state.accessToken);
  const user = useAuthStore((state) => state.user);
  const location = useLocation();
  if (accessToken && user) {
    // 登录页可能带有 ?from=...；已登录时同样按角色校验 from，无权限则回到角色默认首页
    const params = new URLSearchParams(location.search);
    return <Navigate to={resolveLandingPath(user.role, params.get("from"))} replace />;
  }
  return <Outlet />;
}

function HomeRedirect() {
  const user = useRequiredUser();
  return <Navigate to={defaultRouteForRole(user.role)} replace />;
}

/** 页面级角色守卫：无权限时跳转到 /forbidden，而不是渲染空页面。 */
function RoleRoute({ roles, children }: { roles: UserRole[]; children: ReactNode }) {
  const user = useRequiredUser();
  const location = useLocation();
  if (!roles.includes(user.role)) {
    return (
      <Navigate
        to="/forbidden"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }
  return <>{children}</>;
}

export function App() {
  return (
    <>
      <AuthBootstrap />
      <Routes>
        {/* 公开路由：已登录用户访问时回到自己的默认首页 */}
        <Route element={<GuestOnly />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/activate" element={<ActivatePage />} />
        </Route>

        {/* 受保护路由：未登录统一跳转 /login 并携带 from */}
        <Route element={<RequireAuth />}>
          <Route element={<AppShell />}>
            <Route path="/" element={<HomeRedirect />} />
            <Route
              path="/workspace"
              element={
                <RoleRoute roles={WORKSPACE_ROLES}>
                  <WorkspacePage />
                </RoleRoute>
              }
            />
            <Route
              path="/search"
              element={
                <RoleRoute roles={STAFF_ROLES}>
                  <SearchPage />
                </RoleRoute>
              }
            />
            <Route
              path="/knowledge"
              element={
                <RoleRoute roles={KNOWLEDGE_ROLES}>
                  <KnowledgePage />
                </RoleRoute>
              }
            />
            <Route
              path="/members"
              element={
                <RoleRoute roles={["admin"]}>
                  <MembersPage />
                </RoleRoute>
              }
            />
            <Route
              path="/eval"
              element={
                <RoleRoute roles={["platform_admin"]}>
                  <EvalPage />
                </RoleRoute>
              }
            />
            <Route
              path="/tenants"
              element={
                <RoleRoute roles={["platform_admin"]}>
                  <PlatformTenantsPage />
                </RoleRoute>
              }
            />
            <Route
              path="/audit-logs"
              element={
                <RoleRoute roles={["admin", "platform_admin"]}>
                  <AuditLogsPage />
                </RoleRoute>
              }
            />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/forbidden" element={<ForbiddenPage />} />
          </Route>
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </>
  );
}
