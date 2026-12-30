"""问候和闲聊节点：不触发知识库检索，闲聊最多成功调用三次。"""

from __future__ import annotations

from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langgraph.config import get_stream_writer
from langgraph.runtime import Runtime

from app.agent.llm import bind_session_llm
from app.agent.messages import build_assistant_message
from app.agent.prompts import (
    CHITCHAT_LIMIT,
    CHITCHAT_LIMIT_ANSWER,
    CHITCHAT_SYSTEM_PROMPT,
    GREETING_ANSWER,
)
from app.agent.state import ChatContext, ChatState
from app.core.config import get_settings

# 闲聊 agent 最多带入的历史消息条数。
MAX_CHITCHAT_HISTORY_MESSAGES = 6
# SSE 流式输出时闲聊增量的自定义事件类型。
CHITCHAT_DELTA_EVENT = "chitchat_delta"


async def reply_greeting_node(state: ChatState) -> dict[str, Any]:
    """对纯问候返回固定文案，不调用检索和模型。"""
    # 1. 固定问候写入回答和消息历史，引用、图片等字段已由分类节点清空。
    return {
        "messages": [build_assistant_message(state, GREETING_ANSWER)],
        "answer": GREETING_ANSWER,
    }


def build_chitchat_node(llm: BaseChatModel) -> Any:
    """创建闲聊节点，节点内调用无独立 checkpointer 的闲聊 agent。

    参数:
        llm: 已初始化的对话模型。

    返回值:
        可注册到父图的异步闲聊节点函数。
    """

    async def chitchat_node(
        state: ChatState,
        runtime: Runtime[ChatContext],
    ) -> dict[str, Any]:
        """处理闲聊：超过上限返回固定文案，否则在节点内调用无 checkpointer 的闲聊 agent。"""
        # 1. 每个会话最多成功调用 CHITCHAT_LIMIT 次闲聊 agent。
        count = int(state.get("chitchat_count", 0))
        if count >= CHITCHAT_LIMIT:
            return {
                "messages": [build_assistant_message(state, CHITCHAT_LIMIT_ANSWER)],
                "answer": CHITCHAT_LIMIT_ANSWER,
            }

        # 2. 闲聊子 agent 不传 checkpointer，单独限制较小 max_tokens，并按配置携带会话请求头。
        chitchat_llm = bind_session_llm(
            llm,
            runtime.context.session_id,
            max_tokens=get_settings().model.llm.chitchat_max_tokens,
        )
        chitchat_agent = create_agent(
            model=chitchat_llm,
            tools=[],
            system_prompt=CHITCHAT_SYSTEM_PROMPT,
        )
        history = state.get("messages", [])[-MAX_CHITCHAT_HISTORY_MESSAGES:]

        # 3. 遍历子 agent 流，把模型增量写入父图 custom 流，用于 SSE 逐 token 推送。
        writer = get_stream_writer()
        streamed_answer = ""
        final_answer = ""
        async for mode, chunk in chitchat_agent.astream(
            {"messages": history},
            stream_mode=["messages", "values"],
        ):
            if mode == "messages":
                message, _ = chunk
                delta = message.content if isinstance(message.content, str) else ""
                if delta:
                    streamed_answer += delta
                    writer({"type": CHITCHAT_DELTA_EVENT, "delta": delta})

            elif mode == "values":
                messages = chunk.get("messages", [])
                if (
                    messages
                    and isinstance(messages[-1], AIMessage)
                    and isinstance(messages[-1].content, str)
                    and messages[-1].content
                ):
                    final_answer = messages[-1].content

        # 4. 优先使用子 agent 最终消息，兜底使用流式增量拼接结果，并写入父图消息历史。
        answer = final_answer or streamed_answer
        return {
            "messages": [build_assistant_message(state, answer)],
            "answer": answer,
            "chitchat_count": count + 1,
        }

    return chitchat_node
