import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  Check,
  Copy,
  RefreshCw,
  UserPlus,
  UsersRound,
} from "lucide-react";
import {
  TENANT_ROLE_LABELS,
} from "@/api/demoAccounts";
import { ApiError, getErrorMessage } from "@/api/errors";
import { membersApi } from "@/api/members";
import type {
  ActivationInfo,
  CreateMemberRequest,
  CreateMemberResponse,
  MemberInfo,
  TenantRole,
  UpdateMemberRequest,
} from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import { Badge, MemberStatusBadge } from "@/components/ui/Badge";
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
  initialsOf,
} from "@/lib/utils";
import { toast } from "@/stores/toastStore";

const PAGE_SIZE = 10;
const USERNAME_PATTERN = /^[a-z0-9][a-z0-9_.-]{2,79}$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const ROLE_TABS: Array<{ value: TenantRole | ""; label: string }> = [
  { value: "", label: "全部" },
  { value: "customer", label: "客户" },
  { value: "agent", label: "售后坐席" },
  { value: "admin", label: "租户管理员" },
];

const ROLE_OPTIONS = (Object.keys(TENANT_ROLE_LABELS) as TenantRole[]).map((value) => ({
  value,
  label: `${TENANT_ROLE_LABELS[value]} · ${value}`,
}));

const STATUS_FILTER_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "active", label: "正常" },
  { value: "disabled", label: "已停用" },
];

const EDIT_STATUS_OPTIONS = [
  { value: "active", label: "正常" },
  { value: "disabled", label: "已停用" },
];

function MemberAvatar({ member }: { member: MemberInfo }) {
  const name = member.display_name || member.username;
  return (
    <span
      className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-line bg-soft text-xs font-semibold text-ink"
      aria-hidden="true"
    >
      {initialsOf(name)}
    </span>
  );
}

