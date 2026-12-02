"""Middleware wrapping the model call.

StateContextMiddleware
    Before every model call, appends a rendered snapshot of graph state
    (selected product, shortlist, ids the tools have returned) to the system
    prompt, and - when the last message is a needs_clarification result -
    a hard instruction to relay the tool's question verbatim. The model never
    has to reconstruct state from a long transcript, and it is told which ids
    are legitimate on every turn.

ModelCallLogMiddleware
    Times each model call and logs which tools it asked for. Cheap
    observability; also where retries / budgets would go.
"""

from __future__ import annotations

import dataclasses
import logging
import time
from typing import Any, Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

from app.services.context import render_state_context

log = logging.getLogger("catalog_agent")


def _override(request: ModelRequest, **kw: Any) -> ModelRequest:
    if hasattr(request, "override"):
        return request.override(**kw)
    return dataclasses.replace(request, **kw)


class StateContextMiddleware(AgentMiddleware):
    def _augment(self, request: ModelRequest) -> ModelRequest:
        ctx = render_state_context(request.state or {}, request.messages)
        return _override(request, system_prompt=(request.system_prompt or "") + "\n" + ctx)

    def wrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        return handler(self._augment(request))

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        return await handler(self._augment(request))


class ModelCallLogMiddleware(AgentMiddleware):
    @staticmethod
    def _log(started: float, response: Any) -> None:
        msgs = getattr(response, "result", None) or [response]
        calls = [tc["name"] for m in msgs for tc in (getattr(m, "tool_calls", None) or [])]
        log.info("model call %.0f ms -> %s", (time.perf_counter() - started) * 1000,
                 calls or "text reply")

    def wrap_model_call(self, request, handler):
        t = time.perf_counter()
        resp = handler(request)
        self._log(t, resp)
        return resp

    async def awrap_model_call(self, request, handler):
        t = time.perf_counter()
        resp = await handler(request)
        self._log(t, resp)
        return resp
