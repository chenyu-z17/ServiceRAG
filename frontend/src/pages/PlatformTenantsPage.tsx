import { useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  Building2,
  Check,
  Copy,
  KeyRound,
  Plus,
  Power,
  PowerOff,
  RotateCcw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { ApiError, getErrorMessage } from "@/api/errors";
import { tenantsApi } from "@/api/tenants";
import type {
  CreateTenantRequest,
  CreateTenantResponse,
  Edition,
  TenantStatus,
  TenantSummary,
} from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import {
  Badge,
  MemberStatusBadge,
  TenantAdminActivationStatusBadge,
  TenantStatusBadge,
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
  cn,
  copyText,
  formatDateTime,
} from "@/lib/utils";
import { toast } from "@/stores/toastStore";

const TENANT_ID_PATTERN = /^[a-z0-9-]{3,64}$/;
const USERNAME_PATTERN = /^[a-z0-9][a-z0-9_.-]{2,79}$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const TENANT_PAGE_SIZE = 10;

const TENANT_STATUS_FILTER_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "active", label: "正常" },
  { value: "disabled", label: "已停用" },
];

const EDITION_OPTIONS: Array<{ value: Edition; label: string; description: string }> = [
  { value: "cloud", label: "Cloud", description: "SaaS 云端版本的产品文档与 SOP" },
  { value: "self-host", label: "Self-host", description: "私有化部署版本的产品文档与 SOP" },
];

interface TenantErrors {
  tenantId?: string;
  displayName?: string;
  editions?: string;
  adminUsername?: string;
  adminEmail?: string;
  adminDisplayName?: string;
  ttl?: string;
}

function errorFieldToKey(field: string): keyof TenantErrors | null {
  const mapping: Record<string, keyof TenantErrors> = {
    tenant_id: "tenantId",
    display_name: "displayName",
    editions: "editions",
    "admin.username": "adminUsername",
    username: "adminUsername",
    "admin.email": "adminEmail",
    email: "adminEmail",
    "admin.display_name": "adminDisplayName",
    activation_ttl_minutes: "ttl",
  };
  return mapping[field] ?? null;
}