function InviteMemberModal({
  isOpen,
  onClose,
  onCreated,
}: {
  isOpen: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [role, setRole] = useState<TenantRole>("customer");
  const [errors, setErrors] = useState<{
    username?: string;
    email?: string;
    display_name?: string;
  }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [created, setCreated] = useState<CreateMemberResponse | null>(null);
  const [copiedField, setCopiedField] = useState<"token" | "link" | null>(null);

  const createMutation = useMutation<CreateMemberResponse, Error, CreateMemberRequest>({
    mutationFn: (payload) => membersApi.create(payload),
    onSuccess: (data) => {
      setCreated(data);
      onCreated();
      toast.success("成员已创建，请复制一次性激活信息");
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        const nextErrors: typeof errors = {};
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "username") nextErrors.username = issue.message;
          if (issue.field === "email") nextErrors.email = issue.message;
          if (issue.field === "display_name") nextErrors.display_name = issue.message;
        });
        setErrors(nextErrors);
      }
      setFormError(getErrorMessage(error));
    },
  });

  useEffect(() => {
    if (!isOpen) return;
    setUsername("");
    setEmail("");
    setDisplayName("");
    setRole("customer");
    setErrors({});
    setFormError(null);
    setCreated(null);
    setCopiedField(null);
    createMutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const nextErrors: typeof errors = {};
    const normalizedUsername = username.trim().toLowerCase();
    const normalizedEmail = email.trim().toLowerCase();
    const trimmedName = displayName.trim();

    if (!normalizedUsername) nextErrors.username = "请输入用户名";
    else if (!USERNAME_PATTERN.test(normalizedUsername)) {
      nextErrors.username = "需为 3~80 位小写字母、数字、下划线、点或连字符";
    }
    if (!normalizedEmail) nextErrors.email = "请输入邮箱";
    else if (!EMAIL_PATTERN.test(normalizedEmail)) nextErrors.email = "邮箱格式不正确";
    if (trimmedName.length > 100) nextErrors.display_name = "展示名称不能超过 100 个字符";

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    createMutation.mutate({
      username: normalizedUsername,
      email: normalizedEmail,
      display_name: trimmedName || undefined,
      role,
    });
  }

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

  function handleClose() {
    if (createMutation.isPending) return;
    setCreated(null);
    setCopiedField(null);
    onClose();
  }

  const activation = created?.activation;
  const activationLink = activation
    ? `${window.location.origin}/activate?token=${encodeURIComponent(activation.activation_token)}`
    : "";

  return (
    <AppModal
      isOpen={isOpen}
      onClose={handleClose}
      title={created ? "成员已创建" : "邀请成员"}
      description={
        created
          ? "激活令牌仅显示这一次，关闭弹窗后无法再次查看。"
          : "创建后生成一次性激活令牌，成员通过激活链接设置密码后才能登录。"
      }
      size="xl"
      isDismissable={!created}
      footer={
        created ? (
          <Button variant="primary" size="sm" onClick={handleClose}>
            我已保存，关闭
          </Button>
        ) : (
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={handleClose}
              disabled={createMutation.isPending}
            >
              取消
            </Button>
            <Button
              type="submit"
              form="invite-member-form"
              variant="primary"
              size="sm"
              loading={createMutation.isPending}
              leftIcon={<UserPlus className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {createMutation.isPending ? "创建中…" : "创建成员"}
            </Button>
          </>
        )
      }
    >
      {created && activation ? (
        <div className="space-y-4 pb-1">
          <Notice tone="success" compact title="激活令牌只显示一次">
            请立即复制下面的激活令牌或激活链接并发送给成员。页面不会记录或再次展示令牌。
          </Notice>

          <div className="rounded-[16px] border border-line bg-[#fbfbf9] p-4">
            <div className="flex items-center gap-3">
              <MemberAvatar member={created.member} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-ink">
                  {created.member.display_name || created.member.username}
                  <span className="ml-1.5 text-[11px] font-normal text-ink-muted">
                    @{created.member.username}
                  </span>
                </p>
                <p className="mt-0.5 truncate text-[11px] text-ink-muted">{created.member.email}</p>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                <Badge tone="outline">{TENANT_ROLE_LABELS[created.member.role]}</Badge>
                <MemberStatusBadge status={created.member.status} />
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-medium text-ink-2">一次性激活令牌</p>
              <span className="font-mono text-[10px] text-ink-subtle">activation_token</span>
            </div>
            <div className="flex items-start gap-2 rounded-[14px] border border-line-strong bg-[#f7f7f4] p-3">
              <code className="min-w-0 flex-1 break-all font-mono text-[11px] leading-5 text-ink">
                {activation.activation_token}
              </code>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleCopy("token", activation.activation_token)}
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
              过期时间：<span className="font-mono text-ink-2">{formatDateTime(activation.expires_at)}</span>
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
      ) : (
        <form id="invite-member-form" className="space-y-4 pb-1" onSubmit={handleSubmit} noValidate>
          <div className="grid gap-3.5 sm:grid-cols-2">
            <TextField
              id="invite-username"
              label="用户名"
              labelExtra="创建后不可修改"
              placeholder="例如 agent-tenant-a-new"
              autoComplete="off"
              maxLength={80}
              value={username}
              disabled={createMutation.isPending}
              error={errors.username}
              onChange={(event) => {
                setUsername(event.target.value);
                if (errors.username) setErrors((prev) => ({ ...prev, username: undefined }));
              }}
            />
            <TextField
              id="invite-email"
              label="邮箱"
              type="email"
              placeholder="member@example.com"
              autoComplete="off"
              maxLength={254}
              value={email}
              disabled={createMutation.isPending}
              error={errors.email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (errors.email) setErrors((prev) => ({ ...prev, email: undefined }));
              }}
            />
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2">
            <TextField
              id="invite-display-name"
              label="展示名称"
              labelExtra="选填"
              placeholder="例如 新坐席"
              autoComplete="off"
              value={displayName}
              maxLength={100}
              disabled={createMutation.isPending}
              error={errors.display_name}
              onChange={(event) => {
                setDisplayName(event.target.value);
                if (errors.display_name) setErrors((prev) => ({ ...prev, display_name: undefined }));
              }}
            />
            <SelectField
              id="invite-role"
              label="角色"
              options={ROLE_OPTIONS}
              value={role}
              disabled={createMutation.isPending}
              onChange={(event) => setRole(event.target.value as TenantRole)}
              hint="成员只属于当前租户，不能创建平台管理员"
            />
          </div>

          <Notice tone="info" compact>
            成员创建后状态为“待激活”，需要成员打开激活链接并设置密码后才能登录。系统不会生成或展示明文密码。
          </Notice>

          {formError ? (
            <Notice tone="error" compact>
              {formError}
            </Notice>
          ) : null}
        </form>
      )}
    </AppModal>
  );
}

