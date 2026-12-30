import { Link, useLocation } from "react-router-dom";
import { ArrowLeft, Settings, ShieldOff } from "lucide-react";
import { defaultRouteForRole } from "@/api/demoAccounts";
import { Button } from "@/components/ui/Button";
import { PageContainer } from "@/components/ui/PageLayout";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { useRequiredUser } from "@/hooks/useRequiredUser";

export function ForbiddenPage() {
  const user = useRequiredUser();
  const location = useLocation();
  const attemptedPath =
    (location.state as { from?: string } | null)?.from ??
    (location.pathname !== "/forbidden" ? location.pathname : null);
  const homePath = defaultRouteForRole(user.role);

  return (
    <div className="flex h-full items-center justify-center overflow-y-auto">
      <PageContainer className="flex justify-center">
        <section className="surface-card w-full max-w-[560px] p-6 text-center sm:p-8">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-[18px] border border-line bg-soft text-ink">
            <ShieldOff className="h-6 w-6" strokeWidth={1.7} aria-hidden="true" />
          </span>
          <p className="mt-5 font-mono text-[11px] tracking-[0.12em] text-ink-subtle">403 · FORBIDDEN</p>
          <h1 className="mt-2 text-[24px] font-bold leading-tight tracking-[-0.04em] text-ink">
            当前账号无权访问此页面
          </h1>
          <p className="mx-auto mt-2.5 max-w-[42ch] text-[13px] leading-6 text-ink-muted">
            你的角色没有这个页面的入口。导航已按角色裁剪；如果通过地址直接访问，会被引导到这里。
          </p>

          <div className="mt-4 flex justify-center">
            <ScopeChip user={user} />
          </div>

          {attemptedPath ? (
            <p className="mt-3 break-all font-mono text-[10.5px] text-ink-subtle">
              尝试访问：{attemptedPath}
            </p>
          ) : null}

          <div className="mt-6 flex flex-wrap justify-center gap-2">
            <Link to={homePath}>
              <Button
                variant="primary"
                size="md"
                leftIcon={<ArrowLeft className="h-4 w-4" aria-hidden="true" />}
              >
                返回我的首页
              </Button>
            </Link>
            <Link to="/settings">
              <Button
                variant="secondary"
                size="md"
                leftIcon={<Settings className="h-4 w-4" aria-hidden="true" />}
              >
                查看账号权限
              </Button>
            </Link>
          </div>
        </section>
      </PageContainer>
    </div>
  );
}
