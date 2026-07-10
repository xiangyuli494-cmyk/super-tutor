"""
Agent 工厂 — 创建 LangChain Agent (v1.3+ API)。

使用新的 langchain.agents.create_agent() 创建 agent，
返回 CompiledStateGraph 实例。
"""

from __future__ import annotations

import logging
from typing import Any

from langchain.agents import AgentState, create_agent
from langchain_core.messages import SystemMessage

from backend.agent.prompts import SYSTEM_PROMPT as SYSTEM_PROMPT_TEXT
from backend.tools.rag_tool import retrieve_context
from backend.tools.quiz_tool import generate_questions, grade_answer
from backend.tools.kb_tool import get_kb_summary, get_mastery, get_wrong_questions
from backend.tools.socratic_tool import start_socratic, continue_socratic
from backend.tools.manage_tool import manage_materials, manage_knowledge

logger = logging.getLogger(__name__)


def create_tutor_agent(
    llm: Any,
    db: Any = None,
    vectorstore: Any = None,
    session_id: str = "",
) -> Any:
    """创建 Super Tutor Agent (LangChain 1.3+ CompiledStateGraph)。

    Args:
        llm: LangChain BaseChatModel 实例。
        db: 数据库连接（aiosqlite）。
        vectorstore: 可选的 FAISS vectorstore。
        session_id: 当前会话 ID。

    Returns:
        CompiledStateGraph: Agent 编译后的状态图。
    """
    tools = [
        retrieve_context(vectorstore=vectorstore),
        generate_questions(db=db),
        grade_answer(db=db, llm=llm),
        get_kb_summary(db=db),
        get_mastery(db=db),
        get_wrong_questions(db=db),
        start_socratic(db=db, llm=llm),
        continue_socratic(llm=llm, db=db),
        manage_materials(db=db),
        manage_knowledge(db=db),
    ]

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT_TEXT,
        name="super_tutor_agent",
    )

    logger.info("Tutor Agent created (session=%s)", session_id[:8] if session_id else "new")
    return agent
