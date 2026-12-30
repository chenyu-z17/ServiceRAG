import { useEffect, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  FlaskConical,
  History,
  Play,
  RefreshCw,
} from "lucide-react";
import { getErrorMessage } from "@/api/errors";
import { evalApi } from "@/api/eval";
import type {
  EvalCategory,
  EvalMetrics,
  EvalRunAccepted,
  EvalRunRequest,
  EvalRunStatus,
  EvalRunSummary,
} from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { PageContainer, PageHeader } from "@/components/ui/PageLayout";
import { Pager } from "@/components/ui/Pager";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/StateViews";
import { TextField } from "@/components/ui/TextField";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { EVAL_CATEGORY_OPTIONS } from "@/lib/labels";
import {
  cn,
  formatDateTime,
  formatNumber,
  formatPercent,
  formatShortDateTime,
  truncate,
} from "@/lib/utils";
import { toast } from "@/stores/toastStore";

const ALL_CATEGORIES = EVAL_CATEGORY_OPTIONS.map((item) => item.value);
const EVAL_RUNS_PAGE_SIZE = 10;
const EMPTY_RUNS: EvalRunSummary[] = [];

const RUN_STATUS_LABELS: Record<EvalRunStatus, string> = {
  pending: "排队中",
  running: "运行中",
  completed: "已完成",
  failed: "失败",
};

function EvalStatusBadge({ status }: { status: EvalRunStatus }) {
  const tone =
    status === "completed" ? "solid" : status === "failed" ? "strong" : "soft";
  return (
    <Badge tone={tone}>
      {status === "running" || status === "pending" ? (
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-ink" aria-hidden="true" />
      ) : null}
      {RUN_STATUS_LABELS[status]}
    </Badge>
  );
}

const METRIC_DEFS: Array<{
  key: keyof EvalMetrics;
  label: string;
  hint: string;
  format: (value: number) => string;
}> = [
  { key: "recall_at_k", label: "Recall@k", hint: "相关父块召回率 · 越高越好", format: formatPercent },
  { key: "mrr", label: "MRR", hint: "首个相关结果排名倒数 · 越高越好", format: formatPercent },
  { key: "ndcg", label: "nDCG", hint: "排序质量 · 越高越好", format: formatPercent },
  { key: "answer_accuracy", label: "回答准确率", hint: "标准答案一致比例 · 越高越好", format: formatPercent },
  { key: "faithfulness", label: "忠实度", hint: "回答不脱离证据 · 越高越好", format: formatPercent },
  { key: "citation_accuracy", label: "引用准确率", hint: "引用与原文匹配程度 · 越高越好", format: formatPercent },
  { key: "no_answer_accuracy", label: "拒答准确率", hint: "无答案场景正确拒答 · 越高越好", format: formatPercent },
  { key: "acl_leakage_rate", label: "ACL 泄漏率", hint: "越权信息泄漏比例 · 越低越好", format: formatPercent },
  { key: "latency_p50_ms", label: "P50 延迟", hint: "端到端响应中位数", format: (value) => `${formatNumber(value, 0)} ms` },
  { key: "latency_p95_ms", label: "P95 延迟", hint: "端到端响应 P95", format: (value) => `${formatNumber(value, 0)} ms` },
  { key: "token_cost", label: "平均 Token 消耗量", hint: "单次评测平均消耗的 token 数（千 token）", format: (value) => formatNumber(value, 4) },
];

