import { useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, KeyRound, Mail, UserRound } from "lucide-react";
import { authApi } from "@/api/auth";
import { ApiError, getErrorMessage } from "@/api/errors";
import type { AuthData, RegisterRequest } from "@/api/types";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { TextField } from "@/components/ui/TextField";
import { useCompleteAuth } from "@/hooks/useCompleteAuth";
import { toast } from "@/stores/toastStore";

interface RegisterErrors {
  username?: string;
  email?: string;
  password?: string;
  confirm?: string;
}

const USERNAME_PATTERN = /^[a-z0-9][a-z0-9_.-]{2,79}$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function RegisterPage() {
  const completeAuth = useCompleteAuth();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<RegisterErrors>({});
  const [formError, setFormError] = useState<string | null>(null);

  const registerMutation = useMutation<AuthData, Error, RegisterRequest>({
    mutationFn: (payload) => authApi.register(payload),
    onSuccess: (data) => {
      toast.success("账号已创建，并已自动登录");
      completeAuth(data);
    },
    onError: (error) => {
      const nextErrors: RegisterErrors = {};
      if (error instanceof ApiError) {
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "username") nextErrors.username = issue.message;
          if (issue.field === "email") nextErrors.email = issue.message;
          if (issue.field === "password") nextErrors.password = issue.message;
        });
      }
      setErrors(nextErrors);
      setFormError(getErrorMessage(error));
    },
  });

  function validate(): RegisterErrors {
    const next: RegisterErrors = {};
    const normalizedUsername = username.trim().toLowerCase();
    if (!normalizedUsername) {
      next.username = "请输入用户名";
    } else if (!USERNAME_PATTERN.test(normalizedUsername)) {
      next.username = "需为 3~80 位小写字母、数字、下划线、点或连字符，且以字母或数字开头";
    }
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail) {
      next.email = "请输入邮箱";
    } else if (!EMAIL_PATTERN.test(normalizedEmail)) {
      next.email = "邮箱格式不正确";
    }
    if (password.length < 8 || password.length > 128) {
      next.password = "密码长度需在 8~128 个字符之间";
    }
    if (!confirm) {
      next.confirm = "请再次输入密码";
    } else if (confirm !== password) {
      next.confirm = "两次输入的密码不一致";
    }
    return next;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    registerMutation.mutate({
      username: username.trim().toLowerCase(),
      email: email.trim().toLowerCase(),
      password,
    });
  }

  const isPending = registerMutation.isPending;

  return (
    <AuthLayout>
      <div>
        <h2 className="text-[21px] font-bold tracking-[-0.03em] text-ink">创建账号</h2>
        <p className="mt-1 text-[13px] text-ink-muted">
          公开注册固定加入默认租户，角色为 customer。
        </p>

        <Notice tone="info" compact className="mt-4">
          不需要也不允许提交角色或租户字段，权限范围由服务端统一设置。
        </Notice>

        <form className="mt-5 space-y-4" onSubmit={handleSubmit} noValidate>
          <TextField
            id="register-username"
            label="用户名"
            labelExtra="登录账号"
            placeholder="例如 new-user"
            autoComplete="username"
            maxLength={80}
            value={username}
            disabled={isPending}
            startIcon={<UserRound aria-hidden="true" />}
            error={errors.username}
            hint="3~80 位小写字母、数字、下划线、点或连字符"
            onChange={(event) => {
              setUsername(event.target.value);
              if (errors.username) setErrors((prev) => ({ ...prev, username: undefined }));
            }}
          />
          <TextField
            id="register-email"
            label="邮箱"
            type="email"
            placeholder="new-user@example.com"
            autoComplete="email"
            maxLength={254}
            value={email}
            disabled={isPending}
            startIcon={<Mail aria-hidden="true" />}
            error={errors.email}
            onChange={(event) => {
              setEmail(event.target.value);
              if (errors.email) setErrors((prev) => ({ ...prev, email: undefined }));
            }}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              id="register-password"
              label="密码"
              type="password"
              placeholder="至少 8 个字符"
              autoComplete="new-password"
              maxLength={128}
              value={password}
              disabled={isPending}
              startIcon={<KeyRound aria-hidden="true" />}
              error={errors.password}
              onChange={(event) => {
                setPassword(event.target.value);
                if (errors.password) setErrors((prev) => ({ ...prev, password: undefined }));
              }}
            />
            <TextField
              id="register-confirm"
              label="确认密码"
              type="password"
              placeholder="再次输入密码"
              autoComplete="new-password"
              maxLength={128}
              value={confirm}
              disabled={isPending}
              error={errors.confirm}
              onChange={(event) => {
                setConfirm(event.target.value);
                if (errors.confirm) setErrors((prev) => ({ ...prev, confirm: undefined }));
              }}
            />
          </div>

          {formError ? (
            <Notice tone="error" compact>
              {formError}
            </Notice>
          ) : null}

          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            loading={isPending}
            rightIcon={<ArrowRight className="h-4 w-4" aria-hidden="true" />}
          >
            {isPending ? "创建中…" : "创建账号"}
          </Button>
        </form>

        <p className="mt-5 border-t border-line pt-4 text-center text-xs text-ink-muted">
          已有账号？{" "}
          <Link
            to="/login"
            className="font-medium text-ink-2 underline decoration-line-strong underline-offset-4 transition-colors hover:text-ink hover:decoration-ink"
          >
            返回登录
          </Link>
        </p>
      </div>
    </AuthLayout>
  );
}
