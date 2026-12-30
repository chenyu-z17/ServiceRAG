import { ShieldCheck } from "lucide-react";
import type { UserInfo } from "@/api/types";
import { ROLE_LABELS } from "@/api/demoAccounts";
import { cn } from "@/lib/utils";

export function scopeText(user: UserInfo): string {
  if (user.role === "platform_admin") {
    return `platform / ${ROLE_LABELS.platform_admin} / ${user.editions.join(" + ")}`;
  }
  return `${user.tenant_id} / ${ROLE_LABELS[user.role]} / ${user.editions.join(" + ")}`;
}

export function ScopeChip({ user, className }: { user: UserInfo; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-line bg-panel px-2.5 py-1 text-[11px] text-ink-2",
        className,
      )}
      title="权限范围由服务端根据登录用户解析"
    >
      <ShieldCheck className="h-3.5 w-3.5 text-ink" aria-hidden="true" />
      <span className="font-mono">{scopeText(user)}</span>
    </span>
  );
}
