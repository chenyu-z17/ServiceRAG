import type { ReactNode } from "react";
import type {
  DocumentStatus,
  IngestResultStatus,
  MemberStatus,
  SourceType,
  TenantAdminActivationStatus,
  TenantStatus,
} from "@/api/types";
import {
  DOCUMENT_STATUS_LABELS,
  INGEST_RESULT_STATUS_LABELS,
  MEMBER_STATUS_LABELS,
  SOURCE_TYPE_LABELS,
  TENANT_ADMIN_ACTIVATION_STATUS_LABELS,
  TENANT_STATUS_LABELS,
} from "@/lib/labels";
import { cn } from "@/lib/utils";

export type BadgeTone = "outline" | "soft" | "strong" | "solid";

const TONE_CLASS: Record<BadgeTone, string> = {
  outline: "border-line-strong bg-panel text-ink-muted",
  soft: "border-line bg-soft text-ink-2",
  strong: "border-line-strong bg-strong text-ink-2",
  solid: "border-selected bg-selected text-white",
};

export function Badge({
  children,
  tone = "outline",
  title,
  className,
}: {
  children: ReactNode;
  tone?: BadgeTone;
  title?: string;
  className?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] leading-[1.5]",
        TONE_CLASS[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

const SOURCE_TONE: Record<SourceType, BadgeTone> = {
  product_doc: "outline",
  sop: "strong",
  ticket: "soft",
};

export function SourceBadge({ type, showLabel = true }: { type: SourceType | string; showLabel?: boolean }) {
  const known = type === "product_doc" || type === "sop" || type === "ticket";
  return (
    <Badge tone={known ? SOURCE_TONE[type] : "outline"} title={type}>
      {showLabel && known ? SOURCE_TYPE_LABELS[type] : type}
    </Badge>
  );
}

export function StatusDot({ filled = true }: { filled?: boolean }) {
  return (
    <span
      className={cn(
        "h-1.5 w-1.5 shrink-0 rounded-full",
        filled ? "bg-ink" : "border border-ink-muted",
      )}
      aria-hidden="true"
    />
  );
}

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  const filled = status === "active";
  const dotted = status === "indexing";
  return (
    <Badge tone={status === "archived" ? "soft" : "outline"}>
      <span
        className={cn(
          "h-1.5 w-1.5 shrink-0 rounded-full",
          filled && "bg-ink",
          dotted && "animate-pulse border border-ink",
          status === "failed" && "bg-ink-2",
          status === "archived" && "bg-ink-subtle",
        )}
        aria-hidden="true"
      />
      {DOCUMENT_STATUS_LABELS[status]}
    </Badge>
  );
}

export function IngestResultBadge({ status }: { status: IngestResultStatus }) {
  return <Badge tone={status === "indexed" ? "strong" : "outline"}>{INGEST_RESULT_STATUS_LABELS[status]}</Badge>;
}

export function MemberStatusBadge({ status }: { status: MemberStatus }) {
  const dotClass =
    status === "active"
      ? "bg-ink"
      : status === "disabled"
        ? "bg-ink-subtle"
        : "border border-ink bg-panel";
  return (
    <Badge tone={status === "pending_activation" ? "soft" : "outline"}>
      <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", dotClass)} aria-hidden="true" />
      {MEMBER_STATUS_LABELS[status]}
    </Badge>
  );
}

export function TenantStatusBadge({ status }: { status: TenantStatus }) {
  return (
    <Badge tone={status === "disabled" ? "soft" : "outline"}>
      <span
        className={cn(
          "h-1.5 w-1.5 shrink-0 rounded-full",
          status === "active" ? "bg-ink" : "bg-ink-subtle",
        )}
        aria-hidden="true"
      />
      {TENANT_STATUS_LABELS[status]}
    </Badge>
  );
}

export function TenantAdminActivationStatusBadge({
  status,
}: {
  status: TenantAdminActivationStatus;
}) {
  const dotClass =
    status === "active"
      ? "bg-ink"
      : status === "pending_activation"
        ? "border border-ink bg-panel"
        : "bg-ink-subtle";
  return (
    <Badge tone={status === "pending_activation" ? "soft" : "outline"}>
      <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", dotClass)} aria-hidden="true" />
      {TENANT_ADMIN_ACTIVATION_STATUS_LABELS[status]}
    </Badge>
  );
}
