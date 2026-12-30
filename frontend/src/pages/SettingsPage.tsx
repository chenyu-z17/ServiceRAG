import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent, ReactNode } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  Check,
  KeyRound,
  LockKeyhole,
  Save,
  ShieldCheck,
  Trash2,
  Upload,
  UserPen,
} from "lucide-react";
import { authApi } from "@/api/auth";
import { ROLE_LABELS } from "@/api/demoAccounts";
import { ApiError, getErrorMessage } from "@/api/errors";
import { clearProtectedImageCache } from "@/api/images";
import type {
  ChangePasswordRequest,
  UpdateProfileRequest,
  UserInfo,
  UserRole,
} from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { PageContainer, PageHeader } from "@/components/ui/PageLayout";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { TextField } from "@/components/ui/TextField";
import { UserAvatar } from "@/components/ui/UserAvatar";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { useAuthStore } from "@/stores/authStore";
import { useChatStore } from "@/stores/chatStore";
import { toast } from "@/stores/toastStore";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

interface PasswordErrors {
  oldPassword?: string;
  newPassword?: string;
  confirm?: string;
}

interface ProfileErrors {
  displayName?: string;
  email?: string;
}

const ROLE_CAPABILITIES: Record<UserRole, string[]> = {
  customer: [
    "问答工作台：提问、查看引用来源与相关图片、提交回答反馈",
    "检索范围由服务端按租户、角色与产品版本过滤",
    "不能访问检索调试、知识库管理、成员管理、评测与租户开通",
  ],
  agent: [
    "问答工作台：提问、查看引用来源与相关图片、提交回答反馈",
    "检索调试：查看父块、命中子块、分数与相关图片",
    "知识库：只读浏览文档与入库状态，不能上传或重新入库",
  ],
  admin: [
    "问答工作台与检索调试",
    "知识库：上传、删除、重新入库本租户 SOP / 历史工单，查看本租户文档详情并归档或恢复",
    "成员管理：邀请成员、调整角色与启停状态（受最后管理员保护），对待激活成员重发激活令牌",
  ],
  platform_admin: [
    "问答工作台：可跨租户检索并查看全部 active 文档与受保护图片",
    "知识库：上传、删除、重新入库全局产品文档 product_doc；对租户私有文档仅支持应急归档 / 恢复",
    "评测中心：发起离线评测并查看指标",
    "租户管理：开通租户、查看租户列表并启用或停用租户，发放一次性激活令牌",
  ],
};

