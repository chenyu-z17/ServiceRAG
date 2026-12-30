import { useState } from "react";
import type { ReactNode } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  BookOpen,
  Check,
  Copy,
  RotateCcw,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { feedbackApi } from "@/api/feedback";
import { getErrorMessage } from "@/api/errors";
import type {
  Citation,
  FeedbackReason,
  FeedbackRequest,
  FeedbackResponse,
} from "@/api/types";
import { AnswerContent } from "@/components/workspace/AnswerContent";
import { FeedbackDialog } from "@/components/workspace/FeedbackDialog";
import { SourceBadge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import {
  FEEDBACK_REASON_OPTIONS,
  REFUSAL_REASON_LABELS,
} from "@/lib/labels";
import {
  cn,
  copyText,
  formatClock,
  truncate,
  userStorageKey,
} from "@/lib/utils";
import type { ChatTurn } from "@/stores/chatStore";
import { useChatStore } from "@/stores/chatStore";
import { toast } from "@/stores/toastStore";

function FeedbackButton({
  active,
  disabled,
  label,
  onClick,
  children,
}: {
  active: boolean;
  disabled: boolean;
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "inline-flex h-7 items-center gap-1 rounded-[8px] border px-2 text-[10.5px] transition-colors disabled:cursor-not-allowed disabled:opacity-55",
        active
          ? "border-selected bg-selected text-white"
          : "border-transparent text-ink-muted hover:border-line-strong hover:bg-panel hover:text-ink",
      )}
    >
      {children}
      <span>{label}</span>
    </button>
  );
}

export function UserTurn({ turn }: { turn: ChatTurn }) {
  return (
    <article className="flex justify-end">
      <div className="max-w-[min(88%,680px)]">
        <div className="rounded-[20px] rounded-br-[8px] border border-line bg-soft px-4 py-3 text-[13.5px] leading-[1.75] text-ink">
          <p className="whitespace-pre-wrap break-words">{turn.content}</p>
        </div>
        <p className="mt-1.5 pr-1 text-right font-mono text-[10px] text-ink-subtle">
          {formatClock(turn.createdAt)}
        </p>
      </div>
    </article>
  );
}

