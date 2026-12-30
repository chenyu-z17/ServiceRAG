import { useState } from "react";
import type { FormEvent } from "react";
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  Library,
  RotateCcw,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { TENANT_ROLE_LABELS } from "@/api/demoAccounts";
import { documentsApi } from "@/api/documents";
import { getErrorMessage } from "@/api/errors";
import type {
  DocumentStatus,
  DocumentSummary,
  SourceType,
  TriggerIngestResponse,
  UploadDocumentResult,
} from "@/api/types";
import { DocumentDetailModal } from "@/components/knowledge/DocumentDetailModal";
import { IngestResultDialog } from "@/components/knowledge/IngestResultDialog";
import { UploadDocumentModal } from "@/components/knowledge/UploadDocumentModal";
import { AppModal } from "@/components/ui/AppModal";
import {
  DocumentStatusBadge,
  SourceBadge,
} from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { PageContainer, PageHeader } from "@/components/ui/PageLayout";
import { Pager } from "@/components/ui/Pager";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { SelectField } from "@/components/ui/SelectField";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/StateViews";
import { TextField } from "@/components/ui/TextField";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import {
  DOCUMENT_STATUS_LABELS,
  SOURCE_TYPE_OPTIONS,
  editionLabel,
} from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";
import { toast } from "@/stores/toastStore";

const PAGE_SIZE = 10;

type DocumentActionType = "archive" | "restore" | "delete";

interface DocumentActionTarget {
  type: DocumentActionType;
  doc: DocumentSummary;
}

const ACTION_COPY: Record<
  DocumentActionType,
  { title: string; confirmLabel: string; body: string }
> = {
  archive: {
    title: "归档文档",
    confirmLabel: "确认归档",
    body: "归档后文档不再参与检索与问答引用，文档元数据与父块保留，可随时恢复。",
  },
  restore: {
    title: "恢复文档",
    confirmLabel: "确认恢复",
    body: "恢复后文档重新参与检索与问答。若文档内容有变化，可恢复后再执行重新入库。",
  },
  delete: {
    title: "删除文档",
    confirmLabel: "确认删除",
    body: "删除后文档元数据、父子块与向量索引将一并移除，无法恢复。",
  },
};

const STATUS_OPTIONS = [
  { value: "", label: "全部状态" },
  ...(Object.keys(DOCUMENT_STATUS_LABELS) as DocumentStatus[]).map((value) => ({
    value,
    label: DOCUMENT_STATUS_LABELS[value],
  })),
];

const SOURCE_TYPE_FILTER_OPTIONS = [
  { value: "", label: "全部类型" },
  ...SOURCE_TYPE_OPTIONS,
];