function MetaItem({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-[14px] border border-line bg-[#fbfbf9] px-3.5 py-3">
      <dt className="text-[10.5px] text-ink-muted">{label}</dt>
      <dd className="mt-1 break-words text-xs font-medium text-ink">{children}</dd>
    </div>
  );
}

export function SettingsPage() {
  const user = useRequiredUser();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const setUser = useAuthStore((state) => state.setUser);
  const clearSession = useAuthStore((state) => state.clearSession);
  const [profileOpen, setProfileOpen] = useState(false);
  const [profileName, setProfileName] = useState(user.display_name ?? "");
  const [profileEmail, setProfileEmail] = useState(user.email);
  const [profileErrors, setProfileErrors] = useState<ProfileErrors>({});
  const [profileFormError, setProfileFormError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);
  const [avatarError, setAvatarError] = useState<string | null>(null);
  const avatarInputRef = useRef<HTMLInputElement>(null);

  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<PasswordErrors>({});
  const [formError, setFormError] = useState<string | null>(null);

  const displayName = user.display_name || user.username;
  const capabilities = ROLE_CAPABILITIES[user.role];

  const profileMutation = useMutation<UserInfo, Error, UpdateProfileRequest>({
    mutationFn: (payload) => authApi.updateProfile(payload),
    onSuccess: (updated) => {
      setUser(updated);
      setProfileName(updated.display_name ?? "");
      setProfileEmail(updated.email);
      setProfileErrors({});
      setProfileFormError(null);
      setProfileOpen(false);
      setProfileSuccess("个人资料已更新。");
      toast.success("个人资料已更新");
    },
    onError: (error) => {
      const nextErrors: ProfileErrors = {};
      if (error instanceof ApiError) {
        if (error.code === "USER_ALREADY_EXISTS") nextErrors.email = error.message;
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "display_name") nextErrors.displayName = issue.message;
          if (issue.field === "email") nextErrors.email = issue.message;
        });
      }
      setProfileErrors(nextErrors);
      setProfileSuccess(null);
      setProfileFormError(getErrorMessage(error));
    },
  });

  const avatarMutation = useMutation<UserInfo, Error, File>({
    mutationFn: (file) => authApi.uploadAvatar(file),
    onSuccess: (updated) => {
      setUser(updated);
      setAvatarError(null);
      toast.success("头像已更新");
    },
    onError: (error) => {
      setAvatarError(getErrorMessage(error));
    },
  });

  const deleteAvatarMutation = useMutation<UserInfo, Error, void>({
    mutationFn: () => authApi.deleteAvatar(),
    onSuccess: (updated) => {
      setUser(updated);
      setAvatarError(null);
      toast.success("头像已移除");
    },
    onError: (error) => {
      setAvatarError(getErrorMessage(error));
    },
  });

  const avatarPending = avatarMutation.isPending || deleteAvatarMutation.isPending;

  function handleAvatarChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setAvatarError(null);

    // 1. 前端预校验头像类型与 2 MB 大小上限，服务端仍会按文件魔数再次校验。
    const allowedTypes = ["image/png", "image/jpeg", "image/webp"];
    const extension = file.name.toLowerCase().split(".").pop() ?? "";
    const extensionAllowed = ["png", "jpg", "jpeg", "webp"].includes(extension);
    if (!allowedTypes.includes(file.type) && !(file.type === "" && extensionAllowed)) {
      setAvatarError("头像仅支持 PNG、JPEG 或 WebP 图片");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setAvatarError("头像图片不能超过 2 MB");
      return;
    }
    avatarMutation.mutate(file);
  }

  function handleOpenProfile() {
    // 每次打开弹窗都以当前登录用户的最新资料重置表单和错误状态。
    setProfileName(user.display_name ?? "");
    setProfileEmail(user.email);
    setProfileErrors({});
    setProfileFormError(null);
    setAvatarError(null);
    setProfileOpen(true);
  }

  function handleProfileSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProfileFormError(null);
    setProfileSuccess(null);

    const nextDisplayName = profileName.trim();
    const nextEmail = profileEmail.trim().toLowerCase();
    const nextErrors: ProfileErrors = {};
    if (nextDisplayName.length > 100) {
      nextErrors.displayName = "展示名称不能超过 100 个字符";
    }
    if (!nextEmail) {
      nextErrors.email = "请输入邮箱";
    } else if (nextEmail.length > 254 || !EMAIL_PATTERN.test(nextEmail)) {
      nextErrors.email = "邮箱格式不正确";
    }
    setProfileErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    const payload: UpdateProfileRequest = {};
    if (nextDisplayName !== (user.display_name ?? "").trim()) {
      payload.display_name = nextDisplayName || null;
    }
    if (nextEmail !== user.email.toLowerCase()) {
      payload.email = nextEmail;
    }
    if (Object.keys(payload).length === 0) {
      setProfileFormError("个人资料没有变化");
      return;
    }
    profileMutation.mutate(payload);
  }

  const profilePending = profileMutation.isPending;
  const hasProfileChanges =
    profileName.trim() !== (user.display_name ?? "").trim() ||
    profileEmail.trim().toLowerCase() !== user.email.toLowerCase();

  const changePasswordMutation = useMutation<null, Error, ChangePasswordRequest>({
    mutationFn: (payload) => authApi.changePassword(payload),
    onSuccess: () => {
      // 修改密码后服务端递增 token_version，当前及所有旧令牌均已失效，前端主动清理并回到登录页
      clearSession();
      clearProtectedImageCache();
      queryClient.clear();
      useChatStore.getState().clearAll();
      toast.success("密码已修改，请使用新密码重新登录");
      navigate("/login", { replace: true });
    },
    onError: (error) => {
      const nextErrors: PasswordErrors = {};
      if (error instanceof ApiError) {
        if (error.code === "INVALID_CREDENTIALS" && error.fieldErrors.length === 0) {
          nextErrors.oldPassword = error.message;
        }
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "old_password") nextErrors.oldPassword = issue.message;
          if (issue.field === "new_password") nextErrors.newPassword = issue.message;
        });
      }
      setErrors(nextErrors);
      setFormError(getErrorMessage(error));
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);

    const nextErrors: PasswordErrors = {};
    if (!oldPassword) nextErrors.oldPassword = "请输入当前密码";
    if (newPassword.length < 8 || newPassword.length > 128) {
      nextErrors.newPassword = "新密码长度需在 8~128 个字符之间";
    } else if (newPassword === oldPassword) {
      nextErrors.newPassword = "新密码不能与当前密码相同";
    }
    if (!confirm) {
      nextErrors.confirm = "请再次输入新密码";
    } else if (confirm !== newPassword) {
      nextErrors.confirm = "两次输入的新密码不一致";
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    changePasswordMutation.mutate({ old_password: oldPassword, new_password: newPassword });
  }

  const pending = changePasswordMutation.isPending;

  return (
    <div className="h-full overflow-y-auto">
      <PageContainer wide>
        <PageHeader
          title="账号设置"
          description="查看当前登录身份、租户与权限范围，修改展示名称、邮箱与登录密码。账号角色与租户由服务端签发，不能在前端修改。"
          actions={<ScopeChip user={user} />}
        />

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,430px)] lg:items-start">
          <div className="min-w-0 space-y-5">
            <section className="surface-card p-4 sm:p-5" aria-label="账号信息">
              <div className="flex flex-wrap items-center gap-3.5 border-b border-line pb-4">
                <UserAvatar
                  avatarUrl={user.avatar_url}
                  name={displayName}
                  className="h-12 w-12 border border-line bg-soft text-lg font-semibold text-ink"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="truncate text-lg font-bold tracking-[-0.03em] text-ink">
                      {displayName}
                    </h2>
                    <Badge tone="strong">{ROLE_LABELS[user.role]}</Badge>
                  </div>
                  <p className="mt-0.5 truncate text-[11.5px] text-ink-muted">
                    @{user.username} · {user.email}
                  </p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleOpenProfile}
                  leftIcon={<UserPen className="h-3.5 w-3.5" aria-hidden="true" />}
                >
                  编辑个人信息
                </Button>
              </div>

              {profileSuccess ? (
                <Notice tone="success" compact className="mt-3.5">
                  {profileSuccess}
                </Notice>
              ) : null}

              <dl className="mt-4 grid gap-2.5 sm:grid-cols-2">
                <MetaItem label="用户 ID">
                  <span className="font-mono">#{user.id}</span>
                </MetaItem>
                <MetaItem label="用户名 username">
                  <span className="font-mono">{user.username}</span>
                </MetaItem>
                <MetaItem label="展示名称 display_name">{user.display_name || "未设置"}</MetaItem>
                <MetaItem label="邮箱 email">{user.email}</MetaItem>
                <MetaItem label="租户 tenant_id">
                  <span className="font-mono">{user.tenant_id}</span>
                </MetaItem>
                <MetaItem label="角色 role">
                  <span className="font-mono text-[11.5px]">
                    {user.role} · {ROLE_LABELS[user.role]}
                  </span>
                </MetaItem>
                <MetaItem label="可用产品版本 editions">
                  <span className="flex flex-wrap gap-1.5">
                    {user.editions.map((edition) => (
                      <Badge key={edition} tone="outline">
                        {edition === "cloud" ? "Cloud" : "Self-host"}
                      </Badge>
                    ))}
                  </span>
                </MetaItem>
                <MetaItem label="账号权限来源">JWT + 服务端 AccessScope</MetaItem>
              </dl>
            </section>

            <section className="surface-card p-4 sm:p-5" aria-label="当前权限范围">
              <div className="flex items-center gap-2 border-b border-line pb-3.5">
                <span className="grid h-8 w-8 place-items-center rounded-[10px] border border-line bg-soft text-ink">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">当前权限范围</h2>
                  <p className="mt-0.5 text-[10.5px] text-ink-muted">
                    页面导航按角色裁剪，接口权限始终由后端校验
                  </p>
                </div>
              </div>

              <div className="mt-4">
                <ScopeChip user={user} />
              </div>

              <ul className="mt-4 space-y-2.5">
                {capabilities.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-[12px] leading-6 text-ink-2">
                    <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full border border-selected bg-selected text-white">
                      <Check className="h-2.5 w-2.5" strokeWidth={3} aria-hidden="true" />
                    </span>
                    <span>{item}</span>
                  </li>
                ))}
              </ul>

              <Notice tone="info" compact className="mt-4">
                用户只属于一个租户，因此不提供租户切换器。所有检索、问答与图片请求都会由服务端按当前账号的
                tenant_id、role 与 editions 重新计算可见范围。
              </Notice>
            </section>
          </div>

          <div className="min-w-0 space-y-5">
            <section className="surface-card p-4 sm:p-5" aria-label="修改密码">
              <div className="flex items-center gap-2">
                <span className="grid h-8 w-8 place-items-center rounded-[10px] border border-line bg-soft text-ink">
                  <LockKeyhole className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">修改密码</h2>
                  <p className="mt-0.5 text-[10.5px] text-ink-muted">
                    需要验证当前密码；新密码长度至少 8 位、最多 128 位，修改后需重新登录
                  </p>
                </div>
              </div>

              <form onSubmit={handleSubmit} noValidate className="mt-4 space-y-4">
                <TextField
                  id="settings-old-password"
                  label="当前密码"
                  type="password"
                  autoComplete="current-password"
                  placeholder="输入当前登录密码"
                  maxLength={128}
                  value={oldPassword}
                  disabled={pending}
                  startIcon={<KeyRound aria-hidden="true" />}
                  error={errors.oldPassword}
                  onChange={(event) => {
                    setOldPassword(event.target.value);
                    if (errors.oldPassword) setErrors((prev) => ({ ...prev, oldPassword: undefined }));
                    setFormError(null);
                  }}
                />
                <TextField
                  id="settings-new-password"
                  label="新密码"
                  type="password"
                  autoComplete="new-password"
                  placeholder="至少 8 个字符"
                  maxLength={128}
                  value={newPassword}
                  disabled={pending}
                  startIcon={<LockKeyhole aria-hidden="true" />}
                  error={errors.newPassword}
                  onChange={(event) => {
                    setNewPassword(event.target.value);
                    if (errors.newPassword) setErrors((prev) => ({ ...prev, newPassword: undefined }));
                    setFormError(null);
                  }}
                />
                <TextField
                  id="settings-confirm-password"
                  label="确认新密码"
                  type="password"
                  autoComplete="new-password"
                  placeholder="再次输入新密码"
                  maxLength={128}
                  value={confirm}
                  disabled={pending}
                  error={errors.confirm}
                  onChange={(event) => {
                    setConfirm(event.target.value);
                    if (errors.confirm) setErrors((prev) => ({ ...prev, confirm: undefined }));
                    setFormError(null);
                  }}
                />

                {formError ? (
                  <Notice tone="error" compact title="修改失败">
                    {formError}
                  </Notice>
                ) : null}

                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  fullWidth
                  loading={pending}
                  leftIcon={<KeyRound className="h-4 w-4" aria-hidden="true" />}
                >
                  {pending ? "提交中…" : "更新密码"}
                </Button>
              </form>

              <p className="mt-3.5 text-[10.5px] leading-5 text-ink-subtle">
                当前密码错误不会让你退出登录，只会提示校验失败。修改成功后请使用新密码进行下一次登录。
              </p>
            </section>

          </div>
        </div>

        <AppModal
          isOpen={profileOpen}
          onClose={() => {
            if (!profilePending && !avatarPending) setProfileOpen(false);
          }}
          title="编辑个人信息"
          description="修改展示名称与登录邮箱；用户名、角色与所属租户不可修改"
          size="md"
          isDismissable={!profilePending && !avatarPending}
          footer={
            <>
              <Button
                variant="secondary"
                size="sm"
                disabled={profilePending || avatarPending}
                onClick={() => setProfileOpen(false)}
              >
                取消
              </Button>
              <Button
                type="submit"
                form="profile-form"
                variant="primary"
                size="sm"
                loading={profilePending}
                disabled={!hasProfileChanges}
                leftIcon={<Save className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                {profilePending ? "保存中…" : "保存资料"}
              </Button>
            </>
          }
        >
          <div className="flex items-center gap-3.5 rounded-[14px] border border-line bg-[#fbfbf9] p-3">
            <UserAvatar
              avatarUrl={user.avatar_url}
              name={displayName}
              className="h-14 w-14 border border-line bg-soft text-base font-semibold text-ink"
            />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-ink">头像</p>
              <p className="mt-0.5 text-[10.5px] leading-5 text-ink-muted">
                支持 PNG / JPEG / WebP，最大 2 MB；上传后立即生效，仅本人可见
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-1.5">
              <input
                ref={avatarInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="hidden"
                onChange={handleAvatarChange}
              />
              <Button
                variant="secondary"
                size="sm"
                loading={avatarMutation.isPending}
                disabled={avatarPending}
                onClick={() => avatarInputRef.current?.click()}
                leftIcon={<Upload className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                上传头像
              </Button>
              {user.avatar_url ? (
                <Button
                  variant="ghost"
                  size="sm"
                  loading={deleteAvatarMutation.isPending}
                  disabled={avatarPending}
                  onClick={() => deleteAvatarMutation.mutate()}
                  leftIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden="true" />}
                >
                  移除
                </Button>
              ) : null}
            </div>
          </div>

          {avatarError ? (
            <Notice tone="error" compact className="mt-3">
              {avatarError}
            </Notice>
          ) : null}

          <form id="profile-form" onSubmit={handleProfileSubmit} noValidate className="mt-4 space-y-4 pb-2">
            <TextField
              id="settings-username"
              label="用户名"
              labelExtra="不可修改"
              value={user.username}
              disabled
              fieldClassName="font-mono text-[13px]"
            />
            <TextField
              id="settings-display-name"
              label="展示名称"
              labelExtra="选填"
              placeholder="留空则显示用户名"
              autoComplete="name"
              maxLength={100}
              value={profileName}
              disabled={profilePending}
              error={profileErrors.displayName}
              hint="最长 100 个字符；留空保存后使用用户名作为展示名称"
              onChange={(event) => {
                setProfileName(event.target.value);
                if (profileErrors.displayName) {
                  setProfileErrors((prev) => ({ ...prev, displayName: undefined }));
                }
                setProfileFormError(null);
              }}
            />
            <TextField
              id="settings-email"
              label="邮箱"
              type="email"
              autoComplete="email"
              placeholder="name@example.com"
              maxLength={254}
              value={profileEmail}
              disabled={profilePending}
              error={profileErrors.email}
              hint="邮箱可用于登录，修改后请使用新邮箱或原用户名登录"
              onChange={(event) => {
                setProfileEmail(event.target.value);
                if (profileErrors.email) {
                  setProfileErrors((prev) => ({ ...prev, email: undefined }));
                }
                setProfileFormError(null);
              }}
            />

            {profileFormError ? (
              <Notice tone="error" compact title="保存失败">
                {profileFormError}
              </Notice>
            ) : null}
          </form>
        </AppModal>
      </PageContainer>
    </div>
  );
}
