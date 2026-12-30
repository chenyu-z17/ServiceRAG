import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/utils";

type NoticeTone = "error" | "info" | "success" | "warning";

const ICONS = {
  error: AlertCircle,
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
} as const;

export function Notice({
  tone = "info",
  title,
  children,
  action,
  className,
  compact = false,
}: {
  tone?: NoticeTone;
  title?: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
  compact?: boolean;
}) {
  const Icon = ICONS[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-2.5 rounded-[14px] border border-line-strong bg-soft text-ink-2",
        compact ? "px-3 py-2 text-[11.5px]" : "px-3.5 py-3 text-xs",
        className,
      )}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-ink" aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-0.5">
        {title ? <p className="font-semibold text-ink">{title}</p> : null}
        {children ? <div className="leading-5">{children}</div> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
