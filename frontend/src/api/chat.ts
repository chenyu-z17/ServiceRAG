import { ENDPOINTS } from "./endpoints";
import { ApiError } from "./errors";
import {
  API_BASE_URL,
  apiRequest,
  buildAuthHeaders,
  triggerUnauthorized,
} from "./http";
import { readSSEStream } from "./sse";
import type {
  ApiEnvelope,
  ChatRequest,
  ChatResponse,
  ChatSessionDetail,
  ChatSessionSummary,
  ListChatSessionsParams,
  PageResult,
} from "./types";

export interface ChatStreamHandlers {
  onToken: (delta: string) => void;
  onResult: (result: ChatResponse) => void;
}

function parseEnvelope<T>(data: string): ApiEnvelope<T> {
  try {
    return JSON.parse(data) as ApiEnvelope<T>;
  } catch {
    throw new ApiError({
      status: 0,
      code: "STREAM_PARSE_ERROR",
      message: "流式响应解析失败",
    });
  }
}

async function parseErrorEnvelope(response: Response): Promise<ApiEnvelope<unknown> | null> {
  try {
    const text = await response.text();
    return text ? (JSON.parse(text) as ApiEnvelope<unknown>) : null;
  } catch {
    return null;
  }
}

export const chatApi = {
  /** 当前用户的对话记录列表：GET /api/v1/chat/sessions */
  listSessions(
    params: ListChatSessionsParams = {},
    signal?: AbortSignal,
  ): Promise<PageResult<ChatSessionSummary>> {
    return apiRequest<PageResult<ChatSessionSummary>>(ENDPOINTS.chatSessions, {
      query: {
        page: params.page ?? 1,
        page_size: params.page_size ?? 20,
      },
      signal,
    });
  },

  /** 对话详情与历史消息：GET /api/v1/chat/sessions/{session_id} */
  getSession(sessionId: string, signal?: AbortSignal): Promise<ChatSessionDetail> {
    return apiRequest<ChatSessionDetail>(ENDPOINTS.chatSession(sessionId), { signal });
  },

  /** 删除当前用户的对话记录：DELETE /api/v1/chat/sessions/{session_id} */
  deleteSession(sessionId: string): Promise<null> {
    return apiRequest<null>(ENDPOINTS.chatSession(sessionId), { method: "DELETE" });
  },

  /** 非流式问答：POST /api/v1/chat（stream=false） */
  chat(body: Omit<ChatRequest, "stream">, signal?: AbortSignal): Promise<ChatResponse> {
    return apiRequest<ChatResponse>(ENDPOINTS.chat, {
      method: "POST",
      body: { ...body, stream: false },
      signal,
    });
  },

  /**
   * 流式问答：POST /api/v1/chat（stream=true, SSE）。
   * 浏览器原生 EventSource 不支持自定义 Authorization 头，因此使用 fetch + ReadableStream。
   */
  async streamChat(
    body: Omit<ChatRequest, "stream">,
    handlers: ChatStreamHandlers,
    signal?: AbortSignal,
  ): Promise<void> {
    const url = `${API_BASE_URL}${ENDPOINTS.chat}`;
    let response: Response;
    try {
      response = await fetch(url, {
        method: "POST",
        headers: buildAuthHeaders({
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        }),
        body: JSON.stringify({ ...body, stream: true }),
        signal,
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError({
        status: 0,
        code: "NETWORK_ERROR",
        message: "无法连接到服务，请检查网络或确认后端已启动",
      });
    }

    if (!response.ok) {
      const envelope = await parseErrorEnvelope(response);
      if (response.status === 401) triggerUnauthorized();
      throw new ApiError({
        status: response.status,
        code: envelope?.code ?? "HTTP_ERROR",
        message: envelope?.message ?? `问答请求失败（HTTP ${response.status}）`,
      });
    }
    if (!response.body) {
      throw new ApiError({
        status: 0,
        code: "STREAM_UNAVAILABLE",
        message: "当前环境不支持流式响应",
      });
    }

    let receivedResult = false;
    await readSSEStream(response.body, ({ event, data }) => {
      if (event === "token") {
        const envelope = parseEnvelope<{ delta: string }>(data);
        if (envelope.code === "OK") handlers.onToken(envelope.data.delta);
        return;
      }
      if (event === "result") {
        const envelope = parseEnvelope<ChatResponse>(data);
        if (envelope.code !== "OK") {
          throw new ApiError({
            status: 500,
            code: envelope.code || "INTERNAL_ERROR",
            message: envelope.message || "问答生成失败",
          });
        }
        receivedResult = true;
        handlers.onResult(envelope.data);
        return;
      }
      if (event === "error") {
        const envelope = parseEnvelope<null>(data);
        throw new ApiError({
          status: 500,
          code: envelope.code || "INTERNAL_ERROR",
          message: envelope.message || "问答生成中断，请稍后重试",
        });
      }
    });

    if (!receivedResult) {
      throw new ApiError({
        status: 0,
        code: "STREAM_INCOMPLETE",
        message: "连接已中断，未收到完整回答",
      });
    }
  },
};
