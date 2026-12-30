import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, KeyRound, Ticket } from "lucide-react";
import { authApi } from "@/api/auth";
import { ApiError, getErrorMessage } from "@/api/errors";
import type { ActivateRequest, AuthData } from "@/api/types";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { TextField } from "@/components/ui/TextField";
import { useCompleteAuth } from "@/hooks/useCompleteAuth";
import { toast } from "@/stores/toastStore";

interface ActivateErrors {
  token?: string;
  password?: string;
  confirm?: string;
}

export function ActivatePage() {
  const [searchParams] = useSearchParams();
  const completeAuth = useCompleteAuth();
  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<ActivateErrors>({});
  const [formError, setFormError] = useState<string | null>(null);

  const activateMutation = useMutation<AuthData, Error, ActivateRequest>({
    mutationFn: (payload) => authApi.activate(payload),
    onSuccess: (data) => {
      toast.success("账号已激活，已自动登录");
      completeAuth(data);
    },
    onError: (error) => {
      const nextErrors: ActivateErrors = {};
      if (error instanceof ApiError) {
        if (error.code === "INVALID_ACTIVATION_TOKEN") {
          nextErrors.token = error.message;
        }
        error.fieldErrors.forEach((issue) => {
          if (issue.field === "activation_token") nextErrors.token = issue.message;
          if (issue.field === "new_password") nextErrors.password = issue.message;
        });
      }
      setErrors(nextErrors);
      setFormError(getErrorMessage(error));
    },
  });

  function validate(): ActivateErrors {
    const next: ActivateErrors = {};
    if (!token.trim()) next.token = "请输入激活令牌";
    if (password.length < 8 || password.length > 128) {
      next.password = "新密码长度需在 8~128 个字符之间";
    }
    if (!confirm) {
      next.confirm = "请再次输入新密码";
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
    activateMutation.mutate({ activation_token: token.trim(), new_password: password });
  }

  const isPending = activateMutation.isPending;

  return (
    <AuthLayout>
      <div>
        <h2 className="text-[21px] font-bold tracking-[-0.03em] text-ink">激活账号</h2>
        <p className="mt-1 text-[13px] text-ink-muted">
          使用管理员发放的一次性激活令牌设置新密码。
        </p>

        <Notice tone="info" compact className="mt-4">
          激活令牌只能使用一次并有过期时间。激活成功后直接进入工作台。
        </Notice>

        <form className="mt-5 space-y-4" onSubmit={handleSubmit} noValidate>
          <TextField
            id="activate-token"
            label="激活令牌"
            labelExtra="activation_token"
            placeholder="粘贴激活令牌，或通过激活链接自动填入"
            value={token}
            disabled={isPending}
            startIcon={<Ticket aria-hidden="true" />}
            error={errors.token}
            onChange={(event) => {
              setToken(event.target.value);
              if (errors.token) setErrors((prev) => ({ ...prev, token: undefined }));
            }}
            fieldClassName="font-mono text-[12px]"
          />
          <TextField
            id="activate-password"
            label="新密码"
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
            id="activate-confirm"
            label="确认新密码"
            type="password"
            placeholder="再次输入新密码"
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
            {isPending ? "激活中…" : "激活并进入工作台"}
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
