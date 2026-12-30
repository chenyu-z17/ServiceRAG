import type { ReactNode } from "react";
import { FileText, Layers, ShieldCheck, Sparkles } from "lucide-react";

const HERO_POINTS = [
  { icon: ShieldCheck, label: "租户级 ACL 隔离" },
  { icon: Layers, label: "混合检索 + 重排" },
  { icon: FileText, label: "原文与图片可回查" },
];

export function AuthLayout({
  children,
  footerNote,
}: {
  children: ReactNode;
  footerNote?: ReactNode;
}) {
  return (
    <div className="min-h-dvh overflow-auto bg-canvas">
      <div className="mx-auto grid min-h-dvh max-w-[1480px] min-[940px]:grid-cols-[minmax(0,1.06fr)_minmax(430px,0.94fr)]">
        <section className="flex min-w-0 flex-col justify-between px-5 pb-7 pt-7 sm:px-8 min-[940px]:px-12 min-[940px]:pb-12 min-[940px]:pt-12 xl:px-20">
          <div className="inline-flex items-center gap-2.5 self-start text-[17px] font-bold tracking-[-0.025em] text-ink">
            <img
              src="/logo-mark-mono.svg"
              alt=""
              width={36}
              height={36}
              className="h-9 w-9 rounded-[10px]"
            />
            <span>ServiceRAG</span>
            <span className="border-l border-line-strong pl-2.5 text-xs font-medium text-ink-muted">
              售后知识中枢
            </span>
          </div>

          <div className="my-auto max-w-[620px] py-10 min-[940px]:py-14">
            <span className="inline-flex items-center gap-2 rounded-full border border-line-strong bg-panel py-1.5 pl-2 pr-3 text-xs text-ink-2">
              <span className="grid h-5 w-5 place-items-center rounded-full bg-soft text-ink">
                <Sparkles className="h-3 w-3" aria-hidden="true" />
              </span>
              证据先行的多租户知识助手
            </span>
            <h1 className="mt-5 text-[clamp(36px,5vw,66px)] font-bold leading-[1.08] tracking-[-0.055em] text-ink">
              每个答案，
              <br />
              都回到
              <span className="underline decoration-line-strong decoration-2 underline-offset-[9px]">
                证据本身。
              </span>
            </h1>
            <p className="mt-5 max-w-[42ch] text-[15px] leading-[1.85] text-ink-muted">
              把产品文档、内部 SOP 与历史工单汇成一条可追溯的证据链。租户与角色决定它能看见什么，而不是交给模型猜测。
            </p>
            <div className="mt-7 flex flex-wrap gap-2.5">
              {HERO_POINTS.map(({ icon: Icon, label }) => (
                <span
                  key={label}
                  className="inline-flex items-center gap-2 rounded-[12px] border border-line bg-panel px-3 py-2 text-xs text-ink-2"
                >
                  <Icon className="h-4 w-4 text-ink" aria-hidden="true" />
                  {label}
                </span>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4 text-xs text-ink-muted">
            <span>{footerNote ?? "公开注册只加入默认租户，角色固定为 customer。"}</span>
          </div>
        </section>

        <section className="flex min-w-0 items-center justify-center border-t border-line px-4 py-7 sm:px-7 min-[940px]:border-l min-[940px]:border-t-0 min-[940px]:px-10">
          <div className="w-full max-w-[430px] rounded-[28px] border border-line bg-panel p-5 shadow-[0_24px_60px_rgba(24,24,22,0.08)] sm:p-8">
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}
