import { create } from "zustand";
import type {
  ChatSessionDetail,
  ChatSessionSummary,
  Citation,
  FeedbackRating,
  FeedbackReason,
  ImageRef,
  RefusalReason,
} from "@/api/types";

export type TurnStatus = "done" | "streaming" | "stopped" | "error" | "refused";

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: number;
  status: TurnStatus;
  citations?: Citation[];
  images?: ImageRef[];
  traceId?: string | null;
  refusalReason?: RefusalReason | null;
  error?: string | null;
  feedback?: FeedbackRating | null;
  feedbackReason?: FeedbackReason | null;
}

export interface ChatSession {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  /** 服务端返回的会话 ID；首轮发送前为空 */
  serverSessionId?: string;
  /** 服务端会话尚未拉取历史消息时为 true */
  needsHydration?: boolean;
  turns: ChatTurn[];
}

export const EMPTY_SESSIONS: ChatSession[] = [];

interface ChatState {
  sessionsByUser: Record<string, ChatSession[]>;
  createSession: (userKey: string, title?: string) => string;
  renameSession: (userKey: string, sessionId: string, title: string) => void;
  deleteSession: (userKey: string, sessionId: string) => void;
  appendTurns: (userKey: string, sessionId: string, turns: ChatTurn[]) => void;
  appendAssistantDelta: (userKey: string, sessionId: string, turnId: string, delta: string) => void;
  patchTurn: (userKey: string, sessionId: string, turnId: string, patch: Partial<ChatTurn>) => void;
  finalizeTurn: (userKey: string, sessionId: string, turnId: string, patch: Partial<ChatTurn>) => void;
  prepareRetry: (userKey: string, sessionId: string, turnId: string) => void;
  setSessionServerId: (userKey: string, sessionId: string, serverSessionId: string) => void;
  syncRemoteSessions: (userKey: string, summaries: ChatSessionSummary[], total?: number) => void;
  clearAll: () => void;
  hydrateSession: (userKey: string, sessionId: string, detail: ChatSessionDetail) => void;
  setTurnFeedback: (
    userKey: string,
    sessionId: string,
    turnId: string,
    rating: FeedbackRating,
    reason?: FeedbackReason | null,
  ) => void;
}

function updateSession(
  sessionsByUser: Record<string, ChatSession[]>,
  userKey: string,
  sessionId: string,
  updater: (session: ChatSession) => ChatSession,
): Record<string, ChatSession[]> {
  const sessions = sessionsByUser[userKey];
  if (!sessions) return sessionsByUser;
  let changed = false;
  const next = sessions.map((session) => {
    if (session.id !== sessionId) return session;
    changed = true;
    return updater(session);
  });
  return changed ? { ...sessionsByUser, [userKey]: next } : sessionsByUser;
}

function updateTurn(
  sessionsByUser: Record<string, ChatSession[]>,
  userKey: string,
  sessionId: string,
  turnId: string,
  updater: (turn: ChatTurn) => ChatTurn,
  options: { touch?: boolean; touchTitle?: string } = {},
): Record<string, ChatSession[]> {
  return updateSession(sessionsByUser, userKey, sessionId, (session) => {
    let changed = false;
    const turns = [...session.turns];
    const index = turns.findIndex((turn) => turn.id === turnId);
    if (index !== -1) {
      const nextTurn = updater(turns[index]);
      if (nextTurn !== turns[index]) {
        changed = true;
        turns[index] = nextTurn;
      }
    }
    if (!changed && !options.touch) return session;
    return {
      ...session,
      turns,
      updatedAt: options.touch ? Date.now() : session.updatedAt,
      title: options.touchTitle ?? session.title,
    };
  });
}

function parseTime(value: string | null | undefined, fallback: number): number {
  if (!value) return fallback;
  const timestamp = Date.parse(value);
  return Number.isNaN(timestamp) ? fallback : timestamp;
}

// 清理旧版本持久化在 localStorage 的会话缓存；对话历史只从服务端读取。
if (typeof window !== "undefined") window.localStorage.removeItem("servicerag-chat");

