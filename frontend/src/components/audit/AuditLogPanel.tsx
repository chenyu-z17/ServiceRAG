import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { History, RefreshCw } from "lucide-react";
import { ROLE_LABELS } from "@/api/demoAccounts";
import { auditApi } from "@/api/audit";
import { getErrorMessage } from "@/api/errors";
import type { AuditAction, AuditLogItem, UserRole } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Pager } from "@/components/ui/Pager";
import { SelectField } from "@/components/ui/SelectField";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/StateViews";
import {
  AUDIT_ACTION_LABELS,
  AUDIT_ACTION_OPTIONS,
  MEMBER_STATUS_LABELS,
  TENANT_STATUS_LABELS,
  editionLabel,
} from "@/lib/labels";
import { cn, formatDateTime } from "@/lib/utils";

const AUDIT_PAGE_SIZE = 10;

function labelOf(map: object, value: unknown): string {
  if (typeof value !== "string" || !value) return "—";
  return (map as Record<string, string>)[value] ?? value;
}

function formatAuditDetails(item: AuditLogItem): string[] {
  const details = item.details ?? {};
  const parts: string[] = [];
  const pushTransition = (
    label: string,
    fromKey: string,
    toKey: string,
    map: object,
  ) => {
    const from = details[fromKey];
    const to = details[toKey];
    if (from === undefined && to === undefined) return;
    parts.push(`${label}：${labelOf(map, from)} → ${labelOf(map, to)}`);
  };

  // 1. 按事件类型把后端 details 转成可读的中文变更说明
  switch (item.action) {
    case "tenant.created":
      if (typeof details.display_name === "string") {
        parts.push(`租户名称：${details.display_name}`);
      }
      if (Array.isArray(details.editions)) {
        parts.push(`版本：${details.editions.map((value) => editionLabel(String(value))).join(" + ")}`);
      }
      if (typeof details.admin_username === "string") {
        parts.push(`初始管理员：@${details.admin_username}`);
      }
      break;
    case "tenant.status_updated":
      pushTransition("状态", "from_status", "to_status", TENANT_STATUS_LABELS);
      break;
    case "member.created":
      if (typeof details.username === "string") {
        parts.push(`成员：@${details.username}`);
      }
      if (typeof details.role === "string") {
        parts.push(`角色：${labelOf(ROLE_LABELS, details.role)}`);
      }
      break;
    case "member.updated":
      if (details.role_from !== details.role_to) {
        pushTransition("角色", "role_from", "role_to", ROLE_LABELS);
      }
      if (details.status_from !== details.status_to) {
        pushTransition("状态", "status_from", "status_to", MEMBER_STATUS_LABELS);
      }
      break;
    case "member.activation_resent":
      if (typeof details.expires_at === "string") {
        parts.push(`新令牌有效期至：${formatDateTime(details.expires_at)}`);
      }
      break;
    case "member.activated":
      if (typeof details.role === "string") {
        parts.push(`角色：${labelOf(ROLE_LABELS, details.role)}`);
      }
      pushTransition("状态", "from_status", "to_status", MEMBER_STATUS_LABELS);
      break;
  }

  // 2. 兼容未来新增事件或字段，避免页面出现空白
  if (parts.length === 0) {
    const entries = Object.entries(details).filter(
      ([, value]) => value !== null && value !== undefined && value !== "",
    );
    if (entries.length === 0) return ["—"];
    return entries.map(([key, value]) => {
      const text = Array.isArray(value) ? value.join(" + ") : String(value);
      return `${key}：${text}`;
    });
  }
  return parts;
}

