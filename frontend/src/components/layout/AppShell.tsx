import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  FlaskConical,
  History,
  Library,
  LogOut,
  MessageSquareText,
  Search,
  UsersRound,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { authApi } from "@/api/auth";
import { clearProtectedImageCache } from "@/api/images";
import { ROLE_LABELS, defaultRouteForRole } from "@/api/demoAccounts";
import type { UserRole } from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import { Button } from "@/components/ui/Button";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useChatStore } from "@/stores/chatStore";
import { toast } from "@/stores/toastStore";
import { UserAvatar } from "@/components/ui/UserAvatar";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  roles: UserRole[];
}

/**
 * 同一套布局按角色裁剪导航，不保留无权限的禁用菜单项。
 * 真正的权限校验仍在后端，前端只决定是否展示入口。
 */
const NAV_ITEMS: NavItem[] = [
  {
    to: "/workspace",
    label: "问答",
    icon: MessageSquareText,
    roles: ["customer", "agent", "admin", "platform_admin"],
  },
  { to: "/search", label: "检索", icon: Search, roles: ["agent", "admin"] },
  { to: "/knowledge", label: "知识库", icon: Library, roles: ["agent", "admin", "platform_admin"] },
  { to: "/members", label: "成员", icon: UsersRound, roles: ["admin"] },
  { to: "/eval", label: "评测", icon: FlaskConical, roles: ["platform_admin"] },
  { to: "/tenants", label: "租户", icon: Building2, roles: ["platform_admin"] },
  { to: "/audit-logs", label: "审计", icon: History, roles: ["admin", "platform_admin"] },
];

const RAIL_LINK_BASE =
  "group flex w-full flex-col items-center gap-1 rounded-[14px] border px-1 py-2 text-[10px] leading-none transition-colors";

export function AppShell() {
  const user = useRequiredUser();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const clearSession = useAuthStore((state) => state.clearSession);
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const visibleItems = NAV_ITEMS.filter((item) => item.roles.includes(user.role));
  const homePath = defaultRouteForRole(user.role);
  const displayName = user.display_name || user.username;

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      // 先通知服务端注销访问令牌；网络或令牌异常不阻塞本地退出
      await authApi.logout();
    } catch {
      // 令牌已失效或后端暂不可达时，本地清理仍需完成
    } finally {
      clearSession();
      clearProtectedImageCache();
      queryClient.clear();
      useChatStore.getState().clearAll();
      setLogoutOpen(false);
      setLoggingOut(false);
      toast.info("已退出登录");
      navigate("/login", { replace: true });
    }
  }

  return (
    <div className="flex h-dvh overflow-hidden bg-mist">
      <aside
        aria-label="主导航"
        className="flex w-[64px] shrink-0 flex-col items-center border-r border-line bg-canvas px-2 py-3 sm:w-[72px] sm:px-2.5"
      >
        <NavLink
          to={homePath}
          title="ServiceRAG"
          aria-label="ServiceRAG 首页"
          className="mb-3 block shrink-0 rounded-[11px] transition-transform hover:scale-[1.03] active:scale-[0.98]"
        >
          <img
            src="/logo-mark-mono.svg"
            alt=""
            width={36}
            height={36}
            className="h-9 w-9 rounded-[11px]"
          />
        </NavLink>

        <div className="mb-3 h-px w-7 bg-line" aria-hidden="true" />

        <nav className="flex w-full flex-1 flex-col gap-1.5 overflow-y-auto pb-2">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={item.label}
                className={({ isActive }) =>
                  cn(
                    RAIL_LINK_BASE,
                    isActive
                      ? "border-selected bg-selected font-semibold text-white shadow-[0_6px_16px_rgba(24,24,22,0.12)]"
                      : "border-transparent text-ink-muted hover:bg-soft hover:text-ink",
                  )
                }
              >
                <Icon className="h-[19px] w-[19px]" strokeWidth={1.8} aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="mt-2 flex w-full flex-col items-center gap-1.5 border-t border-line pt-2.5">
          <NavLink
            to="/settings"
            title={`${displayName} · ${ROLE_LABELS[user.role]} · 账号设置`}
            aria-label="账号设置"
            className={({ isActive }) =>
              cn(
                "flex w-full flex-col items-center gap-1 rounded-[14px] border px-1 py-1.5 text-[10px] leading-none transition-colors",
                isActive
                  ? "border-selected bg-selected text-white"
                  : "border-transparent text-ink-muted hover:bg-soft hover:text-ink",
              )
            }
          >
            <UserAvatar
              avatarUrl={user.avatar_url}
              name={displayName}
              className="h-8 w-8 text-xs"
            />
            <span>设置</span>
          </NavLink>
          <button
            type="button"
            title="退出登录"
            aria-label="退出登录"
            disabled={loggingOut}
            onClick={() => setLogoutOpen(true)}
            className={cn(
              RAIL_LINK_BASE,
              "border-transparent py-1.5 text-ink-muted hover:bg-soft hover:text-ink",
            )}
          >
            <LogOut className="h-[17px] w-[17px]" strokeWidth={1.8} aria-hidden="true" />
            <span>退出</span>
          </button>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <Outlet />
      </div>

      <AppModal
        isOpen={logoutOpen}
        onClose={() => setLogoutOpen(false)}
        title="退出登录"
        description={`当前账号：${displayName}（${user.tenant_id}）`}
        size="sm"
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              disabled={loggingOut}
              onClick={() => setLogoutOpen(false)}
            >
              取消
            </Button>
            <Button variant="primary" size="sm" loading={loggingOut} onClick={() => void handleLogout()}>
              退出登录
            </Button>
          </>
        }
      >
        <p className="text-xs leading-6 text-ink-2">
          退出后会通知服务端注销当前访问令牌，并清除本地登录凭据与接口缓存。服务端保存的对话记录仍会保留，下次登录后可继续查看。
        </p>
      </AppModal>
    </div>
  );
}
