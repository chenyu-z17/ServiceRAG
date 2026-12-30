import { useEffect, useRef, useState } from "react";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  PanelLeft,
  PanelRightOpen,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  Workflow,
} from "lucide-react";
import { chatApi } from "@/api/chat";
import { ROLE_LABELS } from "@/api/demoAccounts";
import { ApiError, getErrorMessage, isAbortError } from "@/api/errors";
import { Composer } from "@/components/workspace/Composer";
import { AssistantTurn, UserTurn } from "@/components/workspace/MessageBubble";
import { SessionSidebar } from "@/components/workspace/SessionSidebar";
import { SourcesPanel } from "@/components/workspace/SourcesPanel";
import { Button } from "@/components/ui/Button";
import { ScopeChip } from "@/components/ui/ScopeChip";
import { ErrorState, LoadingState } from "@/components/ui/StateViews";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useRequiredUser } from "@/hooks/useRequiredUser";
import { titleFromQuestion, makeId, userStorageKey } from "@/lib/utils";
import { EMPTY_SESSIONS, useChatStore } from "@/stores/chatStore";
import type { ChatSession } from "@/stores/chatStore";
import { toast } from "@/stores/toastStore";

const SESSION_PAGE_SIZE = 50;

const SUGGESTIONS = [
  {
    icon: Workflow,
    tag: "故障排查",
    question: "Cloud 版 429 限流和月度运行次数上限怎么排查？",
  },
  {
    icon: Search,
    tag: "检索质量",
    question: "知识库检索没有命中结果，应该检查哪些搜索设置？",
  },
  {
    icon: Sparkles,
    tag: "产品文档",
    question: "如何创建知识并选择 Embedding 模型？",
  },
  {
    icon: ShieldCheck,
    tag: "版本与权限",
    question: "Cloud 和 Self-host 版本在功能上有什么区别？",
  },
];