export function AssistantTurn({
  turn,
  sessionId,
  activeCitation,
  onCitationClick,
  onRetry,
}: {
  turn: ChatTurn;
  sessionId: string;
  activeCitation: number | null;
  onCitationClick: (index: number) => void;
  onRetry: () => void;
}) {
  const user = useRequiredUser();
  const userKey = userStorageKey(user);
  const setTurnFeedback = useChatStore((state) => state.setTurnFeedback);
  const [copied, setCopied] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);

  const citations: Citation[] = turn.citations ?? [];
  const isStreaming = turn.status === "streaming";
  const hasTrace = Boolean(turn.traceId);
  const feedbackReasonLabel = turn.feedbackReason
    ? FEEDBACK_REASON_OPTIONS.find((item) => item.value === turn.feedbackReason)?.label
    : null;

  const feedbackMutation = useMutation<FeedbackResponse, Error, FeedbackRequest>({
    mutationFn: (payload) => feedbackApi.submit(payload),
    onSuccess: (_response, variables) => {
      setTurnFeedback(
        userKey,
        sessionId,
        turn.id,
        variables.rating,
        variables.reason ?? null,
      );
      setFeedbackOpen(false);
      toast.success(variables.rating === "up" ? "已记录正向反馈" : "已记录反馈，谢谢你的补充");
    },
    onError: (error) => {
      toast.error(getErrorMessage(error));
    },
  });

  async function handleCopy() {
    const ok = await copyText(turn.content);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }
  }

  function handleUp() {
    if (!turn.traceId || feedbackMutation.isPending || turn.feedback === "up") return;
    feedbackMutation.mutate({ trace_id: turn.traceId, rating: "up" });
  }

  function handleOpenDown() {
    if (!turn.traceId || feedbackMutation.isPending) return;
    feedbackMutation.reset();
    setFeedbackOpen(true);
  }

  function handleDownSubmit(reason: FeedbackReason, comment: string) {
    if (!turn.traceId) return;
    feedbackMutation.mutate({
      trace_id: turn.traceId,
      rating: "down",
      reason,
      comment: comment || undefined,
    });
  }

  return (
    <article className="flex gap-2.5 sm:gap-3.5">
      <img
        src="/logo-mark-mono.svg"
        alt=""
        width={28}
        height={28}
        className="mt-0.5 hidden h-7 w-7 shrink-0 rounded-[8px] sm:block"
      />
      <div className="min-w-0 flex-1">
        <header className="mb-2 flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="text-xs font-semibold tracking-[-0.01em] text-ink">ServiceRAG 助手</span>
          {citations.length > 0 ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-line bg-panel px-2 py-0.5 font-mono text-[10px] text-ink-muted">
              <BookOpen className="h-3 w-3" aria-hidden="true" />
              {citations.length} 条引用
            </span>
          ) : null}
          {turn.status === "refused" ? (
            <span className="rounded-full border border-line-strong bg-soft px-2 py-0.5 text-[10px] text-ink-2">
              已拒答
            </span>
          ) : null}
          {turn.status === "stopped" ? (
            <span className="rounded-full border border-line-strong bg-soft px-2 py-0.5 text-[10px] text-ink-2">
              已停止生成
            </span>
          ) : null}
          <span className="font-mono text-[10px] text-ink-subtle">{formatClock(turn.createdAt)}</span>
        </header>

        <div className="surface-card px-4 py-4 sm:px-5 sm:py-[18px]">
          {turn.status === "refused" ? (
            <Notice
              tone="info"
              compact
              title={`当前知识库中没有足够的证据回答该问题${
                turn.refusalReason ? ` · ${REFUSAL_REASON_LABELS[turn.refusalReason]}` : ""
              }`}
              className="mb-3"
            >
              系统不会基于猜测作答。可以换个问法，或确认所需资料是否在当前账号的租户与角色可见范围内。
            </Notice>
          ) : null}

          {turn.status === "error" && !turn.content ? (
            <Notice
              tone="error"
              title="回答生成失败"
              action={
                <button
                  type="button"
                  onClick={onRetry}
                  className="inline-flex items-center gap-1 rounded-[8px] border border-line-strong bg-panel px-2.5 py-1 text-[11px] font-medium text-ink-2 transition-colors hover:border-selected-focus hover:text-ink"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  重试
                </button>
              }
            >
              {turn.error || "请求未完成，请稍后重试"}
            </Notice>
          ) : (
            <AnswerContent
              content={turn.content}
              citations={citations}
              activeCitation={activeCitation}
              onCitationClick={turn.status === "done" || turn.status === "stopped" ? onCitationClick : undefined}
              streaming={isStreaming}
            />
          )}

          {turn.status === "error" && turn.content ? (
            <Notice
              tone="error"
              compact
              className="mt-3"
              action={
                <button
                  type="button"
                  onClick={onRetry}
                  className="inline-flex items-center gap-1 rounded-[8px] border border-line-strong bg-panel px-2.5 py-1 text-[11px] font-medium text-ink-2 transition-colors hover:border-selected-focus hover:text-ink"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  重试
                </button>
              }
            >
              {turn.error || "回答生成中断，可重新生成"}
            </Notice>
          ) : null}

          {citations.length > 0 && !isStreaming ? (
            <div className="mt-4 border-t border-line pt-3">
              <p className="mb-2 text-[11px] font-medium text-ink-muted">引用来源</p>
              <div className="flex flex-wrap gap-1.5">
                {citations.map((citation) => {
                  const selected = activeCitation === citation.index;
                  return (
                    <button
                      key={`${turn.id}-cite-${citation.index}`}
                      type="button"
                      onClick={() => onCitationClick(citation.index)}
                      title={`${citation.title} · ${citation.doc_id}`}
                      className={cn(
                        "inline-flex max-w-full items-center gap-1.5 rounded-[10px] border px-2 py-1.5 text-left text-[11px] transition-colors",
                        selected
                          ? "border-selected bg-selected text-white"
                          : "border-line-strong bg-[#fbfbf9] text-ink-2 hover:border-selected-focus hover:bg-soft hover:text-ink",
                      )}
                    >
                      <span className="font-mono text-[10px] opacity-80">[{citation.index}]</span>
                      <span className="truncate">{truncate(citation.title, 22)}</span>
                      <SourceBadge type={citation.source_type} showLabel={false} />
                    </button>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>

        {!isStreaming && turn.status !== "error" ? (
          <footer className="mt-2 flex flex-wrap items-center gap-1 px-0.5">
            {turn.content ? (
              <button
                type="button"
                onClick={handleCopy}
                title="复制回答"
                className="inline-flex h-7 items-center gap-1 rounded-[8px] border border-transparent px-2 text-[10.5px] text-ink-muted transition-colors hover:border-line-strong hover:bg-panel hover:text-ink"
              >
                {copied ? (
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {copied ? "已复制" : "复制"}
              </button>
            ) : null}

            {hasTrace ? (
              <>
                <FeedbackButton
                  active={turn.feedback === "up"}
                  disabled={feedbackMutation.isPending}
                  label="有帮助"
                  onClick={handleUp}
                >
                  <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                </FeedbackButton>
                <FeedbackButton
                  active={turn.feedback === "down"}
                  disabled={feedbackMutation.isPending}
                  label="需要改进"
                  onClick={handleOpenDown}
                >
                  <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
                </FeedbackButton>
              </>
            ) : null}

            {turn.status === "refused" || turn.status === "stopped" ? (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex h-7 items-center gap-1 rounded-[8px] border border-transparent px-2 text-[10.5px] text-ink-muted transition-colors hover:border-line-strong hover:bg-panel hover:text-ink"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                重新生成
              </button>
            ) : null}

            {turn.feedback ? (
              <span className="ml-1 text-[10.5px] text-ink-subtle">
                已反馈：{turn.feedback === "up" ? "有帮助" : feedbackReasonLabel || "需要改进"}
              </span>
            ) : null}

            {turn.traceId ? (
              <span
                title={`trace_id: ${turn.traceId}`}
                className="ml-auto hidden font-mono text-[10px] text-ink-subtle sm:inline"
              >
                trace {truncate(turn.traceId, 18)}
              </span>
            ) : null}
          </footer>
        ) : null}
      </div>

      <FeedbackDialog
        isOpen={feedbackOpen}
        onClose={() => {
          if (feedbackMutation.isPending) return;
          setFeedbackOpen(false);
        }}
        onSubmit={handleDownSubmit}
        loading={feedbackMutation.isPending}
        initialReason={turn.feedbackReason ?? null}
        error={feedbackMutation.isError ? getErrorMessage(feedbackMutation.error) : null}
      />
    </article>
  );
}