export function AuditLogPanel({ className }: { className?: string }) {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState<AuditAction | "">("");

  const auditQuery = useQuery({
    queryKey: ["audit", "logs", { page, action }],
    queryFn: ({ signal }) =>
      auditApi.list(
        {
          page,
          page_size: AUDIT_PAGE_SIZE,
          action: action || undefined,
        },
        signal,
      ),
    placeholderData: keepPreviousData,
    retry: false,
  });

  const data = auditQuery.data;
  const items = data?.items ?? [];

  return (
    <section className={cn("surface-card p-4 sm:p-5", className)} aria-label="审计日志">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-soft px-2.5 py-1 text-[11px] text-ink-muted">
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            共 <span className="font-mono font-semibold text-ink">{data?.total ?? 0}</span> 条
          </span>
        </div>

        <div className="flex items-center gap-2">
          <SelectField
            options={AUDIT_ACTION_OPTIONS}
            value={action}
            aria-label="按事件类型筛选审计日志"
            wrapperClassName="w-[220px]"
            selectClassName="h-9 rounded-[11px] text-xs"
            onChange={(event) => {
              setAction(event.target.value as AuditAction | "");
              setPage(1);
            }}
          />
          <button
            type="button"
            onClick={() => void auditQuery.refetch()}
            disabled={auditQuery.isFetching}
            title="刷新审计日志"
            className="inline-flex h-9 items-center gap-1 rounded-[11px] border border-line-strong bg-panel px-2.5 text-[11px] text-ink-muted transition-colors hover:border-selected-focus hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw
              className={cn("h-3 w-3", auditQuery.isFetching && "animate-spin")}
              aria-hidden="true"
            />
            刷新
          </button>
        </div>
      </div>

      {auditQuery.isLoading ? (
        <LoadingState label="正在加载审计日志…" className="py-8" />
      ) : auditQuery.isError ? (
        <ErrorState
          title="审计日志加载失败"
          message={getErrorMessage(auditQuery.error)}
          onRetry={() => void auditQuery.refetch()}
          className="mt-4"
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<History />}
          title={action ? "没有符合筛选条件的审计记录" : "暂无审计记录"}
          description={
            action
              ? "可以切换事件类型或刷新后重试。"
              : "租户开通、启停或成员创建、调整、激活后，会自动在此生成记录。"
          }
          className="mt-4"
        />
      ) : (
        <div className="mt-4 overflow-hidden rounded-[16px] border border-line">
          <div className="overflow-x-auto">
            <table className="data-table min-w-[920px]">
              <thead className="bg-[#fbfbf9]">
                <tr>
                  <th className="pl-5">时间</th>
                  <th>事件</th>
                  <th>操作人</th>
                  <th>对象</th>
                  <th className="pr-5">变更明细</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="whitespace-nowrap pl-5 font-mono text-[10.5px] text-ink-muted">
                      {formatDateTime(item.created_at)}
                    </td>
                    <td>
                      <div className="flex flex-col items-start gap-1">
                        <Badge tone={item.action.startsWith("tenant.") ? "strong" : "soft"}>
                          {AUDIT_ACTION_LABELS[item.action]}
                        </Badge>
                        <span className="font-mono text-[9.5px] text-ink-subtle">{item.action}</span>
                      </div>
                    </td>
                    <td>
                      <p className="text-[11.5px] font-medium text-ink-2">@{item.actor_username}</p>
                      <p className="mt-0.5 text-[10px] text-ink-muted">
                        {ROLE_LABELS[item.actor_role as UserRole] ?? item.actor_role}
                      </p>
                    </td>
                    <td>
                      <p className="text-[11.5px] text-ink-2">
                        {item.target_type === "tenant" ? "租户" : "成员"}{" "}
                        <span className="font-mono">{item.target_id}</span>
                      </p>
                      <p className="mt-0.5 font-mono text-[10px] text-ink-subtle">
                        tenant · {item.tenant_id}
                      </p>
                    </td>
                    <td className="max-w-[360px] pr-5">
                      <ul className="space-y-0.5 text-[11px] leading-5 text-ink-muted">
                        {formatAuditDetails(item).map((part, index) => (
                          <li key={`${item.id}-${index}`}>{part}</li>
                        ))}
                      </ul>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-line bg-[#fbfbf9] px-4 py-3">
            <Pager
              page={data?.page ?? page}
              pageSize={data?.page_size ?? AUDIT_PAGE_SIZE}
              total={data?.total ?? 0}
              onChange={setPage}
              itemLabel="条"
            />
          </div>
        </div>
      )}

      <p className="mt-3 text-[10.5px] leading-5 text-ink-subtle">
        审计日志只追加、不修改，不包含密码、密码哈希、激活令牌或其它敏感字段；平台管理员可查看全部租户，租户管理员仅能查看本租户记录。
      </p>
    </section>
  );
}