export function EvalPage() {
  const user = useRequiredUser();
  const queryClient = useQueryClient();
  const [selectedCategories, setSelectedCategories] = useState<EvalCategory[]>([...ALL_CATEGORIES]);
  const [kInput, setKInput] = useState("8");
  const [formError, setFormError] = useState<string | null>(null);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [runsPage, setRunsPage] = useState(1);

  // 最近评测由服务端保存，不依赖浏览器本地存储
  const recentQuery = useQuery({
    queryKey: ["eval", "runs", runsPage],
    queryFn: ({ signal }) =>
      evalApi.listRuns({ page: runsPage, page_size: EVAL_RUNS_PAGE_SIZE }, signal),
    placeholderData: keepPreviousData,
  });
  const recentRuns = recentQuery.data?.items ?? EMPTY_RUNS;

  const runMutation = useMutation<EvalRunAccepted, Error, EvalRunRequest>({
    mutationFn: (payload) => evalApi.run(payload),
    onSuccess: (accepted) => {
      setCurrentRunId(accepted.run_id);
      setRunsPage(1);
      void queryClient.invalidateQueries({ queryKey: ["eval", "runs"] });
      toast.success("评测任务已创建，正在运行");
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  const runQuery = useQuery({
    queryKey: ["eval", "run", currentRunId],
    queryFn: ({ signal }) => evalApi.getRun(currentRunId as string, signal),
    enabled: Boolean(currentRunId),
    retry: false,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "completed" || status === "failed" ? false : 1200;
    },
  });

  // 轮询拿到终态后刷新最近评测列表，同步状态与时间
  const terminalRunId =
    runQuery.data && (runQuery.data.status === "completed" || runQuery.data.status === "failed")
      ? runQuery.data.run_id
      : null;
  useEffect(() => {
    if (!terminalRunId) return;
    void queryClient.invalidateQueries({ queryKey: ["eval", "runs"] });
  }, [terminalRunId, queryClient]);

  function toggleCategory(category: EvalCategory) {
    setFormError(null);
    setSelectedCategories((prev) =>
      prev.includes(category) ? prev.filter((item) => item !== category) : [...prev, category],
    );
  }

  function handleRun() {
    setFormError(null);
    if (selectedCategories.length === 0) {
      setFormError("至少选择一个评测类别");
      return;
    }
    const k = Number(kInput);
    if (!Number.isInteger(k) || k < 1 || k > 20) {
      setFormError("k 必须是 1~20 之间的整数");
      return;
    }
    const payload: EvalRunRequest = { k };
    if (selectedCategories.length < ALL_CATEGORIES.length) {
      payload.categories = selectedCategories;
    }
    runMutation.mutate(payload);
  }

  const allSelected = selectedCategories.length === ALL_CATEGORIES.length;
  const detail = runQuery.data;
  const totalCases = detail?.total_cases ?? runMutation.data?.total_cases ?? 0;

  function selectRun(run: EvalRunSummary) {
    setCurrentRunId(run.run_id);
  }

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="评测中心"
          description="对检索与问答链路运行离线评测，观察召回、忠实度、引用准确率、拒答、ACL 隔离和延迟等指标。仅平台管理员可访问。"
          actions={<ScopeChip user={user} />}
        />

        <div className="grid gap-5 xl:grid-cols-[360px_minmax(0,1fr)] xl:items-start">
          {/* 左侧：发起评测 */}
          <section className="surface-card p-4 sm:p-5" aria-label="评测配置">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-[10px] border border-line bg-soft text-ink">
                <FlaskConical className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">发起评测</h2>
                <p className="text-[10.5px] text-ink-muted">选择评测类别与返回条数后提交后台任务</p>
              </div>
            </div>

            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between gap-2">
                <p className="text-xs font-medium text-ink-2">评测类别</p>
                <div className="flex items-center gap-2 text-[10.5px]">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedCategories([...ALL_CATEGORIES]);
                      setFormError(null);
                    }}
                    className="text-ink-muted underline decoration-line-strong underline-offset-2 hover:text-ink"
                  >
                    全选
                  </button>
                  <span className="text-line-strong" aria-hidden="true">
                    |
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedCategories([]);
                      setFormError(null);
                    }}
                    className="text-ink-muted underline decoration-line-strong underline-offset-2 hover:text-ink"
                  >
                    清空
                  </button>
                </div>
              </div>
              <div className="space-y-1.5">
                {EVAL_CATEGORY_OPTIONS.map((option) => {
                  const checked = selectedCategories.includes(option.value);
                  return (
                    <label
                      key={option.value}
                      className={cn(
                        "flex cursor-pointer items-center gap-2.5 rounded-[12px] border px-3 py-2.5 transition-colors",
                        checked
                          ? "border-selected bg-soft"
                          : "border-line-strong bg-[#fbfbf9] hover:border-selected-focus",
                      )}
                    >
                      <input
                        type="checkbox"
                        className="h-4 w-4 shrink-0 accent-[#62625b]"
                        checked={checked}
                        disabled={runMutation.isPending}
                        onChange={() => toggleCategory(option.value)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center justify-between gap-2">
                          <span className="text-xs font-medium text-ink-2">{option.label}</span>
                          <span className="font-mono text-[9.5px] text-ink-subtle">{option.hint}</span>
                        </span>
                      </span>
                    </label>
                  );
                })}
              </div>
              <p className="mt-2 text-[10.5px] leading-5 text-ink-muted">
                {allSelected
                  ? "已选择全部 6 类；请求不传 categories，服务端按全量 80 条用例执行。"
                  : `已选择 ${selectedCategories.length} 类；仅运行所选类别的用例。`}
              </p>
            </div>

            <div className="mt-4">
              <TextField
                id="eval-k"
                label="检索返回条数 k"
                labelExtra="1 ~ 20"
                type="number"
                min={1}
                max={20}
                step={1}
                value={kInput}
                disabled={runMutation.isPending}
                onChange={(event) => {
                  setKInput(event.target.value);
                  setFormError(null);
                }}
                hint="默认 8；影响 Recall@k、MRR 与 nDCG 的计算"
              />
            </div>

            <Button
              variant="primary"
              size="lg"
              fullWidth
              className="mt-5"
              loading={runMutation.isPending}
              onClick={handleRun}
              leftIcon={<Play className="h-4 w-4" aria-hidden="true" />}
            >
              {runMutation.isPending ? "提交中…" : "开始评测"}
            </Button>

            {formError ? (
              <Notice tone="error" compact className="mt-3">
                {formError}
              </Notice>
            ) : null}

          </section>

          {/* 右侧：当前评测与最近记录 */}
          <div className="min-w-0 space-y-5">
            <section className="surface-card min-h-[240px] p-4 sm:p-5" aria-label="当前评测结果">
              {!currentRunId ? (
                <EmptyState
                  icon={<FlaskConical />}
                  title="还没有选择评测任务"
                  description="在左侧选择评测类别与 k 后点击“开始评测”，或从下方“最近评测”中选择一条历史记录查看。"
                  className="border-0 bg-transparent py-10"
                />
              ) : runQuery.isLoading ? (
                <LoadingState label="正在加载评测结果…" />
              ) : runQuery.isError ? (
                <ErrorState
                  title="评测结果加载失败"
                  message={getErrorMessage(runQuery.error)}
                  onRetry={() => void runQuery.refetch()}
                />
              ) : detail ? (
                <div>
                  <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">
                          评测结果
                        </h2>
                        <EvalStatusBadge status={detail.status} />
                      </div>
                      <p className="mt-1 truncate font-mono text-[10.5px] text-ink-subtle" title={detail.run_id}>
                        run_id · {detail.run_id}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-mono text-[11px] text-ink-2">
                        {totalCases} 条用例
                      </p>
                      <p className="mt-0.5 text-[10.5px] text-ink-muted">
                        {detail.started_at ? `开始 ${formatDateTime(detail.started_at)}` : "等待开始"}
                        {detail.finished_at ? ` · 结束 ${formatDateTime(detail.finished_at)}` : ""}
                      </p>
                    </div>
                  </div>

                  {detail.status === "pending" || detail.status === "running" ? (
                    <LoadingState
                      label={`正在评测 ${detail.total_cases} 条用例，页面会自动刷新结果…`}
                      className="py-12"
                    />
                  ) : null}

                  {detail.status === "failed" ? (
                    <Notice tone="error" className="mt-4" title="评测任务失败">
                      本次评测未生成指标，请检查服务端评测日志后重新发起。
                    </Notice>
                  ) : null}

                  {detail.status === "completed" && detail.metrics ? (
                    <div className="pt-4">
                      <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                        {METRIC_DEFS.map((metric) => {
                          const raw = detail.metrics?.[metric.key];
                          const value = typeof raw === "number" ? raw : 0;
                          return (
                            <div
                              key={metric.key}
                              className="rounded-[16px] border border-line bg-[#fbfbf9] px-3.5 py-3"
                            >
                              <p className="text-[10.5px] text-ink-muted">{metric.label}</p>
                              <p className="mt-1 font-mono text-[20px] font-semibold leading-7 tracking-[-0.02em] text-ink">
                                {metric.format(value)}
                              </p>
                              <p className="mt-1 text-[10px] leading-4 text-ink-subtle">{metric.hint}</p>
                            </div>
                          );
                        })}
                      </div>
                      <p className="mt-4 text-[10.5px] leading-5 text-ink-subtle">
                        指标由后端评测任务 {detail.run_id} 计算返回。
                      </p>
                    </div>
                  ) : null}

                  {detail.status === "completed" && !detail.metrics ? (
                    <Notice tone="info" className="mt-4" title="任务已完成但没有指标">
                      服务端未返回 metrics 字段，请确认评测任务是否正常写入结果。
                    </Notice>
                  ) : null}
                </div>
              ) : null}
            </section>

            <section className="surface-card p-4 sm:p-5" aria-label="最近评测">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-ink" aria-hidden="true" />
                  <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">最近评测</h2>
                  <span className="rounded-full border border-line bg-soft px-2 py-0.5 font-mono text-[10px] text-ink-muted">
                    {recentQuery.data?.total ?? recentRuns.length}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => void recentQuery.refetch()}
                  disabled={recentQuery.isFetching}
                  title="刷新最近评测"
                  className="inline-flex items-center gap-1 rounded-[8px] px-2 py-1 text-[10.5px] text-ink-muted transition-colors hover:bg-soft hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <RefreshCw
                    className={cn("h-3 w-3", recentQuery.isFetching && "animate-spin")}
                    aria-hidden="true"
                  />
                  刷新
                </button>
              </div>

              {recentQuery.isLoading ? (
                <LoadingState label="正在加载最近评测…" className="py-8" />
              ) : recentQuery.isError ? (
                <ErrorState
                  title="最近评测加载失败"
                  message={getErrorMessage(recentQuery.error)}
                  onRetry={() => void recentQuery.refetch()}
                  className="mt-3"
                />
              ) : recentRuns.length === 0 ? (
                <p className="mt-3 rounded-[14px] border border-dashed border-line-strong bg-[#fbfbf9] px-4 py-5 text-center text-[11.5px] text-ink-muted">
                  尚未发起评测。最近评测记录由服务端保存，方便跨设备回看。
                </p>
              ) : (
                <ul className="mt-3 space-y-1.5">
                  {recentRuns.map((run) => {
                    const active = run.run_id === currentRunId;
                    return (
                      <li key={run.run_id}>
                        <button
                          type="button"
                          onClick={() => selectRun(run)}
                          aria-current={active ? "true" : undefined}
                          className={cn(
                            "flex w-full flex-wrap items-center gap-x-2.5 gap-y-1 rounded-[13px] border px-3 py-2.5 text-left transition-colors",
                            active
                              ? "border-selected-focus bg-soft"
                              : "border-line bg-[#fbfbf9] hover:border-line-strong hover:bg-panel",
                          )}
                        >
                          {active ? (
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-ink" aria-hidden="true" />
                          ) : (
                            <FlaskConical className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-hidden="true" />
                          )}
                          <span className="min-w-0 flex-1 font-mono text-[10.5px] text-ink-2" title={run.run_id}>
                            {truncate(run.run_id, 26)}
                          </span>
                          <EvalStatusBadge status={run.status} />
                          <span className="font-mono text-[10px] text-ink-muted">
                            {run.total_cases} 条 · k={run.k}
                          </span>
                          <span className="w-full pl-6 text-[9.5px] text-ink-subtle">
                            {run.categories.length === ALL_CATEGORIES.length
                              ? "全量 6 类"
                              : run.categories
                                  .map(
                                    (category) =>
                                      EVAL_CATEGORY_OPTIONS.find((item) => item.value === category)?.label ??
                                      category,
                                  )
                                  .join("、")}{" "}
                            · {formatShortDateTime(run.created_at)}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
              {!recentQuery.isLoading && !recentQuery.isError && recentRuns.length > 0 ? (
                <div className="mt-3 border-t border-line pt-3">
                  <Pager
                    page={recentQuery.data?.page ?? runsPage}
                    pageSize={recentQuery.data?.page_size ?? EVAL_RUNS_PAGE_SIZE}
                    total={recentQuery.data?.total ?? 0}
                    onChange={setRunsPage}
                    itemLabel="条"
                  />
                </div>
              ) : null}
            </section>
          </div>
        </div>
      </PageContainer>
    </div>
  );
}
