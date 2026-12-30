import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useToastStore } from "@/stores/toastStore";
import type { ToastTone } from "@/stores/toastStore";

const ICONS: Record<ToastTone, typeof Info> = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
};

export function ToastHost() {
  const toasts = useToastStore((state) => state.toasts);
  const dismiss = useToastStore((state) => state.dismiss);

  if (toasts.length === 0) return null;

  return (
    <div
      className="pointer-events-none fixed inset-x-0 bottom-6 z-[90] flex flex-col items-center gap-2 px-4"
      aria-live="polite"
      role="region"
      aria-label="通知"
    >
      {toasts.map((item) => {
        const Icon = ICONS[item.tone];
        return (
          <div
            key={item.id}
            role="status"
            className="pointer-events-auto flex max-w-[min(92vw,480px)] items-start gap-2.5 rounded-[14px] border border-[#3a3a35] bg-[#181816] px-4 py-2.5 text-xs leading-5 text-white shadow-lift"
          >
            <Icon className="mt-0.5 h-4 w-4 shrink-0 text-white" aria-hidden="true" />
            <span className="min-w-0 flex-1">{item.message}</span>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="关闭通知"
              className="mt-0.5 rounded p-0.5 text-white/60 transition-colors hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