function ResendActivationModal({
  member,
  isOpen,
  onClose,
  onResent,
}: {
  member: MemberInfo | null;
  isOpen: boolean;
  onClose: () => void;
  onResent: () => void;
}) {
  const [activation, setActivation] = useState<ActivationInfo | null>(null);
  const [copiedField, setCopiedField] = useState<"token" | "link" | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resendMutation = useMutation<ActivationInfo, Error, number>({
    mutationFn: (userId) => membersApi.resendActivation(userId),
    onSuccess: (data) => {
      setActivation(data);
      setFormError(null);
      onResent();
      toast.success("激活令牌已重发，请立即复制并发送给成员");
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  useEffect(() => {
    if (!isOpen) return;
    setActivation(null);
    setCopiedField(null);
    setFormError(null);
    resendMutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, member?.id]);

  if (!member) return null;

  const activationLink = activation
    ? `${window.location.origin}/activate?token=${encodeURIComponent(activation.activation_token)}`
    : "";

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

  function handleClose() {
    if (resendMutation.isPending) return;
    onClose();
  }

  return (
    <AppModal
      isOpen={isOpen}
      onClose={handleClose}
      title={activation ? "激活令牌已重发" : "重发激活令牌"}
      description={`${member.display_name || member.username} · @${member.username}`}
      size="xl"
      isDismissable={!resendMutation.isPending}
      footer={
        activation ? (
          <Button variant="primary" size="sm" onClick={handleClose}>
            我已保存，关闭
          </Button>
        ) : (
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={handleClose}
              disabled={resendMutation.isPending}
            >
              取消
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={resendMutation.isPending}
              onClick={() => resendMutation.mutate(member.id)}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {resendMutation.isPending ? "重发中…" : "重发激活令牌"}
            </Button>
          </>
        )
      }
    >
      {activation ? (
        <div className="space-y-4 pb-1">
          <Notice tone="warning" compact title="新的激活令牌只显示这一次">
            此前未使用的激活令牌已立即失效。请复制下面的新令牌或激活链接发送给成员，关闭后无法再次查看。
          </Notice>

          <div className="rounded-[16px] border border-line bg-[#fbfbf9] p-4">
            <div className="flex items-center gap-3">
              <MemberAvatar member={member} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-ink">
                  {member.display_name || member.username}
                  <span className="ml-1.5 text-[11px] font-normal text-ink-muted">
                    @{member.username}
                  </span>
                </p>
                <p className="mt-0.5 truncate text-[11px] text-ink-muted">{member.email}</p>
              </div>
              <div className="flex shrink-0 flex-col items-end gap-1">
                <Badge tone="outline">{TENANT_ROLE_LABELS[member.role]}</Badge>
                <MemberStatusBadge status={member.status} />
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-medium text-ink-2">一次性激活令牌</p>
              <span className="font-mono text-[10px] text-ink-subtle">activation_token</span>
            </div>
            <div className="flex items-start gap-2 rounded-[14px] border border-line-strong bg-[#f7f7f4] p-3">
              <code className="min-w-0 flex-1 break-all font-mono text-[11px] leading-5 text-ink">
                {activation.activation_token}
              </code>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => handleCopy("token", activation.activation_token)}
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
              过期时间：<span className="font-mono text-ink-2">{formatDateTime(activation.expires_at)}</span>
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
      ) : (
        <div className="space-y-3.5 pb-1">
          <Notice tone="info" compact>
            将生成新的激活令牌与激活链接，并使该成员此前未使用的激活令牌立即失效。成员完成激活前状态保持“待激活”。
          </Notice>
          <div className="flex items-center gap-3 rounded-[16px] border border-line bg-[#fbfbf9] p-3.5">
            <MemberAvatar member={member} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-ink">
                {member.display_name || member.username}
                <span className="ml-1.5 text-[11px] font-normal text-ink-muted">
                  @{member.username}
                </span>
              </p>
              <p className="mt-0.5 truncate text-[11px] text-ink-muted">{member.email}</p>
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1">
              <Badge tone="outline">{TENANT_ROLE_LABELS[member.role]}</Badge>
              <MemberStatusBadge status={member.status} />
            </div>
          </div>
          {formError ? (
            <Notice tone="error" compact title="重发失败">
              {formError}
            </Notice>
          ) : null}
        </div>
      )}
    </AppModal>
  );
}

function EditMemberModal({
  member,
  isOpen,
  onClose,
  onUpdated,
}: {
  member: MemberInfo | null;
  isOpen: boolean;
  onClose: () => void;
  onUpdated: () => void;
}) {
  const currentUser = useRequiredUser();
  const [role, setRole] = useState<TenantRole>("customer");
  const [status, setStatus] = useState<"active" | "disabled">("active");
  const [formError, setFormError] = useState<string | null>(null);

  const updateMutation = useMutation<MemberInfo, Error, { userId: number; body: UpdateMemberRequest }>({
    mutationFn: ({ userId, body }) => membersApi.update(userId, body),
    onSuccess: () => {
      toast.success("成员信息已更新");
      onUpdated();
      onClose();
    },
    onError: (error) => {
      setFormError(getErrorMessage(error));
    },
  });

  useEffect(() => {
    if (!isOpen || !member) return;
    setRole(member.role);
    setStatus(member.status === "disabled" ? "disabled" : "active");
    setFormError(null);
    updateMutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, member]);

  if (!member) return null;

  const isSelf = member.id === currentUser.id;
  const isPending = member.status === "pending_activation";
  const originalStatus: "active" | "disabled" = member.status === "disabled" ? "disabled" : "active";
  const roleChanged = role !== member.role;
  const statusChanged = !isPending && !isSelf && status !== originalStatus;
  const hasChanges = roleChanged || statusChanged;
  const locked = isSelf;

  function handleSubmit() {
    if (!member || !hasChanges) return;
    setFormError(null);
    const body: UpdateMemberRequest = {};
    if (roleChanged) body.role = role;
    if (statusChanged) body.status = status;
    updateMutation.mutate({ userId: member.id, body });
  }

  return (
    <AppModal
      isOpen={isOpen}
      onClose={() => {
        if (updateMutation.isPending) return;
        onClose();
      }}
      title="调整成员"
      description={`${member.display_name || member.username} · @${member.username}`}
      size="lg"
      footer={
        <>
          <Button
            variant="secondary"
            size="sm"
            onClick={onClose}
            disabled={updateMutation.isPending}
          >
            取消
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSubmit}
            loading={updateMutation.isPending}
            disabled={!hasChanges || locked}
          >
            {updateMutation.isPending ? "保存中…" : "保存修改"}
          </Button>
        </>
      }
    >
      <div className="space-y-4 pb-1">
        <div className="flex items-center gap-3 rounded-[16px] border border-line bg-[#fbfbf9] p-3.5">
          <MemberAvatar member={member} />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-ink">
              {member.display_name || member.username}
              {isSelf ? <span className="ml-1.5 text-[10.5px] font-normal text-ink-muted">（当前账号）</span> : null}
            </p>
            <p className="mt-0.5 truncate text-[11px] text-ink-muted">{member.email}</p>
          </div>
          <MemberStatusBadge status={member.status} />
        </div>

        {locked ? (
          <Notice tone="info" compact>
            不能在这里调整自己的角色或停用自己，请由其他租户管理员操作。
          </Notice>
        ) : null}

        {isPending && !locked ? (
          <Notice tone="info" compact>
            待激活成员完成激活前无法调整状态；可以先调整角色，或关闭后在列表中重发激活令牌。
          </Notice>
        ) : null}

        <div className="grid gap-3.5 sm:grid-cols-2">
          <SelectField
            id="edit-member-role"
            label="角色"
            options={ROLE_OPTIONS}
            value={role}
            disabled={locked || updateMutation.isPending}
            onChange={(event) => {
              setRole(event.target.value as TenantRole);
              setFormError(null);
            }}
            hint="租户最后一个有效管理员不可被降级"
          />
          <SelectField
            id="edit-member-status"
            label="状态"
            options={EDIT_STATUS_OPTIONS}
            value={status}
            disabled={locked || isPending || updateMutation.isPending}
            onChange={(event) => {
              setStatus(event.target.value as "active" | "disabled");
              setFormError(null);
            }}
            hint={
              locked
                ? "不能停用自己"
                : isPending
                  ? "待激活成员暂无状态可调整"
                  : "停用后该成员令牌将在下一次请求时失效"
            }
          />
        </div>

        {formError ? (
          <Notice tone="error" compact title="保存失败">
            {formError}
          </Notice>
        ) : null}
      </div>
    </AppModal>
  );
}

export function MembersPage() {
  const currentUser = useRequiredUser();
  const queryClient = useQueryClient();
  const [roleTab, setRoleTab] = useState<TenantRole | "">("");
  const [status, setStatus] = useState<"" | "active" | "disabled">("");
  const [page, setPage] = useState(1);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<MemberInfo | null>(null);
  const [resendTarget, setResendTarget] = useState<MemberInfo | null>(null);

  const membersQuery = useQuery({
    queryKey: ["members", "list", { page, roleTab, status }],
    queryFn: ({ signal }) =>
      membersApi.list(
        {
          page,
          page_size: PAGE_SIZE,
          role: roleTab || undefined,
          status: status || undefined,
        },
        signal,
      ),
    placeholderData: keepPreviousData,
    retry: false,
  });

  function invalidateMembers() {
    void queryClient.invalidateQueries({ queryKey: ["members"] });
  }

  const data = membersQuery.data;
  const items = data?.items ?? [];

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="成员管理"
          description="管理当前租户的客户、售后坐席与租户管理员账号。成员只属于当前租户，角色与状态变更立即在服务端生效。"
          actions={
            <>
              <ScopeChip user={currentUser} />
              <Button
                variant="primary"
                size="md"
                onClick={() => setInviteOpen(true)}
                leftIcon={<UserPlus className="h-4 w-4" aria-hidden="true" />}
              >
                邀请成员
              </Button>
            </>
          }
        />

        <div className="surface-card mb-4 flex flex-wrap items-center justify-between gap-3 p-3.5">
          <div
            role="tablist"
            aria-label="按角色筛选成员"
            className="inline-flex flex-wrap gap-1 rounded-[13px] border border-line bg-[#fbfbf9] p-1"
          >
            {ROLE_TABS.map((tab) => {
              const active = roleTab === tab.value;
              return (
                <button
                  key={tab.value || "all"}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => {
                    setRoleTab(tab.value);
                    setPage(1);
                  }}
                  className={cn(
                    "h-8 rounded-[9px] border px-3 text-[11.5px] font-medium transition-colors",
                    active
                      ? "border-selected bg-selected text-white"
                      : "border-transparent text-ink-muted hover:bg-soft hover:text-ink",
                  )}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <SelectField
            id="members-status-filter"
            options={STATUS_FILTER_OPTIONS}
            value={status}
            wrapperClassName="w-[160px]"
            selectClassName="h-9 rounded-[11px] text-xs"
            onChange={(event) => {
              setStatus(event.target.value as "" | "active" | "disabled");
              setPage(1);
            }}
          />
        </div>

        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 px-0.5">
          <p className="text-xs text-ink-muted">
            当前筛选共{" "}
            <span className="font-mono font-semibold text-ink">{data?.total ?? 0}</span> 名成员
          </p>
          {membersQuery.isFetching && data ? (
            <span className="text-[10.5px] text-ink-subtle">正在刷新…</span>
          ) : null}
        </div>

        {membersQuery.isLoading ? (
          <div className="surface-card">
            <LoadingState label="正在加载成员列表…" />
          </div>
        ) : null}

        {membersQuery.isError ? (
          <ErrorState
            title="成员列表加载失败"
            message={getErrorMessage(membersQuery.error)}
            onRetry={() => void membersQuery.refetch()}
          />
        ) : null}

        {!membersQuery.isLoading && !membersQuery.isError && data ? (
          items.length === 0 ? (
            <EmptyState
              icon={<UsersRound />}
              title="没有符合条件的成员"
              description="可以切换角色或状态筛选，或邀请新的成员加入当前租户。"
              action={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setRoleTab("");
                    setStatus("");
                    setPage(1);
                  }}
                >
                  清空筛选
                </Button>
              }
            />
          ) : (
            <div className="surface-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="data-table min-w-[820px]">
                  <thead className="bg-[#fbfbf9]">
                    <tr>
                      <th className="pl-5">成员</th>
                      <th>角色</th>
                      <th>状态</th>
                      <th>创建时间</th>
                      <th className="pr-5 text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((member) => (
                      <tr key={member.id}>
                        <td className="pl-5">
                          <div className="flex items-center gap-2.5">
                            <MemberAvatar member={member} />
                            <div className="min-w-0">
                              <p className="flex items-center gap-1.5 text-[12.5px] font-semibold text-ink">
                                <span className="truncate">{member.display_name || member.username}</span>
                                {member.id === currentUser.id ? (
                                  <span className="shrink-0 rounded-full border border-line bg-soft px-1.5 py-0.5 text-[9.5px] font-normal text-ink-muted">
                                    当前账号
                                  </span>
                                ) : null}
                              </p>
                              <p className="mt-0.5 truncate text-[10.5px] text-ink-muted">
                                @{member.username} · {member.email}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td>
                          <Badge tone={member.role === "admin" ? "strong" : "outline"}>
                            {TENANT_ROLE_LABELS[member.role]}
                          </Badge>
                        </td>
                        <td>
                          <MemberStatusBadge status={member.status} />
                        </td>
                        <td>
                          <span className="whitespace-nowrap font-mono text-[10.5px] text-ink-muted">
                            {formatDateTime(member.created_at)}
                          </span>
                        </td>
                        <td className="pr-5 text-right">
                          <div className="flex flex-wrap items-center justify-end gap-1.5">
                            {member.status === "pending_activation" ? (
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => setResendTarget(member)}
                                leftIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />}
                                className="h-8 rounded-[9px] px-2.5 text-[11px]"
                              >
                                重发激活
                              </Button>
                            ) : null}
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => setEditTarget(member)}
                              className="h-8 rounded-[9px] px-2.5 text-[11px]"
                            >
                              调整
                            </Button>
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
                  itemLabel="人"
                />
              </div>
            </div>
          )
        ) : null}

        <p className="mt-4 px-1 text-[10.5px] leading-5 text-ink-subtle">
          成员列表不返回密码哈希、激活令牌或内部安全字段；激活令牌仅在创建或重发成功时显示一次，重发后旧令牌立即失效。
        </p>
      </PageContainer>

      <InviteMemberModal
        isOpen={inviteOpen}
        onClose={() => setInviteOpen(false)}
        onCreated={invalidateMembers}
      />

      <EditMemberModal
        member={editTarget}
        isOpen={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        onUpdated={invalidateMembers}
      />

      <ResendActivationModal
        member={resendTarget}
        isOpen={Boolean(resendTarget)}
        onClose={() => setResendTarget(null)}
        onResent={invalidateMembers}
      />
    </div>
  );
}
