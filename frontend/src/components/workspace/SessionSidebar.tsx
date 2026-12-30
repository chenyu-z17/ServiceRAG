import { useMemo, useState } from "react";
import { MessageSquareText, Plus, Search, Trash2, X } from "lucide-react";
import type { ChatSession } from "@/stores/chatStore";
import { AppModal } from "@/components/ui/AppModal";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/StateViews";
import { cn, formatShortDateTime, truncate } from "@/lib/utils";

function sessionPreview(session: ChatSession): string {
  const lastTurn = session.turns[session.turns.length - 1];
  if (!lastTurn) return "还没有消息";
  if (lastTurn.role === "assistant") {
    if (lastTurn.status === "streaming") return "正在生成回答…";
    if (lastTurn.status === "error") return lastTurn.error || "回答生成失败";
    if (lastTurn.status === "refused") return "当前知识库证据不足，已拒答";
    return truncate(lastTurn.content || "已回答", 34);
  }
  return `你：${truncate(lastTurn.content, 32)}`;
}

export function SessionSidebar({
  sessions,
  activeId,
  onSelect,
  onNew,
  onDelete,
  onClose,
  loading = false,
  error = null,
  onRetry,
  hasMore = false,
  loadingMore = false,
  onLoadMore,
}: {
  sessions: ChatSession[];
  activeId: string | null;
  onSelect: (sessionId: string) => void;
  onNew: () => void;
  onDelete: (sessionId: string) => void;
  onClose?: () => void;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
}) {
  const [keyword, setKeyword] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<ChatSession | null>(null);

  const sortedSessions = useMemo(
    () => [...sessions].sort((a, b) => b.updatedAt - a.updatedAt),
    [sessions],
  );
  const visibleSessions = useMemo(() => {
    const normalized = keyword.trim().toLowerCase();
    if (!normalized) return sortedSessions;
    return sortedSessions.filter((session) => {
      const text = [session.title, ...session.turns.map((turn) => turn.content)]
        .join(" ")
        .toLowerCase();
      return text.includes(normalized);
    });
  }, [keyword, sortedSessions]);

  function handleConfirmDelete() {
    if (!deleteTarget) return;
    onDelete(deleteTarget.id);
    setDeleteTarget(null);
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-panel">
      <header className="flex items-center justify-between gap-2 px-3.5 pb-2.5 pt-3.5">
        <div className="flex items-center gap-2">
          <MessageSquareText className="h-4 w-4 text-ink" aria-hidden="true" />
          <h2 className="text-sm font-semibold tracking-[-0.01em] text-ink">对话记录</h2>
          <span className="rounded-full border border-line bg-soft px-2 py-0.5 font-mono text-[10px] text-ink-muted">
            {sessions.length}
          </span>
        </div>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭对话记录"
            className="grid h-8 w-8 place-items-center rounded-[10px] text-ink-muted transition-colors hover:bg-soft hover:text-ink sm:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
      </header>

      <div className="space-y-2.5 px-3.5 pb-3">
        <Button
          variant="primary"
          size="md"
          fullWidth
          onClick={onNew}
          leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
          className="h-10 rounded-[12px]"
        >
          新对话
        </Button>
        <div className="flex h-9 items-center gap-2 rounded-[11px] border border-line bg-[#fbfbf9] px-2.5 transition-colors focus-within:border-selected-focus">
          <Search className="h-3.5 w-3.5 shrink-0 text-ink-subtle" aria-hidden="true" />
          <input
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
            placeholder="搜索对话"
            aria-label="搜索对话"
            className="h-full min-w-0 flex-1 bg-transparent text-xs text-ink outline-none placeholder:text-ink-subtle"
          />
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2.5 pb-3">
        {loading ? (
          <LoadingState label="正在加载对话记录…" className="mt-2 bg-[#fbfbf9] rounded-[14px]" />
        ) : error ? (
          <ErrorState
            title="对话记录加载失败"
            message={error}
            onRetry={onRetry}
            className="mt-2 px-3 py-5"
          />
        ) : visibleSessions.length === 0 ? (
          <EmptyState
            icon={<MessageSquareText />}
            title={keyword.trim() ? "没有匹配的对话" : "还没有对话"}
            description={
              keyword.trim() ? "换一个关键词试试。" : "点击“新对话”，从第一个问题开始。"
            }
            className="mt-2 bg-[#fbfbf9] px-3 py-8"
          />
        ) : (
          <ul className="space-y-1">
            {visibleSessions.map((session) => {
              const active = session.id === activeId;
              return (
                <li key={session.id} className="group relative">
                  <button
                    type="button"
                    onClick={() => onSelect(session.id)}
                    aria-current={active ? "true" : undefined}
                    className={cn(
                      "block w-full rounded-[13px] border px-3 py-2.5 pr-9 text-left transition-colors",
                      active
                        ? "border-line-strong bg-soft"
                        : "border-transparent hover:bg-[#f7f7f4]",
                    )}
                  >
                    <span className="flex items-center gap-1.5">
                      {active ? (
                        <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-ink" aria-hidden="true" />
                      ) : null}
                      <span
                        className={cn(
                          "truncate text-xs",
                          active ? "font-semibold text-ink" : "font-medium text-ink-2",
                        )}
                      >
                        {session.title}
                      </span>
                    </span>
                    <span className="mt-1 block truncate text-[10.5px] leading-5 text-ink-muted">
                      {sessionPreview(session)}
                    </span>
                    <span className="mt-0.5 block font-mono text-[9.5px] text-ink-subtle">
                      {formatShortDateTime(session.updatedAt)} · {Math.max(0, Math.ceil(session.turns.length / 2))} 轮
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      setDeleteTarget(session);
                    }}
                    title="删除对话"
                    aria-label={`删除对话：${session.title}`}
                    className="absolute right-2 top-2.5 grid h-7 w-7 place-items-center rounded-[8px] text-ink-subtle opacity-100 transition-colors hover:bg-strong hover:text-ink focus-visible:opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        {!loading && !error && hasMore && onLoadMore ? (
          <div className="px-1 pb-1 pt-2">
            <Button
              variant="secondary"
              size="sm"
              fullWidth
              onClick={onLoadMore}
              disabled={loadingMore}
            >
              {loadingMore ? "正在加载…" : "加载更多"}
            </Button>
          </div>
        ) : null}
      </div>

      <footer className="border-t border-line px-3.5 py-3 text-[10.5px] leading-5 text-ink-subtle">
        对话记录按账号保存，仅当前登录账号可见。
      </footer>

      <AppModal
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="删除对话"
        description={deleteTarget ? `“${deleteTarget.title}”将从聊天记录中移除。` : undefined}
        size="sm"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setDeleteTarget(null)}>
              取消
            </Button>
            <Button variant="primary" size="sm" onClick={handleConfirmDelete}>
              删除
            </Button>
          </>
        }
      >
        <p className="text-xs leading-6 text-ink-2">
          删除后无法恢复，服务端的会话历史也会同步删除；已提交的回答反馈不受影响。
        </p>
      </AppModal>
    </div>
  );
}
