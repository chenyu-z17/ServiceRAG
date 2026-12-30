import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ExternalLink, RefreshCw } from "lucide-react";
import { documentsApi } from "@/api/documents";
import { getErrorMessage } from "@/api/errors";
import type {
  DocumentDetailResponse,
  TriggerIngestResponse,
} from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import {
  DocumentStatusBadge,
  SourceBadge,
} from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { ErrorState, LoadingState } from "@/components/ui/StateViews";
import { ROLE_LABELS, TENANT_ROLE_LABELS } from "@/api/demoAccounts";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { editionLabel } from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";
import { toast } from "@/stores/toastStore";

function MetaRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-line py-2 last:border-b-0 sm:flex-row sm:items-start sm:gap-4">
      <dt className="w-28 shrink-0 text-[11px] text-ink-muted">{label}</dt>
      <dd className="min-w-0 flex-1 break-words text-xs text-ink-2">{children}</dd>
    </div>
  );
}

function DetailBody({ data }: { data: DocumentDetailResponse }) {
  const { document } = data;
  return (
    <div className="space-y-4 pb-1">
      <div className="grid grid-cols-3 gap-2">
        <div className="rounded-[13px] border border-line bg-[#fbfbf9] px-3 py-2.5">
          <p className="text-[10.5px] text-ink-muted">父块</p>
          <p className="mt-0.5 font-mono text-[17px] font-semibold leading-6 text-ink">{data.parent_count}</p>
        </div>
        <div className="rounded-[13px] border border-line bg-[#fbfbf9] px-3 py-2.5">
          <p className="text-[10.5px] text-ink-muted">子块</p>
          <p className="mt-0.5 font-mono text-[17px] font-semibold leading-6 text-ink">
            {data.child_count}
          </p>
        </div>
        <div className="rounded-[13px] border border-line bg-[#fbfbf9] px-3 py-2.5">
          <p className="text-[10.5px] text-ink-muted">图片</p>
          <p className="mt-0.5 font-mono text-[17px] font-semibold leading-6 text-ink">{data.image_count}</p>
        </div>
      </div>

      <section className="rounded-[16px] border border-line bg-[#fbfbf9] px-4 py-1.5">
        <h3 className="border-b border-line py-2.5 text-xs font-semibold text-ink">文档元数据</h3>
        <dl>
          <MetaRow label="文档标识">
            <span className="font-mono text-[11.5px] text-ink">{document.doc_id}</span>
          </MetaRow>
          <MetaRow label="来源类型">
            <SourceBadge type={document.source_type} />
          </MetaRow>
          <MetaRow label="产品版本">
            <span className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10.5px] text-ink-muted">
              {editionLabel(document.edition)}
            </span>
          </MetaRow>
          <MetaRow label="主题">{document.topic || "—"}</MetaRow>
          <MetaRow label="租户范围">
            <span className="font-mono text-[11.5px]">{document.tenant_scope}</span>
          </MetaRow>
          <MetaRow label="ACL 角色">
            <span className="flex flex-wrap gap-1">
              {document.acl_groups.length > 0
                ? document.acl_groups.map((role) => (
                    <span
                      key={role}
                      className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10.5px] text-ink-2"
                    >
                      {TENANT_ROLE_LABELS[role] ?? ROLE_LABELS[role] ?? role}
                      <span className="ml-1 font-mono text-[9.5px] text-ink-subtle">{role}</span>
                    </span>
                  ))
                : "—"}
            </span>
          </MetaRow>
          <MetaRow label="状态">
            <DocumentStatusBadge status={document.status} />
          </MetaRow>
          <MetaRow label="原文链接">
            {document.source_url ? (
              <a
                href={document.source_url}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-1 break-all text-[11.5px] font-medium text-ink-2 underline decoration-line-strong underline-offset-4 hover:text-ink hover:decoration-ink"
              >
                {document.source_url}
                <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
              </a>
            ) : (
              "—"
            )}
          </MetaRow>
          <MetaRow label="创建 / 更新时间">
            <span className="text-[11.5px] text-ink-muted">
              {formatDateTime(document.created_at)} · {formatDateTime(document.updated_at)}
            </span>
          </MetaRow>
        </dl>
      </section>
    </div>
  );
}

