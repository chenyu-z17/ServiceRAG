import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { Notice } from "./Notice";
import { Button } from "./Button";
import { cn } from "@/lib/utils";

export function LoadingState({ label = "加载中…", className }: { label?: string; className?: string }) {
  return (
    <div
      role="status"
      className={cn("flex flex-col items-center justify-center gap-3 py-12 text-ink-muted", className)}
    >
      <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
      <p className="text-xs">{label}</p>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("animate-pulse rounded-[10px] bg-strong/75", className)} />;
}

export function ErrorState({
  title = "加载失败",
  message,
  onRetry,
  retryLabel = "重新加载",
  className,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
}) {
  return (
    <Notice
      tone="error"
      title={title}
      className={className}
      action={
        onRetry ? (
          <Button size="sm" variant="secondary" onClick={onRetry}>
            {retryLabel}
          </Button>
        ) : undefined
      }
    >
      {message}
    </Notice>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-2.5 rounded-[18px] border border-dashed border-line-strong bg-mist px-5 py-12 text-center",
        className,
      )}
    >
      {icon ? (
        <span className="grid h-11 w-11 place-items-center rounded-[14px] border border-line bg-panel text-ink-muted [&>svg]:h-5 [&>svg]:w-5">
          {icon}
        </span>
      ) : null}
      <p className="text-sm font-semibold text-ink">{title}</p>
      {description ? (
        <div className="max-w-[44ch] text-xs leading-6 text-ink-muted">{description}</div>
      ) : null}
      {action ? <div className="mt-1.5">{action}</div> : null}
    </div>
  );
}
