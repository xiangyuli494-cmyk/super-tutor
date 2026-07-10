"""
API: /api/ask — SSE 流式聊天端点。

请求: POST {question, session_id?}
响应: text/event-stream (SSE)
事件: text / tool_start / tool_end / done / error

使用 LangChain 1.3+ create_agent 返回的 CompiledStateGraph。
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage, AIMessage
from pydantic import BaseModel

from backend.api.auth import verify_token
from backend.db.connection import get_connection
from backend.agent.factory import create_tutor_agent
from backend.agent.prompts import SYSTEM_PROMPT
from backend.llm.client import create_llm_for_agent

logger = logging.getLogger(__name__)
router = APIRouter()


class AskRequest(BaseModel):
    question: str
    session_id: str | None = None


@router.post("/api/ask", dependencies=[Depends(verify_token)])
async def ask(req: AskRequest):
    """聊天接口 — 接收用户问题，以 SSE 流式返回 LLM 回答。"""
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "问题不能为空")

    db = await get_connection()

    from backend.db.chat import create_session, insert_message, list_messages

    if req.session_id:
        session_id = req.session_id
        history = await list_messages(db, session_id)
    else:
        session_id = await create_session(db, title=question[:50])
        history = []

    await insert_message(db, session_id, "user", question)

    async def event_stream() -> AsyncGenerator[str, None]:
        try:
            llm = create_llm_for_agent()

            from backend.rag.indexer import load_index
            vectorstore = load_index("faiss-index", "default")

            agent = create_tutor_agent(
                llm=llm,
                db=db,
                vectorstore=vectorstore,
                session_id=session_id,
            )

            # 构建消息列表（含历史上下文）
            messages = []
            for msg in history[-12:]:  # 最近 12 条
                if msg["role"] == "user":
                    messages.append(HumanMessage(content=msg["content"]))
                else:
                    messages.append(AIMessage(content=msg["content"]))
            messages.append(HumanMessage(content=question))

            # 使用 astream_events 流式输出（提高递归上限防止长对话卡住）
            full_response = ""
            async for event in agent.astream_events(
                {"messages": messages},
                config={"recursion_limit": 50},
                version="v2",
            ):
                kind = event.get("event")

                if kind == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk", {})
                    if hasattr(chunk, "content") and chunk.content:
                        full_response += chunk.content
                        yield _sse_text(chunk.content)

                elif kind == "on_tool_start":
                    tool_name = event.get("name", "unknown")
                    yield _sse_tool_start(tool_name)

                elif kind == "on_tool_end":
                    tool_name = event.get("name", "unknown")
                    output = event.get("data", {}).get("output", "")
                    yield _sse_tool_end(tool_name, str(output))

            if full_response:
                await insert_message(db, session_id, "assistant", full_response)

            yield _sse_done(session_id)

        except Exception as exc:
            logger.exception("Agent error")
            yield _sse_error(f"处理请求时出错: {exc}")
        finally:
            await db.close()

    from fastapi.responses import StreamingResponse
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse_text(c: str) -> str:
    return f"data: {json.dumps({'t': 'text', 'c': c}, ensure_ascii=False)}\n\n"


def _sse_tool_start(name: str) -> str:
    return f"data: {json.dumps({'t': 'tool_start', 'name': name})}\n\n"


def _sse_tool_end(name: str, output: str = "") -> str:
    return f"data: {json.dumps({'t': 'tool_end', 'name': name, 'output': output[:200]})}\n\n"


def _sse_done(session_id: str) -> str:
    return f"data: {json.dumps({'t': 'done', 'session_id': session_id})}\n\n"


def _sse_error(c: str) -> str:
    return f"data: {json.dumps({'t': 'error', 'c': c}, ensure_ascii=False)}\n\n"