function TenantResultContent({ result }: { result: CreateTenantResponse }) {
  const [copiedField, setCopiedField] = useState<"token" | "link" | null>(null);
  const activationLink = `${window.location.origin}/activate?token=${encodeURIComponent(
    result.activation.activation_token,
  )}`;

  async function handleCopy(field: "token" | "link", value: string) {
    const ok = await copyText(value);
    if (!ok) {
      toast.error("复制失败，请手动选择文本复制");
      return;
    }
    setCopiedField(field);
    window.setTimeout(() => setCopiedField((current) => (current === field ? null : current)), 1800);
    toast.success(field === "token" ? "已复制激活令牌" : "已复制激活链接");
  }

  return (
    <div className="space-y-4 pb-1">
      <Notice tone="warning" compact title="一次性激活令牌只显示这一次">
        请立即复制激活令牌或激活链接并发送给租户管理员。关闭或离开页面后无法再次查看，服务端也不会在日志中记录令牌。
      </Notice>

      <div className="grid gap-3.5 lg:grid-cols-2">
        <div className="rounded-[16px] border border-line bg-[#fbfbf9] p-4">
          <h3 className="text-xs font-semibold text-ink">租户信息</h3>
          <dl className="mt-2.5 space-y-2 text-[11.5px]">
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">tenant_id</dt>
              <dd className="min-w-0 break-all font-mono text-ink">{result.tenant.tenant_id}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">展示名称</dt>
              <dd className="min-w-0 text-ink-2">{result.tenant.display_name}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">可用版本</dt>
              <dd className="flex flex-wrap gap-1.5">
                {result.tenant.editions.map((edition) => (
                  <Badge key={edition} tone="outline">
                    {edition === "cloud" ? "Cloud" : "Self-host"}
                  </Badge>
                ))}
              </dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">状态</dt>
              <dd>
                <Badge tone="outline">{result.tenant.status}</Badge>
              </dd>
            </div>
          </dl>
        </div>

        <div className="rounded-[16px] border border-line bg-[#fbfbf9] p-4">
          <h3 className="text-xs font-semibold text-ink">首个租户管理员</h3>
          <dl className="mt-2.5 space-y-2 text-[11.5px]">
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">用户 ID</dt>
              <dd className="font-mono text-ink">#{result.admin.id}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">用户名</dt>
              <dd className="min-w-0 break-all font-mono text-ink">{result.admin.username}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">邮箱</dt>
              <dd className="min-w-0 break-all text-ink-2">{result.admin.email}</dd>
            </div>
            <div className="flex gap-2">
              <dt className="w-20 shrink-0 text-ink-muted">角色 / 状态</dt>
              <dd className="flex flex-wrap items-center gap-1.5">
                <Badge tone="strong">租户管理员</Badge>
                <MemberStatusBadge status={result.admin.status} />
              </dd>
            </div>
          </dl>
        </div>
      </div>

      <div className="space-y-3">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-medium text-ink-2">一次性激活令牌</p>
            <span className="font-mono text-[10px] text-ink-subtle">activation_token</span>
          </div>
          <div className="flex items-start gap-2 rounded-[14px] border border-line-strong bg-[#f7f7f4] p-3">
            <code className="min-w-0 flex-1 break-all font-mono text-[11px] leading-5 text-ink">
              {result.activation.activation_token}
            </code>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => handleCopy("token", result.activation.activation_token)}
              leftIcon={
                copiedField === "token" ? (
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )
              }
            >
              {copiedField === "token" ? "已复制" : "复制"}
            </Button>
          </div>
          <p className="text-[10.5px] text-ink-muted">
            过期时间：
            <span className="font-mono text-ink-2">{formatDateTime(result.activation.expires_at)}</span>
          </p>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-medium text-ink-2">激活链接</p>
            <span className="font-mono text-[10px] text-ink-subtle">/activate?token=…</span>
          </div>
          <div className="flex items-start gap-2 rounded-[14px] border border-line-strong bg-[#f7f7f4] p-3">
            <code className="min-w-0 flex-1 break-all font-mono text-[10.5px] leading-5 text-ink-2">
              {activationLink}
            </code>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => handleCopy("link", activationLink)}
              leftIcon={
                copiedField === "link" ? (
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )
              }
            >
              {copiedField === "link" ? "已复制" : "复制链接"}
            </Button>
          </div>
        </div>

      </div>
    </div>
  );
}