export const useChatStore = create<ChatState>()((set) => ({
      sessionsByUser: {},
      clearAll: () => {
        // 退出登录或令牌失效时清空内存会话，避免下一个账号看到上一个账号的对话。
        set({ sessionsByUser: {} });
      },
      createSession: (userKey, title = "新对话") => {
        const id = `sess-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
        const now = Date.now();
        set((state) => ({
          sessionsByUser: {
            ...state.sessionsByUser,
            [userKey]: [
              { id, title, createdAt: now, updatedAt: now, turns: [] },
              ...(state.sessionsByUser[userKey] ?? []),
            ],
          },
        }));
        return id;
      },
      renameSession: (userKey, sessionId, title) =>
        set((state) => ({
          sessionsByUser: updateSession(state.sessionsByUser, userKey, sessionId, (session) => ({
            ...session,
            title,
          })),
        })),
      deleteSession: (userKey, sessionId) =>
        set((state) => {
          const sessions = state.sessionsByUser[userKey];
          if (!sessions) return state;
          return {
            sessionsByUser: {
              ...state.sessionsByUser,
              [userKey]: sessions.filter((session) => session.id !== sessionId),
            },
          };
        }),
      appendTurns: (userKey, sessionId, turns) =>
        set((state) => ({
          sessionsByUser: updateSession(state.sessionsByUser, userKey, sessionId, (session) => ({
            ...session,
            turns: [...session.turns, ...turns],
            updatedAt: Date.now(),
          })),
        })),
      appendAssistantDelta: (userKey, sessionId, turnId, delta) =>
        set((state) => ({
          sessionsByUser: updateTurn(
            state.sessionsByUser,
            userKey,
            sessionId,
            turnId,
            (turn) => ({ ...turn, content: turn.content + delta }),
            { touch: true },
          ),
        })),
      patchTurn: (userKey, sessionId, turnId, patch) =>
        set((state) => ({
          sessionsByUser: updateTurn(
            state.sessionsByUser,
            userKey,
            sessionId,
            turnId,
            (turn) => ({ ...turn, ...patch }),
          ),
        })),
      finalizeTurn: (userKey, sessionId, turnId, patch) =>
        set((state) => ({
          sessionsByUser: updateTurn(
            state.sessionsByUser,
            userKey,
            sessionId,
            turnId,
            (turn) => ({ ...turn, ...patch }),
            { touch: true },
          ),
        })),
      prepareRetry: (userKey, sessionId, turnId) =>
        set((state) => ({
          sessionsByUser: updateTurn(
            state.sessionsByUser,
            userKey,
            sessionId,
            turnId,
            (turn) => ({
              ...turn,
              content: "",
              status: "streaming",
              error: null,
              citations: undefined,
              images: undefined,
              traceId: null,
              refusalReason: null,
              feedback: null,
              feedbackReason: null,
            }),
            { touch: true },
          ),
        })),
      setSessionServerId: (userKey, sessionId, serverSessionId) =>
        set((state) => ({
          sessionsByUser: updateSession(state.sessionsByUser, userKey, sessionId, (session) => ({
            ...session,
            serverSessionId,
          })),
        })),
      syncRemoteSessions: (userKey, summaries, total) =>
        set((state) => {
          const existing = state.sessionsByUser[userKey] ?? [];
          const summaryByServerId = new Map(
            summaries.map((summary) => [summary.session_id, summary]),
          );
          // 已加载条数达到服务端总数时才是完整列表；仅加载前几页时保留未出现在当前页的旧会话。
          const complete = summaryByServerId.size >= (total ?? summaries.length);

          // 1. 以服务端列表为准：同步已有会话元数据并保留本地消息缓存，完整列表下移除服务端已删除的会话。
          const merged: ChatSession[] = [];
          for (const session of existing) {
            // 未写入服务端的本地草稿/正在首次发送的会话保留，避免刷新列表时丢失。
            if (!session.serverSessionId) {
              merged.push(session);
              continue;
            }
            const summary = summaryByServerId.get(session.serverSessionId);
            if (!summary) {
              // 未加载完全部页时保留旧会话；正在流式生成的会话也保留，生成结束后会重新拉取列表。
              if (!complete || session.turns.some((turn) => turn.status === "streaming")) {
                merged.push(session);
              }
              continue;
            }
            const updatedAt = Math.max(
              session.updatedAt,
              parseTime(summary.updated_at, session.updatedAt),
            );
            const title = summary.title || session.title;
            const needsHydration =
              session.turns.length === 0 && summary.message_count > 0
                ? true
                : session.needsHydration;
            summaryByServerId.delete(session.serverSessionId);
            merged.push({ ...session, title, updatedAt, needsHydration });
          }

          // 2. 仅在服务端存在的会话先占位，选中时再拉取完整消息。
          const added: ChatSession[] = [...summaryByServerId.values()].map((summary) => {
            const createdAt = parseTime(summary.created_at, Date.now());
            return {
              id: summary.session_id,
              title: summary.title || "新对话",
              createdAt,
              updatedAt: parseTime(summary.updated_at, createdAt),
              serverSessionId: summary.session_id,
              needsHydration: summary.message_count > 0,
              turns: [],
            };
          });

          // 3. 按更新时间倒序合并，服务端列表为空时也会清除旧的已同步会话。
          const next = [...added, ...merged].sort((a, b) => b.updatedAt - a.updatedAt);
          return {
            sessionsByUser: {
              ...state.sessionsByUser,
              [userKey]: next,
            },
          };
        }),
      hydrateSession: (userKey, sessionId, detail) =>
        set((state) => ({
          sessionsByUser: updateSession(state.sessionsByUser, userKey, sessionId, (session) => {
            const createdAt = parseTime(detail.created_at, session.createdAt);
            const turns: ChatTurn[] = detail.messages.map((message, index) => {
              const turnCreatedAt = parseTime(message.created_at, createdAt + index);
              if (message.role === "user") {
                return {
                  id: message.id || `${detail.session_id}-u-${index}`,
                  role: "user",
                  content: message.content,
                  createdAt: turnCreatedAt,
                  status: "done",
                };
              }
              return {
                id: message.id || `${detail.session_id}-a-${index}`,
                role: "assistant",
                content: message.content,
                createdAt: turnCreatedAt,
                status: message.refused ? "refused" : "done",
                citations: message.citations,
                images: message.images,
                traceId: message.trace_id,
                refusalReason: message.refusal_reason,
                error: null,
                feedback: null,
              };
            });
            return {
              ...session,
              title: detail.title || session.title,
              createdAt,
              updatedAt: parseTime(detail.updated_at, session.updatedAt),
              serverSessionId: detail.session_id,
              needsHydration: false,
              turns,
            };
          }),
        })),
      setTurnFeedback: (userKey, sessionId, turnId, rating, reason = null) =>
        set((state) => ({
          sessionsByUser: updateTurn(
            state.sessionsByUser,
            userKey,
            sessionId,
            turnId,
            (turn) => ({ ...turn, feedback: rating, feedbackReason: reason }),
          ),
        })),
    }),
);