export function DocumentDetailModal({
  docId,
  isOpen,
  canManage,
  onClose,
  onTriggered,
}: {
  docId: string | null;
  isOpen: boolean;
  canManage: boolean;
  onClose: () => void;
  onTriggered: (result: TriggerIngestResponse) => void;
}) {
  const currentUser = useRequiredUser();
  const [force, setForce] = useState(true);

  const detailQuery = useQuery({
    queryKey: ["documents", "detail", docId],
    queryFn: ({ signal }) => documentsApi.detail(docId as string, signal),
    enabled: isOpen && Boolean(docId),
    retry: false,
  });

  const triggerMutation = useMutation<TriggerIngestResponse, Error, { docId: string; force: boolean }>({
    mutationFn: ({ docId: targetId, force: nextForce }) =>
      documentsApi.triggerIngest({ doc_ids: [targetId], force: nextForce }),
    onSuccess: (result) => {
      toast.success(
        result.failed > 0
          ? `重新入库完成，其中 ${result.failed} 篇失败`
          : result.skipped > 0 && result.indexed === 0
            ? "内容未变化，已跳过重建"
            : "重新入库完成",
      );
      onTriggered(result);
    },
  });

  useEffect(() => {
    if (isOpen) {
      setForce(true);
      triggerMutation.reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, docId]);

  const detail = detailQuery.data;
  const document = detail?.document;
  const canReingest = Boolean(
    document &&
      canManage &&
      (currentUser.role === "platform_admin"
        ? document.source_type === "product_doc" && document.tenant_scope === "*"
        : currentUser.role === "admin" &&
          document.tenant_scope === currentUser.tenant_id &&
          document.source_type !== "product_doc"),
  );
  const isArchived = document?.status === "archived";

  return (
    <AppModal
      isOpen={isOpen}
      onClose={() => {
        if (triggerMutation.isPending) return;
        onClose();
      }}
      title={document?.title ?? "文档详情"}
      description={
        document ? (
          <span className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-[11px] text-ink-muted">{document.doc_id}</span>
            <SourceBadge type={document.source_type} />
            <span className="rounded-full border border-line bg-panel px-2 py-0.5 text-[10px] text-ink-muted">
              {editionLabel(document.edition)}
            </span>
          </span>
        ) : (
          docId ?? undefined
        )
      }
      size="3xl"
      footer={
        <>
          <Button
            variant="secondary"
            size="sm"
            disabled={triggerMutation.isPending}
            onClick={onClose}
          >
            关闭
          </Button>
          {canReingest && docId ? (
            <Button
              variant="primary"
              size="sm"
              disabled={isArchived}
              title={isArchived ? "已归档文档需先恢复后再重新入库" : undefined}
              loading={triggerMutation.isPending}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
              onClick={() => triggerMutation.mutate({ docId, force })}
            >
              {triggerMutation.isPending ? "重建中…" : "重新入库"}
            </Button>
          ) : null}
        </>
      }
    >
      {detailQuery.isLoading ? <LoadingState label="正在加载文档详情…" /> : null}

      {detailQuery.isError ? (
        <ErrorState
          title="文档详情加载失败"
          message={getErrorMessage(detailQuery.error)}
          onRetry={() => void detailQuery.refetch()}
        />
      ) : null}

      {detail && !detailQuery.isLoading && !detailQuery.isError ? (
        <div className="space-y-4">
          <DetailBody data={detail} />

          {canReingest && docId ? (
            <section className="rounded-[16px] border border-line-strong bg-soft/70 p-3.5">
              {isArchived ? (
                <Notice tone="info" compact className="mb-2.5">
                  文档当前已归档，不参与检索与问答。请先在文档列表中恢复，再执行重新入库。
                </Notice>
              ) : null}
              <p className="text-[11.5px] leading-5 text-ink-2">
                重新入库会按最新内容重新切分并向量化。开启 force 时，即使内容哈希未变化也强制重建。
              </p>
              <label className="mt-2.5 inline-flex cursor-pointer items-center gap-2 text-[11.5px] text-ink-2">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[#62625b]"
                  checked={force}
                  disabled={triggerMutation.isPending || isArchived}
                  onChange={(event) => setForce(event.target.checked)}
                />
                force · 强制覆盖已有切分与向量
              </label>
              {triggerMutation.isError ? (
                <Notice tone="error" compact className="mt-2.5">
                  {getErrorMessage(triggerMutation.error)}
                </Notice>
              ) : null}
            </section>
          ) : (
            <Notice tone="info" compact>
              {document && currentUser.role === "platform_admin"
                ? "平台管理员仅可重新入库全局产品文档 product_doc；租户私有文档仅支持应急归档与恢复。"
                : document && canManage
                  ? "平台产品文档由平台管理员维护，租户管理员只能查看。"
                  : "当前角色对知识库为只读权限，仅管理员可以重新入库。"}
            </Notice>
          )}
        </div>
      ) : null}
    </AppModal>
  );
}