export function PlatformTenantsPage() {
  const user = useRequiredUser();
  const queryClient = useQueryClient();
  const scrollRef = useRef<HTMLDivElement>(null);

  const [listPage, setListPage] = useState(1);
  const [listStatus, setListStatus] = useState<TenantStatus | "">("");
  const [listQInput, setListQInput] = useState("");
  const [listQ, setListQ] = useState("");
  const [statusTarget, setStatusTarget] = useState<TenantSummary | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);

  const [tenantId, setTenantId] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [editions, setEditions] = useState<Edition[]>(["cloud"]);
  const [adminUsername, setAdminUsername] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminDisplayName, setAdminDisplayName] = useState("");
  const [ttlInput, setTtlInput] = useState("1440");
  const [errors, setErrors] = useState<TenantErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [result, setResult] = useState<CreateTenantResponse | null>(null);

  const tenantsQuery = useQuery({
    queryKey: ["tenants", "list", { page: listPage, status: listStatus, q: listQ }],
    queryFn: ({ signal }) =>
      tenantsApi.list(
        {
          page: listPage,
          page_size: TENANT_PAGE_SIZE,
          status: listStatus || undefined,
          q: listQ || undefined,
        },
        signal,
      ),
    placeholderData: keepPreviousData,
    retry: false,
  });

  const statusMutation = useMutation<
    TenantSummary,
    Error,
    { tenantId: string; status: TenantStatus }
  >({
    mutationFn: ({ tenantId: targetId, status }) =>
      tenantsApi.updateStatus(targetId, { status }),
    onSuccess: (updated) => {
      toast.success(
        updated.status === "disabled"
          ? `租户 ${updated.tenant_id} 已停用`
          : `租户 ${updated.tenant_id} 已启用`,
      );
      setStatusTarget(null);
      setStatusError(null);
      void queryClient.invalidateQueries({ queryKey: ["tenants"] });
    },
    onError: (error) => {
      setStatusError(getErrorMessage(error));
    },
  });

  function handleListSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setListPage(1);
    setListQ(listQInput.trim());
  }

  function handleListReset() {
    setListStatus("");
    setListQInput("");
    setListQ("");
    setListPage(1);
  }

  function openStatusModal(tenant: TenantSummary) {
    setStatusError(null);
    setStatusTarget(tenant);
  }

  function handleCloseStatusModal() {
    if (statusMutation.isPending) return;
    setStatusTarget(null);
    setStatusError(null);
  }

  const createMutation = useMutation<CreateTenantResponse, Error, CreateTenantRequest>({
    mutationFn: (payload) => tenantsApi.create(payload),
    onSuccess: (data) => {
      setResult(data);
      setTenantId("");
      setDisplayName("");
      setEditions(["cloud"]);
      setAdminUsername("");
      setAdminEmail("");
      setAdminDisplayName("");
      setTtlInput("1440");
      setErrors({});
      setFormError(null);
      setListPage(1);
      void queryClient.invalidateQueries({ queryKey: ["tenants"] });
      toast.success("租户已开通，请立即保存一次性激活信息");
      scrollRef.current?.scrollTo({ top: 0, behavior: "smooth" });
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        const nextErrors: TenantErrors = {};
        error.fieldErrors.forEach((issue) => {
          const key = errorFieldToKey(issue.field);
          if (key) nextErrors[key] = issue.message;
        });
        setErrors(nextErrors);
      }
      setFormError(getErrorMessage(error));
    },
  });

  function toggleEdition(edition: Edition) {
    setErrors((prev) => ({ ...prev, editions: undefined }));
    setFormError(null);
    setEditions((prev) =>
      prev.includes(edition) ? prev.filter((item) => item !== edition) : [...prev, edition],
    );
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const nextErrors: TenantErrors = {};
    const normalizedTenantId = tenantId.trim().toLowerCase();
    const normalizedDisplayName = displayName.trim();
    const normalizedUsername = adminUsername.trim().toLowerCase();
    const normalizedEmail = adminEmail.trim().toLowerCase();
    const normalizedAdminName = adminDisplayName.trim();

    if (!normalizedTenantId) {
      nextErrors.tenantId = "请输入租户 ID";
    } else if (!TENANT_ID_PATTERN.test(normalizedTenantId)) {
      nextErrors.tenantId = "需为 3~64 位小写字母、数字或连字符";
    }
    if (!normalizedDisplayName) {
      nextErrors.displayName = "请输入租户展示名称";
    } else if (normalizedDisplayName.length > 100) {
      nextErrors.displayName = "展示名称不能超过 100 个字符";
    }
    if (editions.length === 0) {
      nextErrors.editions = "至少选择一个可用产品版本";
    }
    if (!normalizedUsername) {
      nextErrors.adminUsername = "请输入管理员用户名";
    } else if (!USERNAME_PATTERN.test(normalizedUsername)) {
      nextErrors.adminUsername = "需为 3~80 位小写字母、数字、下划线、点或连字符";
    }
    if (!normalizedEmail) {
      nextErrors.adminEmail = "请输入管理员邮箱";
    } else if (!EMAIL_PATTERN.test(normalizedEmail)) {
      nextErrors.adminEmail = "邮箱格式不正确";
    }
    if (normalizedAdminName.length > 100) {
      nextErrors.adminDisplayName = "管理员展示名称不能超过 100 个字符";
    }

    let ttl: number | undefined;
    if (ttlInput.trim()) {
      const parsed = Number(ttlInput);
      if (!Number.isInteger(parsed) || parsed < 15 || parsed > 1440) {
        nextErrors.ttl = "激活令牌有效期需为 15~1440 分钟";
      } else {
        ttl = parsed;
      }
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    createMutation.mutate({
      tenant_id: normalizedTenantId,
      display_name: normalizedDisplayName,
      editions: editions.length === 2 ? ["cloud", "self-host"] : [...editions],
      admin: {
        username: normalizedUsername,
        email: normalizedEmail,
        display_name: normalizedAdminName || undefined,
      },
      activation_ttl_minutes: ttl,
    });
  }

  const pending = createMutation.isPending;
  const tenantsData = tenantsQuery.data;
  const tenantItems = tenantsData?.items ?? [];
  const statusPending = statusMutation.isPending;
  const nextStatus: TenantStatus | null = statusTarget
    ? statusTarget.status === "active"
      ? "disabled"
      : "active"
    : null;

  return (
    <div ref={scrollRef} className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="租户管理"
          description="开通新租户，查看已有租户列表与成员规模，并启用或停用租户。只有平台管理员可以访问此页面。"
          actions={<ScopeChip user={user} />}
        />

        <section className="surface-card mb-5 p-4 sm:p-5" aria-label="租户列表">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
            <div className="flex items-center gap-2">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-[11px] border border-line bg-soft text-ink">
                <Building2 className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">租户列表</h2>
                <p className="mt-0.5 text-[11px] text-ink-muted">
                  查找、启用或停用已开通租户
                </p>
              </div>
            </div>
            <span className="text-xs text-ink-muted">
              共{" "}
              <span className="font-mono font-semibold text-ink">{tenantsData?.total ?? 0}</span>{" "}
              个租户
            </span>
          </div>

          <form
            onSubmit={handleListSearch}
            className="mt-4 grid gap-3 sm:grid-cols-[minmax(0,1fr)_170px_auto] sm:items-start"
            aria-label="租户筛选"
          >
            <TextField
              id="tenant-list-search"
              label="搜索租户"
              placeholder="按 tenant_id 或展示名称搜索（最长 100 字符）"
              maxLength={100}
              value={listQInput}
              startIcon={<Search aria-hidden="true" />}
              onChange={(event) => setListQInput(event.target.value)}
            />
            <SelectField
              id="tenant-list-status"
              label="租户状态"
              options={TENANT_STATUS_FILTER_OPTIONS}
              value={listStatus}
              onChange={(event) => {
                setListStatus(event.target.value as TenantStatus | "");
                setListPage(1);
              }}
            />
            <div className="flex items-center gap-2 sm:pt-[22px]">
              <Button type="submit" variant="primary" size="md" className="h-11 px-4">
                搜索
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="md"
                className="h-11"
                disabled={!listStatus && !listQ && !listQInput}
                onClick={handleListReset}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                重置
              </Button>
            </div>
          </form>

          <div className="mt-4">
            {tenantsQuery.isLoading ? (
              <LoadingState label="正在加载租户列表…" />
            ) : tenantsQuery.isError ? (
              <ErrorState
                title="租户列表加载失败"
                message={getErrorMessage(tenantsQuery.error)}
                onRetry={() => void tenantsQuery.refetch()}
              />
            ) : tenantItems.length === 0 ? (
              <EmptyState
                icon={<Building2 />}
                title="没有符合条件的租户"
                description={
                  listStatus || listQ
                    ? "可以调整状态筛选或搜索关键词后重试。"
                    : "还没有已开通的租户，可在下方表单中开通。"
                }
                className="bg-[#fbfbf9] py-8"
              />
            ) : (
              <div className="overflow-hidden rounded-[16px] border border-line">
                <div className="overflow-x-auto">
                  <table className="data-table min-w-[1000px]">
                    <thead className="bg-[#fbfbf9]">
                      <tr>
                        <th className="pl-4">租户</th>
                        <th>可用版本</th>
                        <th>成员数</th>
                        <th>状态</th>
                        <th>管理员激活状态</th>
                        <th>创建时间</th>
                        <th className="pr-4 text-right">操作</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tenantItems.map((tenant) => {
                        const isPlatform = tenant.tenant_id === "platform";
                        const isActive = tenant.status === "active";
                        return (
                          <tr key={tenant.tenant_id}>
                            <td className="pl-4">
                              <p className="text-[12.5px] font-semibold text-ink">
                                {tenant.display_name}
                              </p>
                              <p className="mt-0.5 font-mono text-[10px] text-ink-subtle">
                                {tenant.tenant_id}
                                {isPlatform ? " · 系统租户" : ""}
                              </p>
                            </td>
                            <td>
                              <div className="flex flex-wrap gap-1">
                                {tenant.editions.map((edition) => (
                                  <Badge key={edition} tone="outline">
                                    {edition === "cloud" ? "Cloud" : "Self-host"}
                                  </Badge>
                                ))}
                              </div>
                            </td>
                            <td>
                              <span className="font-mono text-[11px] text-ink-2">
                                {tenant.member_count}
                              </span>
                            </td>
                            <td>
                              <TenantStatusBadge status={tenant.status} />
                            </td>
                            <td>
                              <TenantAdminActivationStatusBadge
                                status={tenant.admin_activation_status}
                              />
                            </td>
                            <td>
                              <span className="whitespace-nowrap font-mono text-[10.5px] text-ink-muted">
                                {formatDateTime(tenant.created_at)}
                              </span>
                            </td>
                            <td className="pr-4 text-right">
                              <Button
                                size="sm"
                                variant="secondary"
                                disabled={isPlatform || statusPending}
                                title={isPlatform ? "平台运营租户不能停用" : undefined}
                                onClick={() => openStatusModal(tenant)}
                                leftIcon={
                                  isActive ? (
                                    <PowerOff className="h-3.5 w-3.5" aria-hidden="true" />
                                  ) : (
                                    <Power className="h-3.5 w-3.5" aria-hidden="true" />
                                  )
                                }
                                className="h-8 rounded-[9px] px-2.5 text-[11px]"
                              >
                                {isActive ? "停用" : "启用"}
                              </Button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="border-t border-line bg-[#fbfbf9] px-4 py-3">
                  <Pager
                    page={tenantsData?.page ?? listPage}
                    pageSize={tenantsData?.page_size ?? TENANT_PAGE_SIZE}
                    total={tenantsData?.total ?? 0}
                    onChange={setListPage}
                    itemLabel="个"
                  />
                </div>
              </div>
            )}
          </div>

          <p className="mt-3 text-[10.5px] leading-5 text-ink-subtle">
            停用租户不会删除租户数据、文档或成员；停用期间该租户成员无法登录，已有访问令牌在下一次请求时返回 401，可随时重新启用。
          </p>
        </section>

        <div className="mb-3 flex items-center gap-2 px-0.5">
          <Plus className="h-4 w-4 text-ink" aria-hidden="true" />
          <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">开通新租户</h2>
        </div>

        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px] xl:items-start">
          <form onSubmit={handleSubmit} noValidate className="surface-card p-4 sm:p-6" aria-label="租户开通表单">
            <div className="flex items-center gap-2 border-b border-line pb-4">
              <span className="grid h-9 w-9 place-items-center rounded-[11px] border border-line bg-soft text-ink">
                <Plus className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">新租户信息</h2>
                <p className="mt-0.5 text-[11px] text-ink-muted">填写租户信息并创建首个管理员</p>
              </div>
            </div>

            <section className="mt-5 space-y-3.5">
              <h3 className="text-xs font-semibold text-ink">1. 租户基础信息</h3>
              <div className="grid gap-3.5 sm:grid-cols-2">
                <TextField
                  id="tenant-id"
                  label="租户 ID"
                  labelExtra="tenant_id · 创建后不可修改"
                  placeholder="例如 tenant-d"
                  value={tenantId}
                  maxLength={64}
                  disabled={pending}
                  error={errors.tenantId}
                  hint="3~64 位小写字母、数字或连字符"
                  onChange={(event) => {
                    setTenantId(event.target.value.toLowerCase());
                    if (errors.tenantId) setErrors((prev) => ({ ...prev, tenantId: undefined }));
                  }}
                  fieldClassName="font-mono text-[13px]"
                />
                <TextField
                  id="tenant-display-name"
                  label="租户展示名称"
                  placeholder="例如 Tenant D"
                  value={displayName}
                  maxLength={100}
                  disabled={pending}
                  error={errors.displayName}
                  onChange={(event) => {
                    setDisplayName(event.target.value);
                    if (errors.displayName) setErrors((prev) => ({ ...prev, displayName: undefined }));
                  }}
                />
              </div>

              <div className="space-y-1.5">
                <p className="text-xs font-medium text-ink-2">
                  可用产品版本 <span className="font-normal text-ink-muted">editions · 至少选择一项</span>
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {EDITION_OPTIONS.map((option) => {
                    const checked = editions.includes(option.value);
                    return (
                      <label
                        key={option.value}
                        className={cn(
                          "flex cursor-pointer items-start gap-2.5 rounded-[14px] border px-3.5 py-3 transition-colors",
                          checked
                            ? "border-selected bg-soft"
                            : "border-line-strong bg-[#fbfbf9] hover:border-selected-focus",
                        )}
                      >
                        <input
                          type="checkbox"
                          className="mt-0.5 h-4 w-4 accent-[#62625b]"
                          checked={checked}
                          disabled={pending}
                          onChange={() => toggleEdition(option.value)}
                        />
                        <span className="min-w-0">
                          <span className="block text-xs font-semibold text-ink">{option.label}</span>
                          <span className="mt-0.5 block text-[10.5px] leading-5 text-ink-muted">
                            {option.description}
                          </span>
                        </span>
                      </label>
                    );
                  })}
                </div>
                {errors.editions ? (
                  <p role="alert" className="text-[11px] font-medium leading-5 text-ink-2">
                    {errors.editions}
                  </p>
                ) : null}
              </div>
            </section>

            <section className="mt-6 space-y-3.5 border-t border-line pt-5">
              <h3 className="text-xs font-semibold text-ink">2. 首个租户管理员</h3>
              <div className="grid gap-3.5 sm:grid-cols-2">
                <TextField
                  id="tenant-admin-username"
                  label="管理员用户名"
                  labelExtra="admin.username"
                  placeholder="例如 admin-tenant-d"
                  autoComplete="off"
                  maxLength={80}
                  value={adminUsername}
                  disabled={pending}
                  error={errors.adminUsername}
                  hint="3~80 位小写字母、数字、下划线、点或连字符"
                  onChange={(event) => {
                    setAdminUsername(event.target.value.toLowerCase());
                    if (errors.adminUsername) setErrors((prev) => ({ ...prev, adminUsername: undefined }));
                  }}
                />
                <TextField
                  id="tenant-admin-email"
                  label="管理员邮箱"
                  labelExtra="admin.email"
                  type="email"
                  placeholder="admin-tenant-d@example.com"
                  autoComplete="off"
                  maxLength={254}
                  value={adminEmail}
                  disabled={pending}
                  error={errors.adminEmail}
                  onChange={(event) => {
                    setAdminEmail(event.target.value);
                    if (errors.adminEmail) setErrors((prev) => ({ ...prev, adminEmail: undefined }));
                  }}
                />
                <TextField
                  id="tenant-admin-display-name"
                  label="管理员展示名称"
                  labelExtra="选填 · admin.display_name"
                  placeholder="例如 Tenant D Admin"
                  value={adminDisplayName}
                  maxLength={100}
                  disabled={pending}
                  error={errors.adminDisplayName}
                  onChange={(event) => {
                    setAdminDisplayName(event.target.value);
                    if (errors.adminDisplayName) {
                      setErrors((prev) => ({ ...prev, adminDisplayName: undefined }));
                    }
                  }}
                />
                <TextField
                  id="tenant-activation-ttl"
                  label="激活令牌有效期"
                  labelExtra="activation_ttl_minutes · 分钟"
                  type="number"
                  min={15}
                  max={1440}
                  step={1}
                  placeholder="留空默认 1440"
                  value={ttlInput}
                  disabled={pending}
                  error={errors.ttl}
                  hint="15~1440，默认 1440（24 小时）"
                  onChange={(event) => {
                    setTtlInput(event.target.value);
                    if (errors.ttl) setErrors((prev) => ({ ...prev, ttl: undefined }));
                  }}
                />
              </div>
            </section>

            {formError ? (
              <Notice tone="error" compact className="mt-4" title="开通失败">
                {formError}
              </Notice>
            ) : null}

            <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
              <p className="max-w-[46ch] text-[10.5px] leading-5 text-ink-muted">
                提交后会原子创建租户与管理员账号，并生成一次性激活令牌。系统不会生成或返回明文密码。
              </p>
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={pending}
                leftIcon={<Building2 className="h-4 w-4" aria-hidden="true" />}
              >
                {pending ? "正在开通…" : "开通租户"}
              </Button>
            </div>
          </form>

          <aside className="space-y-4">
            <section className="surface-card p-4 sm:p-5">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-ink" aria-hidden="true" />
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">开通流程</h2>
              </div>
              <ol className="mt-3.5 space-y-3">
                {[
                  { title: "校验输入", desc: "检查 tenant_id、展示名称、版本范围与管理员账号格式。" },
                  { title: "原子创建", desc: "在同一事务中写入租户与首个租户管理员，管理员初始状态为待激活。" },
                  { title: "生成一次性令牌", desc: "返回 activation_token 与过期时间；令牌不写日志、不落本地存储。" },
                  { title: "管理员激活", desc: "管理员打开 /activate?token=… 设置密码后即可登录租户后台。" },
                ].map((step, index) => (
                  <li key={step.title} className="flex gap-3">
                    <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-line-strong bg-soft font-mono text-[10.5px] font-semibold text-ink">
                      {index + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-ink-2">{step.title}</p>
                      <p className="mt-0.5 text-[11px] leading-5 text-ink-muted">{step.desc}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </section>

            <section className="surface-card p-4 sm:p-5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-ink" aria-hidden="true" />
                <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">版本与权限说明</h2>
              </div>
              <ul className="mt-3 space-y-2 text-[11px] leading-5 text-ink-muted">
                <li className="flex gap-2">
                  <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-ink-muted" aria-hidden="true" />
                  租户的 editions 决定可检索的文档版本：文档 edition 为 both 时两个版本都可见。
                </li>
                <li className="flex gap-2">
                  <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-ink-muted" aria-hidden="true" />
                  租户内数据按 tenant_id 隔离，租户管理员只能管理自己租户的成员与 SOP。
                </li>
                <li className="flex gap-2">
                  <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-ink-muted" aria-hidden="true" />
                  平台管理员只负责租户开通、产品文档与离线评测，不进入租户的成员管理。
                </li>
              </ul>
            </section>
          </aside>
        </div>
      </PageContainer>

      <AppModal
        isOpen={Boolean(result)}
        onClose={() => setResult(null)}
        title="租户已开通"
        description={
          result
            ? `${result.tenant.display_name} · ${result.tenant.tenant_id} · 管理员 ${result.admin.username}`
            : undefined
        }
        size="3xl"
        footer={
          <Button variant="primary" size="sm" onClick={() => setResult(null)}>
            我已保存，关闭
          </Button>
        }
      >
        {result ? <TenantResultContent result={result} /> : null}
      </AppModal>

      <AppModal
        isOpen={Boolean(statusTarget)}
        onClose={handleCloseStatusModal}
        title={nextStatus === "disabled" ? "停用租户" : "启用租户"}
        description={
          statusTarget ? `${statusTarget.display_name} · ${statusTarget.tenant_id}` : undefined
        }
        size="sm"
        isDismissable={!statusPending}
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              disabled={statusPending}
              onClick={handleCloseStatusModal}
            >
              取消
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={statusPending}
              onClick={() => {
                if (!statusTarget || !nextStatus) return;
                setStatusError(null);
                statusMutation.mutate({
                  tenantId: statusTarget.tenant_id,
                  status: nextStatus,
                });
              }}
            >
              {statusPending
                ? "处理中…"
                : nextStatus === "disabled"
                  ? "确认停用"
                  : "确认启用"}
            </Button>
          </>
        }
      >
        {statusError ? (
          <Notice tone="error" compact title="操作失败" className="mb-3">
            {statusError}
          </Notice>
        ) : null}
        <p className="text-xs leading-6 text-ink-2">
          {nextStatus === "disabled"
            ? "停用后，该租户下所有成员将无法登录，已有访问令牌在下一次请求时返回 401；租户数据、文档与成员不会被删除，可随时重新启用。"
            : "启用后，该租户成员可以恢复登录并继续访问租户数据。"}
        </p>
      </AppModal>
    </div>
  );
}