export function KnowledgePage() {
  const user = useRequiredUser();
  const queryClient = useQueryClient();
  const canManage = user.role === "admin" || user.role === "platform_admin";

  const [page, setPage] = useState(1);
  const [sourceType, setSourceType] = useState<SourceType | "">("");
  const [status, setStatus] = useState<DocumentStatus | "">("");
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");

  const [uploadOpen, setUploadOpen] = useState(false);
  const [detailDocId, setDetailDocId] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<UploadDocumentResult | null>(null);
  const [triggerResult, setTriggerResult] = useState<TriggerIngestResponse | null>(null);
  const [resultOpen, setResultOpen] = useState(false);
  const [actionTarget, setActionTarget] = useState<DocumentActionTarget | null>(null);

  const listQuery = useQuery({
    queryKey: ["documents", "list", { page, pageSize: PAGE_SIZE, sourceType, status, q }],
    queryFn: ({ signal }) =>
      documentsApi.list(
        {
          page,
          page_size: PAGE_SIZE,
          source_type: sourceType || undefined,
          status: status || undefined,
          q: q || undefined,
        },
        signal,
      ),
    placeholderData: keepPreviousData,
    retry: false,
  });

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setQ(qInput.trim());
  }

  function handleReset() {
    setSourceType("");
    setStatus("");
    setQInput("");
    setQ("");
    setPage(1);
  }

  function handleUploaded(result: UploadDocumentResult) {
    setUploadOpen(false);
    setUploadResult(result);
    setTriggerResult(null);
    setResultOpen(true);
    setPage(1);
    void queryClient.invalidateQueries({ queryKey: ["documents"] });
  }

  function handleTriggered(result: TriggerIngestResponse) {
    setDetailDocId(null);
    setUploadResult(null);
    setTriggerResult(result);
    setResultOpen(true);
    void queryClient.invalidateQueries({ queryKey: ["documents"] });
  }

  const data = listQuery.data;
  const items = data?.items ?? [];
  const hasActiveFilter = Boolean(sourceType || status || q);

  // 平台管理员对租户私有文档只保留应急归档/恢复；内容管理仅限 product_doc。
  function canChangeDocumentStatus(doc: DocumentSummary): boolean {
    if (user.role === "platform_admin") return true;
    return user.role === "admin" && doc.tenant_scope === user.tenant_id;
  }

  function canManageDocumentContent(doc: DocumentSummary): boolean {
    if (user.role === "platform_admin") {
      return doc.source_type === "product_doc" && doc.tenant_scope === "*";
    }
    return (
      user.role === "admin" &&
      doc.tenant_scope === user.tenant_id &&
      doc.source_type !== "product_doc"
    );
  }

  const statusMutation = useMutation<
    DocumentSummary,
    Error,
    { docId: string; status: "active" | "archived" }
  >({
    mutationFn: ({ docId, status: nextStatus }) =>
      documentsApi.updateStatus(docId, { status: nextStatus }),
    onSuccess: (updated) => {
      toast.success(updated.status === "archived" ? "文档已归档" : "文档已恢复");
      setActionTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (error) => {
      toast.error(`操作失败：${getErrorMessage(error)}`);
    },
  });

  const deleteMutation = useMutation<null, Error, string>({
    mutationFn: (docId) => documentsApi.remove(docId),
    onSuccess: (_result, docId) => {
      toast.success("文档已删除");
      if (detailDocId === docId) setDetailDocId(null);
      if (items.length === 1 && page > 1) setPage(page - 1);
      setActionTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (error) => {
      toast.error(`删除失败：${getErrorMessage(error)}`);
    },
  });

  const actionPending = statusMutation.isPending || deleteMutation.isPending;

  function handleConfirmAction() {
    if (!actionTarget || actionPending) return;
    if (actionTarget.type === "delete") {
      deleteMutation.mutate(actionTarget.doc.doc_id);
      return;
    }
    statusMutation.mutate({
      docId: actionTarget.doc.doc_id,
      status: actionTarget.type === "archive" ? "archived" : "active",
    });
  }

  function handleCloseAction() {
    if (actionPending) return;
    setActionTarget(null);
  }

  const actionCopy = actionTarget ? ACTION_COPY[actionTarget.type] : null;

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="知识库"
          description={
            user.role === "platform_admin"
              ? "浏览全部文档并维护平台产品文档 product_doc；对租户私有文档仅支持应急归档与恢复。"
              : canManage
                ? "浏览当前账号可见的文档，上传并管理本租户 SOP / 历史工单，支持归档、恢复、删除与重新入库。"
                : "以只读方式浏览当前账号可访问的文档与入库状态。上传、归档、删除与重新入库仅管理员可操作。"
          }
          actions={
            <>
              <ScopeChip user={user} />
              {canManage ? (
                <Button
                  variant="primary"
                  size="md"
                  onClick={() => setUploadOpen(true)}
                  leftIcon={<Upload className="h-4 w-4" aria-hidden="true" />}
                >
                  上传文档
                </Button>
              ) : null}
            </>
          }
        />

        {!canManage ? (
          <Notice tone="info" compact className="mb-4">
            当前角色为只读：可以筛选和查看文档详情，但不能上传、归档、删除文档或重新入库。
          </Notice>
        ) : null}

        <form
          onSubmit={handleSearch}
          className="surface-card mb-4 p-4 sm:p-5"
          aria-label="文档筛选"
        >
          <div className="grid gap-3.5 lg:grid-cols-[minmax(0,1fr)_180px_170px_auto] lg:items-start">
            <TextField
              id="documents-search"
              label="搜索文档"
              placeholder="按标题或 doc_id 搜索（最长 100 字符）"
              maxLength={100}
              value={qInput}
              disabled={listQuery.isFetching && !listQuery.data}
              startIcon={<Search aria-hidden="true" />}
              onChange={(event) => setQInput(event.target.value)}
            />
            <SelectField
              id="documents-source-type"
              label="来源类型"
              options={SOURCE_TYPE_FILTER_OPTIONS}
              value={sourceType}
              onChange={(event) => {
                setSourceType(event.target.value as SourceType | "");
                setPage(1);
              }}
            />
            <SelectField
              id="documents-status"
              label="文档状态"
              options={STATUS_OPTIONS}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as DocumentStatus | "");
                setPage(1);
              }}
            />
            <div className="flex items-center gap-2 lg:pt-[22px]">
              <Button
                type="submit"
                variant="primary"
                size="md"
                className="h-11 flex-1 px-4 lg:flex-none"
                leftIcon={<Search className="h-4 w-4" aria-hidden="true" />}
              >
                搜索
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="md"
                className="h-11"
                disabled={!hasActiveFilter && !qInput}
                onClick={handleReset}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                重置
              </Button>
            </div>
          </div>
        </form>

        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 px-0.5">
          <p className="text-xs text-ink-muted">
            当前筛选共{" "}
            <span className="font-mono font-semibold text-ink">{data?.total ?? 0}</span> 篇文档
            {data && data.total > 0 ? (
              <span className="ml-1.5 text-ink-subtle">
                · 第 {data.page} / {Math.max(1, Math.ceil(data.total / data.page_size))} 页
              </span>
            ) : null}
          </p>
          {listQuery.isFetching && data ? (
            <span className="text-[10.5px] text-ink-subtle">正在刷新…</span>
          ) : null}
        </div>

        {listQuery.isLoading ? (
          <div className="surface-card">
            <LoadingState label="正在加载文档列表…" />
          </div>
        ) : null}

        {listQuery.isError ? (
          <ErrorState
            title="文档列表加载失败"
            message={getErrorMessage(listQuery.error)}
            onRetry={() => void listQuery.refetch()}
          />
        ) : null}

        {!listQuery.isLoading && !listQuery.isError && data ? (
          items.length === 0 ? (
            <EmptyState
              icon={<Library />}
              title={hasActiveFilter ? "没有符合筛选条件的文档" : "知识库还没有文档"}
              description={
                hasActiveFilter
                  ? "可以调整搜索关键词、来源类型或状态后重试。"
                  : canManage
                    ? "上传 Markdown 文档后，系统会自动切分并向量化写入知识库。"
                    : "当前租户尚无已入库文档，请联系租户管理员上传或重建文档。"
              }
              action={
                hasActiveFilter ? (
                  <Button variant="secondary" size="sm" onClick={handleReset}>
                    清空筛选
                  </Button>
                ) : canManage ? (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setUploadOpen(true)}
                    leftIcon={<Upload className="h-3.5 w-3.5" aria-hidden="true" />}
                  >
                    上传文档
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="surface-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="data-table min-w-[1120px]">
                  <thead className="bg-[#fbfbf9]">
                    <tr>
                      <th className="pl-5">文档</th>
                      <th>类型</th>
                      <th>版本</th>
                      <th>租户范围</th>
                      <th>ACL 角色</th>
                      <th>状态</th>
                      <th>更新时间</th>
                      <th className="pr-5 text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((doc: DocumentSummary) => (
                      <tr key={doc.doc_id}>
                        <td className="max-w-[300px] pl-5">
                          <button
                            type="button"
                            onClick={() => setDetailDocId(doc.doc_id)}
                            title={doc.title}
                            className="block max-w-full truncate text-left text-[12.5px] font-semibold text-ink underline-offset-4 transition-colors hover:underline"
                          >
                            {doc.title}
                          </button>
                          <p className="mt-0.5 truncate font-mono text-[10px] text-ink-subtle" title={doc.doc_id}>
                            {doc.doc_id}
                          </p>
                        </td>
                        <td>
                          <SourceBadge type={doc.source_type} />
                        </td>
                        <td>
                          <span className="whitespace-nowrap rounded-full border border-line bg-[#fbfbf9] px-2 py-0.5 text-[10.5px] text-ink-muted">
                            {editionLabel(doc.edition)}
                          </span>
                        </td>
                        <td>
                          <span className="font-mono text-[11px]">{doc.tenant_scope}</span>
                        </td>
                        <td>
                          <div className="flex flex-wrap gap-1">
                            {doc.acl_groups.length > 0
                              ? doc.acl_groups.map((role) => (
                                  <span
                                    key={role}
                                    title={role}
                                    className="rounded-full border border-line bg-panel px-1.5 py-0.5 text-[10px] text-ink-2"
                                  >
                                    {TENANT_ROLE_LABELS[role] ?? role}
                                  </span>
                                ))
                              : "—"}
                          </div>
                        </td>
                        <td>
                          <DocumentStatusBadge status={doc.status} />
                        </td>
                        <td>
                          <span className="whitespace-nowrap font-mono text-[10.5px] text-ink-muted">
                            {formatDateTime(doc.updated_at)}
                          </span>
                        </td>
                        <td className="pr-5 text-right">
                          <div className="flex flex-wrap items-center justify-end gap-1.5">
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => setDetailDocId(doc.doc_id)}
                              className="h-8 rounded-[9px] px-2.5 text-[11px]"
                            >
                              查看详情
                            </Button>
                            {canChangeDocumentStatus(doc) ? (
                              doc.status === "archived" ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  disabled={actionPending}
                                  onClick={() => setActionTarget({ type: "restore", doc })}
                                  leftIcon={<ArchiveRestore className="h-3.5 w-3.5" aria-hidden="true" />}
                                  className="h-8 rounded-[9px] px-2.5 text-[11px]"
                                >
                                  恢复
                                </Button>
                              ) : (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  disabled={actionPending || doc.status === "indexing"}
                                  title={
                                    doc.status === "indexing" ? "文档正在入库，暂不能归档" : undefined
                                  }
                                  onClick={() => setActionTarget({ type: "archive", doc })}
                                  leftIcon={<Archive className="h-3.5 w-3.5" aria-hidden="true" />}
                                  className="h-8 rounded-[9px] px-2.5 text-[11px]"
                                >
                                  归档
                                </Button>
                              )
                            ) : null}
                            {canManageDocumentContent(doc) ? (
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={actionPending || doc.status === "indexing"}
                                title={
                                  doc.status === "indexing" ? "文档正在入库，暂不能删除" : undefined
                                }
                                onClick={() => setActionTarget({ type: "delete", doc })}
                                leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                                className="h-8 rounded-[9px] px-2.5 text-[11px]"
                              >
                                删除
                              </Button>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="border-t border-line bg-[#fbfbf9] px-5 py-3">
                <Pager
                  page={data.page}
                  pageSize={data.page_size}
                  total={data.total}
                  onChange={setPage}
                  itemLabel="篇"
                />
              </div>
            </div>
          )
        ) : null}

        <p className="mt-4 px-1 text-[10.5px] leading-5 text-ink-subtle">
          页面展示范围由后端按当前账号的租户、角色与产品版本过滤；切换筛选条件不会改变权限范围。租户管理员管理本租户 SOP / 工单，平台管理员维护全局产品文档，并对租户私有文档保留应急归档/恢复能力。
        </p>
      </PageContainer>

      {canManage ? (
        <UploadDocumentModal
          isOpen={uploadOpen}
          onClose={() => setUploadOpen(false)}
          onUploaded={handleUploaded}
        />
      ) : null}

      <DocumentDetailModal
        docId={detailDocId}
        isOpen={Boolean(detailDocId)}
        canManage={canManage}
        onClose={() => setDetailDocId(null)}
        onTriggered={handleTriggered}
      />

      <IngestResultDialog
        isOpen={resultOpen}
        onClose={() => setResultOpen(false)}
        uploadResult={uploadResult}
        triggerResult={triggerResult}
      />

      <AppModal
        isOpen={Boolean(actionTarget)}
        onClose={handleCloseAction}
        title={actionCopy?.title ?? "文档操作"}
        description={actionTarget?.doc.title}
        size="sm"
        isDismissable={!actionPending}
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              disabled={actionPending}
              onClick={handleCloseAction}
            >
              取消
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={actionPending}
              onClick={handleConfirmAction}
            >
              {actionPending ? "处理中…" : actionCopy?.confirmLabel}
            </Button>
          </>
        }
      >
        <p className="text-xs leading-6 text-ink-2">{actionCopy?.body}</p>
        {actionTarget ? (
          <p className="mt-2 break-all font-mono text-[10.5px] text-ink-subtle">
            {actionTarget.doc.doc_id}
          </p>
        ) : null}
      </AppModal>
    </div>
  );
}
