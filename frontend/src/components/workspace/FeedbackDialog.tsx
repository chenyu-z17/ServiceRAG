import { useEffect, useState } from "react";
import { Check } from "lucide-react";
import type { FeedbackReason } from "@/api/types";
import { AppModal } from "@/components/ui/AppModal";
import { Button } from "@/components/ui/Button";
import { TextAreaField } from "@/components/ui/TextField";
import { FEEDBACK_REASON_OPTIONS } from "@/lib/labels";
import { cn } from "@/lib/utils";

export function FeedbackDialog({
  isOpen,
  onClose,
  onSubmit,
  loading = false,
  initialReason = null,
  error = null,
}: {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (reason: FeedbackReason, comment: string) => void;
  loading?: boolean;
  initialReason?: FeedbackReason | null;
  error?: string | null;
}) {
  const [reason, setReason] = useState<FeedbackReason | null>(initialReason);
  const [comment, setComment] = useState("");
  const [reasonError, setReasonError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setReason(initialReason);
      setComment("");
      setReasonError(null);
    }
  }, [isOpen, initialReason]);

  function handleSubmit() {
    if (!reason) {
      setReasonError("请选择一个原因，帮助我们定位问题");
      return;
    }
    setReasonError(null);
    onSubmit(reason, comment.trim());
  }

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      title="反馈问题"
      description="反馈会关联本轮回答的 trace_id，仅用于质量分析。"
      size="lg"
      footer={
        <>
          <Button variant="secondary" size="sm" onClick={onClose} disabled={loading}>
            取消
          </Button>
          <Button variant="primary" size="sm" onClick={handleSubmit} loading={loading}>
            {loading ? "提交中…" : "提交反馈"}
          </Button>
        </>
      }
    >
      <div className="space-y-4 pb-1">
        <div className="space-y-2">
          <p className="text-xs font-medium text-ink-2">主要原因</p>
          <div className="grid gap-1.5 sm:grid-cols-2">
            {FEEDBACK_REASON_OPTIONS.map((option) => {
              const selected = reason === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => {
                    setReason(option.value);
                    setReasonError(null);
                  }}
                  className={cn(
                    "flex items-center justify-between gap-2 rounded-[12px] border px-3 py-2.5 text-left text-xs transition-colors",
                    selected
                      ? "border-selected bg-soft font-semibold text-ink"
                      : "border-line-strong bg-[#fbfbf9] text-ink-2 hover:border-selected-focus hover:bg-soft",
                  )}
                >
                  <span>{option.label}</span>
                  <span
                    className={cn(
                      "grid h-4 w-4 shrink-0 place-items-center rounded-full border",
                      selected ? "border-selected bg-selected text-white" : "border-line-strong",
                    )}
                    aria-hidden="true"
                  >
                    {selected ? <Check className="h-2.5 w-2.5" strokeWidth={3} /> : null}
                  </span>
                </button>
              );
            })}
          </div>
          {reasonError ? <p className="text-[11px] font-medium text-ink-2">{reasonError}</p> : null}
        </div>

        <TextAreaField
          id="feedback-comment"
          label="补充说明"
          labelExtra="选填 · 最多 1000 字"
          placeholder="例如：引用 2 的原文与回答中的结论不一致。"
          rows={4}
          maxLength={1000}
          value={comment}
          disabled={loading}
          onChange={(event) => setComment(event.target.value)}
          hint={`${comment.length}/1000`}
        />

        {error ? (
          <p role="alert" className="text-[11.5px] font-medium leading-5 text-ink-2">
            {error}
          </p>
        ) : null}
      </div>
    </AppModal>
  );
}
