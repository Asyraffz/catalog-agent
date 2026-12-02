"""Agent assembly: create_agent from langchain.agents (langchain==1.0.4)."""

from __future__ import annotations

import os
from typing import Any, Optional

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

from app.middleware import ModelCallLogMiddleware, StateContextMiddleware
from app.prompts import SYSTEM_PROMPT
from app.state import AgentState
from app.tools import TOOLS

DEFAULT_MODEL = "openai:gpt-4.1-mini"


def build_agent(model: Optional[Any] = None, checkpointer: Optional[Any] = None):
    """`model` may be a chat model instance (tests pass a scripted fake) or None
    to use $CATALOG_AGENT_MODEL, e.g. "openai:gpt-4.1-mini" or
    "anthropic:claude-sonnet-4-5" or "google_genai:gemini-2.5-flash"."""
    if model is None:
        # max_retries: free-tier keys return 429 when over the per-minute limit
        model = init_chat_model(os.getenv("CATALOG_AGENT_MODEL", DEFAULT_MODEL),
                                temperature=0, max_retries=6)
    return create_agent(
        model=model,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[ModelCallLogMiddleware(), StateContextMiddleware()],
        state_schema=AgentState,
        checkpointer=checkpointer or InMemorySaver(),
    )