export function WorkspacePage() {
  const user = useRequiredUser();
  const userKey = userStorageKey(user);
  const storedSessions = useChatStore((state) => state.sessionsByUser[userKey]);
  const sessions = storedSessions ?? EMPTY_SESSIONS;

  const createSession = useChatStore((state) => state.createSession);
  const renameSession = useChatStore((state) => state.renameSession);
  const deleteSession = useChatStore((state) => state.deleteSession);
  const appendTurns = useChatStore((state) => state.appendTurns);
  const appendAssistantDelta = useChatStore((state) => state.appendAssistantDelta);
  const finalizeTurn = useChatStore((state) => state.finalizeTurn);
  const prepareRetry = useChatStore((state) => state.prepareRetry);
  const setSessionServerId = useChatStore((state) => state.setSessionServerId);
  const syncRemoteSessions = useChatStore((state) => state.syncRemoteSessions);
  const hydrateSession = useChatStore((state) => state.hydrateSession);

  // 桌面端与窄屏引用面板按实际视口二选一渲染，避免 CSS 隐藏时仍挂载重复图片组件。
  const isWideScreen = useMediaQuery("(min-width: 1280px)");
  const [activeId, setActiveId] = useState<string | null>(() => {
    const initial = useChatStore.getState().sessionsByUser[userKey] ?? [];
    const sorted = [...initial].sort((a, b) => b.updatedAt - a.updatedAt);
    return sorted[0]?.id ?? null;
  });
  const [draft, setDraft] = useState("");
  const [sessionsOpen, setSessionsOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [sourcesCollapsed, setSourcesCollapsed] = useState(false);
  const [focusedTurnId, setFocusedTurnId] = useState<string | null>(null);
  const [activeCitationByTurn, setActiveCitationByTurn] = useState<Record<string, number | null>>({});
  const [streamingTurn, setStreamingTurn] = useState<{ sessionId: string; turnId: string } | null>(null);
  const [hydrateError, setHydrateError] = useState<string | null>(null);
  const [hydrateRetry, setHydrateRetry] = useState(0);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottomRef = useRef(true);

  const activeSession: ChatSession | null = sessions.find((session) => session.id === activeId) ?? null;
  const turns = activeSession?.turns ?? [];
  const lastTurn = turns.length > 0 ? turns[turns.length - 1] : null;
  const isStreaming = streamingTurn !== null;
  const isHydrating = Boolean(activeSession?.needsHydration && activeSession.serverSessionId);

  const queryClient = useQueryClient();

  // 服务端对话记录列表：作为唯一历史数据源，按页累积并通过“加载更多”扩展
  const sessionsQuery = useInfiniteQuery({
    queryKey: ["chat", "sessions", userKey],
    queryFn: ({ pageParam, signal }) =>
      chatApi.listSessions({ page: pageParam, page_size: SESSION_PAGE_SIZE }, signal),
    initialPageParam: 1,
    getNextPageParam: (lastPage) =>
      lastPage.page * lastPage.page_size < lastPage.total ? lastPage.page + 1 : undefined,
    refetchOnWindowFocus: true,
  });

  useEffect(() => {
    const data = sessionsQuery.data;
    if (!data) return;
    const summaries = data.pages.flatMap((page) => page.items);
    const total = data.pages[0]?.total ?? summaries.length;
    syncRemoteSessions(userKey, summaries, total);
  }, [sessionsQuery.data, syncRemoteSessions, userKey]);

  const sessionsError = sessionsQuery.isError
    ? getErrorMessage(sessionsQuery.error)
    : null;

  function handleLoadMoreSessions() {
    if (sessionsQuery.hasNextPage && !sessionsQuery.isFetchingNextPage) {
      void sessionsQuery.fetchNextPage();
    }
  }

  // 服务端会话首次选中或自动选中时，拉取完整历史消息
  useEffect(() => {
    if (!activeSession?.needsHydration || !activeSession.serverSessionId) {
      setHydrateError(null);
      return;
    }
    const controller = new AbortController();
    const localSessionId = activeSession.id;
    const serverSessionId = activeSession.serverSessionId;
    setHydrateError(null);
    void chatApi
      .getSession(serverSessionId, controller.signal)
      .then((detail) => {
        if (controller.signal.aborted) return;
        hydrateSession(userKey, localSessionId, detail);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || isAbortError(error)) return;
        if (error instanceof ApiError && error.code === "SESSION_NOT_FOUND") {
          deleteSession(userKey, localSessionId);
          toast.info("该对话记录已不存在，已从列表中移除");
          return;
        }
        if (error instanceof ApiError && error.status === 401) return;
        setHydrateError(getErrorMessage(error));
      });
    return () => controller.abort();
  }, [
    activeSession?.id,
    activeSession?.needsHydration,
    activeSession?.serverSessionId,
    deleteSession,
    hydrateSession,
    hydrateRetry,
    userKey,
  ]);

  // 当前选中的会话被删除或服务端返回新会话时，自动回退到最近一条
  useEffect(() => {
    if (sessions.length === 0) {
      if (activeId) setActiveId(null);
      return;
    }
    if (!activeId || !sessions.some((session) => session.id === activeId)) {
      const sorted = [...sessions].sort((a, b) => b.updatedAt - a.updatedAt);
      setActiveId(sorted[0].id);
    }
  }, [activeId, sessions]);

  const lastAssistantTurn = [...turns].reverse().find((turn) => turn.role === "assistant") ?? null;
  const sourcesTurn =
    (focusedTurnId ? turns.find((turn) => turn.id === focusedTurnId && turn.role === "assistant") : null) ??
    lastAssistantTurn;
  const activeCitation = sourcesTurn ? (activeCitationByTurn[sourcesTurn.id] ?? null) : null;
  const sourceCount = sourcesTurn?.citations?.length ?? 0;

  // 切换会话时重置引用聚焦，并回到消息底部
  useEffect(() => {
    setFocusedTurnId(null);
    stickToBottomRef.current = true;
  }, [activeId]);

  // 离开页面时中止未完成的流式生成，由 catch 分支写入 stopped 状态
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const lastContentLength = lastTurn?.content.length ?? 0;

  useEffect(() => {
    if (!stickToBottomRef.current) return;
    const element = scrollRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [activeId, turns.length, lastContentLength]);

  function handleScroll() {
    const element = scrollRef.current;
    if (!element) return;
    const distance = element.scrollHeight - element.scrollTop - element.clientHeight;
    stickToBottomRef.current = distance < 140;
  }

  async function runStream({
    sessionId,
    assistantTurnId,
    question,
  }: {
    sessionId: string;
    assistantTurnId: string;
    question: string;
  }) {
    const controller = new AbortController();
    abortRef.current = controller;
    setStreamingTurn({ sessionId, turnId: assistantTurnId });
    stickToBottomRef.current = true;

    const session = useChatStore
      .getState()
      .sessionsByUser[userKey]?.find((item) => item.id === sessionId);
    const serverSessionId = session?.serverSessionId;

    try {
      await chatApi.streamChat(
        {
          question,
          session_id: serverSessionId || undefined,
        },
        {
          onToken: (delta) => {
            appendAssistantDelta(userKey, sessionId, assistantTurnId, delta);
          },
          onResult: (result) => {
            setSessionServerId(userKey, sessionId, result.session_id);
            finalizeTurn(userKey, sessionId, assistantTurnId, {
              content: result.answer,
              status: result.refused ? "refused" : "done",
              citations: result.citations,
              images: result.images,
              traceId: result.trace_id,
              refusalReason: result.refusal_reason,
              error: null,
            });
            // 回答完成后刷新服务端会话列表，用服务端 ID 与摘要替换本地占位
            void queryClient.invalidateQueries({ queryKey: ["chat", "sessions", userKey] });
          },
        },
        controller.signal,
      );
    } catch (error) {
      if (isAbortError(error)) {
        finalizeTurn(userKey, sessionId, assistantTurnId, { status: "stopped", error: null });
      } else {
        finalizeTurn(userKey, sessionId, assistantTurnId, {
          status: "error",
          error: getErrorMessage(error),
        });
        const isAuthError = error instanceof ApiError && error.status === 401;
        if (!isAuthError && !controller.signal.aborted) {
          toast.error(getErrorMessage(error));
        }
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setStreamingTurn(null);
      }
    }
  }

  function handleNewSession() {
    setSessionsOpen(false);
    if (activeSession && activeSession.turns.length === 0 && !isHydrating) return;
    const id = createSession(userKey, "新对话");
    setActiveId(id);
    setFocusedTurnId(null);
    setDraft("");
  }

  function handleSelectSession(sessionId: string) {
    setActiveId(sessionId);
    setSessionsOpen(false);
  }

  async function handleDeleteSession(sessionId: string) {
    const target = sessions.find((session) => session.id === sessionId);
    if (!target) return;
    if (streamingTurn?.sessionId === sessionId) {
      abortRef.current?.abort();
    }
    // 已写入服务端的会话先同步删除；从未发送过问题的本地草稿只清理本地
    if (target.serverSessionId) {
      try {
        await chatApi.deleteSession(target.serverSessionId);
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) {
          if (!(error instanceof ApiError && error.status === 401)) {
            toast.error(`删除对话失败：${getErrorMessage(error)}`);
          }
          return;
        }
      }
    }
    const latestSessions = useChatStore.getState().sessionsByUser[userKey] ?? [];
    const remaining = latestSessions
      .filter((session) => session.id !== sessionId)
      .sort((a, b) => b.updatedAt - a.updatedAt);
    deleteSession(userKey, sessionId);
    if (activeId === sessionId) {
      setActiveId(remaining[0]?.id ?? null);
    }
  }

  function handleSend(overrideText?: string) {
    if (isHydrating) {
      toast.info("对话记录正在加载，请稍候");
      return;
    }
    const question = (overrideText ?? draft).trim();
    if (!question || streamingTurn) return;

    setDraft("");
    const current = activeId
      ? sessions.find((session) => session.id === activeId) ?? null
      : null;
    let sessionId: string;

    if (!current) {
      sessionId = createSession(userKey, titleFromQuestion(question));
      setActiveId(sessionId);
    } else {
      sessionId = current.id;
      if (current.turns.length === 0) {
        renameSession(userKey, sessionId, titleFromQuestion(question));
      }
    }

    const now = Date.now();
    const userTurnId = makeId("u");
    const assistantTurnId = makeId("a");
    appendTurns(userKey, sessionId, [
      { id: userTurnId, role: "user", content: question, createdAt: now, status: "done" },
      {
        id: assistantTurnId,
        role: "assistant",
        content: "",
        createdAt: now + 1,
        status: "streaming",
        traceId: null,
        feedback: null,
      },
    ]);
    setFocusedTurnId(null);
    void runStream({ sessionId, assistantTurnId, question });
  }

  function handleStop() {
    abortRef.current?.abort();
  }

  function handleRetry(session: ChatSession, turnId: string) {
    if (streamingTurn) {
      toast.info("当前还有回答正在生成，请先停止或等待完成");
      return;
    }
    const index = session.turns.findIndex((turn) => turn.id === turnId);
    if (index <= 0) return;
    const previous = session.turns[index - 1];
    if (!previous || previous.role !== "user") return;
    prepareRetry(userKey, session.id, turnId);
    stickToBottomRef.current = true;
    void runStream({
      sessionId: session.id,
      assistantTurnId: turnId,
      question: previous.content,
    });
  }

  function openCitation(turnId: string, index: number) {
    setFocusedTurnId(turnId);
    // 再次点击同一个引用编号时取消选中，其它编号则切换聚焦
    setActiveCitationByTurn((prev) => ({
      ...prev,
      [turnId]: prev[turnId] === index ? null : index,
    }));
    // 桌面端展开折叠抽屉，窄屏仅在需要时挂载引用抽屉
    setSourcesCollapsed(false);
    if (!isWideScreen) setSourcesOpen(true);
  }

  function selectSourceCitation(index: number | null) {
    if (!sourcesTurn) return;
    setActiveCitationByTurn((prev) => ({ ...prev, [sourcesTurn.id]: index }));
  }

  const displayTitle =
    activeSession && (activeSession.turns.length > 0 || isHydrating)
      ? activeSession.title
      : "问答工作台";

  return (
    <div className="relative flex h-full min-h-0">
      {/* 桌面端固定对话列表 */}
      <aside className="hidden w-[272px] shrink-0 border-r border-line min-[1080px]:block">
        <SessionSidebar
          sessions={sessions}
          activeId={activeId}
          onSelect={handleSelectSession}
          onNew={handleNewSession}
          onDelete={handleDeleteSession}
          loading={sessionsQuery.isPending}
          error={sessionsError}
          onRetry={() => void sessionsQuery.refetch()}
          hasMore={Boolean(sessionsQuery.hasNextPage)}
          loadingMore={sessionsQuery.isFetchingNextPage}
          onLoadMore={handleLoadMoreSessions}
        />
      </aside>

      {/* 中间问答区 */}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-[58px] shrink-0 items-center gap-2 border-b border-line bg-mist/90 px-2.5 backdrop-blur sm:px-5">
          <Button
            variant="ghost"
            size="iconSm"
            aria-label="打开对话记录"
            title="对话记录"
            onClick={() => setSessionsOpen(true)}
            className="min-[1080px]:hidden"
          >
            <PanelLeft className="h-4 w-4" aria-hidden="true" />
          </Button>

          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-semibold tracking-[-0.01em] text-ink">
              {displayTitle}
            </p>
            <p className="truncate text-[10.5px] text-ink-muted">
              {user.tenant_id} · {ROLE_LABELS[user.role]} · {user.editions.join(" + ")}
            </p>
          </div>

          <ScopeChip user={user} className="hidden md:inline-flex" />

          <Button
            variant="secondary"
            size="sm"
            onClick={() => setSourcesOpen(true)}
            aria-label={`查看引用来源，共 ${sourceCount} 条`}
            className="min-[1280px]:hidden"
            leftIcon={<BookOpen className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            <span className="hidden sm:inline">来源</span>
            <span className="font-mono text-[10px] text-ink-muted">{sourceCount}</span>
          </Button>

          <Button
            variant="secondary"
            size="iconSm"
            aria-label="新对话"
            title="新对话"
            onClick={handleNewSession}
            className="min-[1080px]:hidden"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
          </Button>
        </header>

        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="min-h-0 flex-1 overflow-y-auto px-3 py-5 sm:px-6 sm:py-6"
        >
          {isHydrating ? (
            hydrateError ? (
              <div className="mx-auto flex min-h-full w-full max-w-[780px] items-center justify-center">
                <ErrorState
                  title="对话记录加载失败"
                  message={hydrateError}
                  onRetry={() => setHydrateRetry((value) => value + 1)}
                  className="w-full"
                />
              </div>
            ) : (
              <LoadingState label="正在加载对话记录…" className="min-h-full" />
            )
          ) : turns.length === 0 ? (
            <div className="mx-auto flex min-h-full w-full max-w-[780px] flex-col justify-center py-4">
              <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-line bg-panel py-1 pl-1.5 pr-2.5 text-[11px] text-ink-2">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-soft">
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                </span>
                证据先行的售后知识助手
              </span>
              <h1 className="mt-4 text-[clamp(26px,4.2vw,40px)] font-bold leading-[1.15] tracking-[-0.045em] text-ink">
                今天要解决什么问题？
              </h1>
              <p className="mt-2.5 max-w-[56ch] text-[13px] leading-6 text-ink-muted">
                回答只基于当前账号（{user.tenant_id} · {ROLE_LABELS[user.role]} ·{" "}
                {user.editions.join(" / ")}）可访问的产品文档、SOP 与历史工单；没有足够证据时会明确拒答。
              </p>

              <div className="mt-6 grid gap-2.5 sm:grid-cols-2">
                {SUGGESTIONS.map(({ icon: Icon, tag, question }) => (
                  <button
                    key={question}
                    type="button"
                    disabled={isStreaming}
                    onClick={() => handleSend(question)}
                    className="group flex flex-col rounded-[18px] border border-line bg-panel p-4 text-left transition-colors hover:border-selected-focus hover:bg-[#fcfcfa] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <span className="flex w-full items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-[10.5px] text-ink-muted">
                        <Icon className="h-3.5 w-3.5 text-ink" aria-hidden="true" />
                        {tag}
                      </span>
                      <ArrowRight
                        className="h-3.5 w-3.5 text-ink-subtle transition-transform group-hover:translate-x-0.5 group-hover:text-ink"
                        aria-hidden="true"
                      />
                    </span>
                    <span className="mt-2.5 text-[13px] font-medium leading-[1.65] text-ink">
                      {question}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto w-full max-w-[860px] space-y-6 sm:space-y-7">
              {turns.map((turn) =>
                turn.role === "user" ? (
                  <UserTurn key={turn.id} turn={turn} />
                ) : (
                  <AssistantTurn
                    key={turn.id}
                    turn={turn}
                    sessionId={activeSession?.id ?? ""}
                    activeCitation={
                      sourcesTurn?.id === turn.id ? activeCitation : null
                    }
                    onCitationClick={(index) => openCitation(turn.id, index)}
                    onRetry={() => {
                      if (activeSession) handleRetry(activeSession, turn.id);
                    }}
                  />
                ),
              )}
            </div>
          )}
        </div>

        <Composer
          value={draft}
          onChange={setDraft}
          onSend={() => handleSend()}
          streaming={isStreaming}
          disabled={isHydrating}
          onStop={handleStop}
        />
      </main>

      {/* 桌面端引用来源抽屉：可收起为窄条，点击窄条重新展开 */}
      {isWideScreen ? (
        sourcesCollapsed ? (
          <aside
            aria-label="收起的引用来源"
            className="flex w-12 shrink-0 flex-col items-center border-l border-line bg-panel py-3"
          >
            <button
              type="button"
              onClick={() => setSourcesCollapsed(false)}
              title="展开引用来源"
              aria-label={`展开引用来源，共 ${sourceCount} 条`}
              aria-expanded={false}
              className="flex w-9 flex-col items-center gap-1.5 rounded-[12px] border border-transparent px-1 py-2 text-ink-muted transition-colors hover:border-line hover:bg-soft hover:text-ink"
            >
              <PanelRightOpen className="h-4 w-4" aria-hidden="true" />
              <span className="rounded-full border border-line bg-[#fbfbf9] px-1.5 py-0.5 font-mono text-[10px] text-ink-2">
                {sourceCount}
              </span>
              <span className="text-[10px] leading-none [writing-mode:vertical-rl]">引用来源</span>
            </button>
          </aside>
        ) : (
          <aside className="w-[336px] shrink-0 border-l border-line xl:w-[360px]">
            <SourcesPanel
              turn={sourcesTurn}
              activeCitation={activeCitation}
              onSelectCitation={selectSourceCitation}
              onCollapse={() => setSourcesCollapsed(true)}
            />
          </aside>
        )
      ) : null}

      {/* 窄屏：对话记录抽屉 */}
      {sessionsOpen ? (
        <div className="absolute inset-0 z-30 min-[1080px]:hidden">
          <button
            type="button"
            aria-label="关闭对话记录"
            onClick={() => setSessionsOpen(false)}
            className="absolute inset-0 bg-ink/25 backdrop-blur-[2px]"
          />
          <aside className="absolute inset-y-0 left-0 w-[min(84vw,304px)] border-r border-line shadow-lift">
            <SessionSidebar
              sessions={sessions}
              activeId={activeId}
              onSelect={handleSelectSession}
              onNew={handleNewSession}
              onDelete={handleDeleteSession}
              onClose={() => setSessionsOpen(false)}
              loading={sessionsQuery.isPending}
              error={sessionsError}
              onRetry={() => void sessionsQuery.refetch()}
              hasMore={Boolean(sessionsQuery.hasNextPage)}
              loadingMore={sessionsQuery.isFetchingNextPage}
              onLoadMore={handleLoadMoreSessions}
            />
          </aside>
        </div>
      ) : null}

      {/* 窄屏：引用来源抽屉 */}
      {!isWideScreen && sourcesOpen ? (
        <div className="absolute inset-0 z-30">
          <button
            type="button"
            aria-label="关闭引用来源"
            onClick={() => setSourcesOpen(false)}
            className="absolute inset-0 bg-ink/25 backdrop-blur-[2px]"
          />
          <aside className="absolute inset-y-0 right-0 w-[min(90vw,380px)] border-l border-line shadow-lift">
            <SourcesPanel
              turn={sourcesTurn}
              activeCitation={activeCitation}
              onSelectCitation={selectSourceCitation}
              onClose={() => setSourcesOpen(false)}
            />
          </aside>
        </div>
      ) : null}
    </div>
  );
}
