import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, House } from "lucide-react";
import { defaultRouteForRole } from "@/api/demoAccounts";
import { Button } from "@/components/ui/Button";
import { useAuthStore } from "@/stores/authStore";

export function NotFoundPage() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const token = useAuthStore((state) => state.accessToken);
  const homePath = user && token ? defaultRouteForRole(user.role) : "/login";

  return (
    <div className="grid min-h-dvh place-items-center bg-canvas px-4 py-10">
      <section className="w-full max-w-[520px] rounded-[26px] border border-line bg-panel p-6 text-center shadow-soft sm:p-8">
        <img
          src="/logo-mark-mono.svg"
          alt=""
          width={40}
          height={40}
          className="mx-auto h-10 w-10 rounded-[11px]"
        />
        <p className="mt-5 font-mono text-[11px] tracking-[0.12em] text-ink-subtle">404 · NOT FOUND</p>
        <h1 className="mt-2 text-[24px] font-bold leading-tight tracking-[-0.04em] text-ink">
          页面不存在
        </h1>
        <p className="mx-auto mt-2.5 max-w-[40ch] text-[13px] leading-6 text-ink-muted">
          你访问的地址可能已调整或输入有误。可以返回上一页，或回到 ServiceRAG 的入口。
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Button
            variant="secondary"
            size="md"
            onClick={() => navigate(-1)}
            leftIcon={<ArrowLeft className="h-4 w-4" aria-hidden="true" />}
          >
            返回上一页
          </Button>
          <Link to={homePath}>
            <Button
              variant="primary"
              size="md"
              leftIcon={<House className="h-4 w-4" aria-hidden="true" />}
            >
              {user && token ? "返回首页" : "去登录"}
            </Button>
          </Link>
        </div>
      </section>
    </div>
  );
}
