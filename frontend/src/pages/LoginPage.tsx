import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import {
  ArrowRight,
  Eye,
  EyeOff,
  KeyRound,
  UserRound,
} from "lucide-react";
import { authApi } from "@/api/auth";
import { ApiError, getErrorMessage } from "@/api/errors";
import type { AuthData } from "@/api/types";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { TextField } from "@/components/ui/TextField";
import { useCompleteAuth } from "@/hooks/useCompleteAuth";

interface FieldErrors {
  username?: string;
  password?: string;
}

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const completeAuth = useCompleteAuth();
  const expired = searchParams.get("expired") === "1";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);

  const loginMutation = useMutation<AuthData, Error, { username: string; password: string }>({
    mutationFn: (payload) => authApi.login(payload),
    onSuccess: (data) => {
      completeAuth(data);
    },
    onError: (error) => {
      const nextErrors: FieldErrors = {};
      if (error instanceof ApiError) {
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "username") nextErrors.username = issue.message;
          if (issue.field === "password") nextErrors.password = issue.message;
        });
      }
      setErrors(nextErrors);
      setFormError(getErrorMessage(error));
    },
  });

  function validate(): boolean {
    const nextErrors: FieldErrors = {};
    if (!username.trim()) nextErrors.username = "请输入用户名或邮箱";
    if (!password) nextErrors.password = "请输入密码";
    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!validate()) return;
    loginMutation.mutate({ username: username.trim(), password });
  }

  const isPending = loginMutation.isPending;

  return (
    <AuthLayout footerNote="新账号默认以客户身份加入默认租户，如需更高权限请联系管理员。">
      <div>
        <div>
          <h2 className="text-[21px] font-bold tracking-[-0.03em] text-ink">欢迎回来</h2>
          <p className="mt-1 text-[13px] text-ink-muted">
            登录后按账号解析租户、角色与版本范围。
          </p>
        </div>

        {expired ? (
          <Notice tone="info" compact className="mt-4">
            登录状态已过期，请重新登录。
          </Notice>
        ) : null}

        <form className="mt-5 space-y-4" onSubmit={handleSubmit} noValidate>
          <TextField
            id="login-username"
            label="工作账号"
            labelExtra="用户名或邮箱"
            placeholder="请输入用户名或邮箱"
            autoComplete="username"
            maxLength={254}
            value={username}
            disabled={isPending}
            startIcon={<UserRound aria-hidden="true" />}
            error={errors.username}
            onChange={(event) => {
              setUsername(event.target.value);
              if (errors.username) setErrors((prev) => ({ ...prev, username: undefined }));
            }}
          />
          <TextField
            id="login-password"
            label="密码"
            type={showPassword ? "text" : "password"}
            placeholder="请输入登录密码"
            autoComplete="current-password"
            maxLength={128}
            value={password}
            disabled={isPending}
            startIcon={<KeyRound aria-hidden="true" />}
            error={errors.password}
            onChange={(event) => {
              setPassword(event.target.value);
              if (errors.password) setErrors((prev) => ({ ...prev, password: undefined }));
            }}
            endContent={
              <button
                type="button"
                onClick={() => setShowPassword((value) => !value)}
                aria-label={showPassword ? "隐藏密码" : "显示密码"}
                className="grid h-7 w-7 place-items-center rounded-lg text-ink-muted transition-colors hover:bg-soft hover:text-ink"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            }
          />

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
            {isPending ? "登录中…" : "进入工作台"}
          </Button>
        </form>

        <div className="mt-5 flex items-center justify-between gap-3 border-t border-line pt-4 text-xs text-ink-muted">
          <Link
            to="/register"
            className="font-medium text-ink-2 underline decoration-line-strong underline-offset-4 transition-colors hover:text-ink hover:decoration-ink"
          >
            创建新账号
          </Link>
          <Link
            to="/activate"
            className="font-medium text-ink-2 underline decoration-line-strong underline-offset-4 transition-colors hover:text-ink hover:decoration-ink"
          >
            使用激活令牌
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
