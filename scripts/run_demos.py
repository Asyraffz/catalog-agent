"""Run the three demo conversations against the live agent and write
transcripts (user turns, tool calls, tool results, replies, state) to demo/.

Run:  python scripts/run_demos.py            (needs a model API key in .env)
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402
from langchain_core.messages import HumanMessage  # noqa: E402

from app.agent import build_agent  # noqa: E402
from app.reducers import normalize_shortlist  # noqa: E402
from app.services.context import message_text  # noqa: E402

DEMOS = {
    "1_ambiguous_search": [
        "I need a PG16 cable gland",
        "the brass one",
    ],
    "2_state_across_turns": [
        "Add 5 of FST-HB-M12X50 to my list",
        "Also 10 M12 hex nuts please",
        "Actually make it 3 more of those hex bolts",
        "Add 4 M12 flat washers and 2 more hex nuts",   # batch bonus: one turn
        "Show me my shortlist",
    ],
    "3_error_cases": [
        "Add 2 tape measures",
        "Make that -3 tape measures instead, add them",
        "Add product P-0003 too",
        "What are the details of P-9999?",
    ],
}


def _short(text: str, n: int = 400) -> str:
    return text if len(text) <= n else text[:n] + f"... [{len(text)} chars]"


async def run_demo(name: str, turns: list[str]) -> str:
    agent = build_agent()
    cfg = {"configurable": {"thread_id": f"{name}-{uuid.uuid4().hex[:6]}"}}
    out = [f"# Demo: {name.replace('_', ' ')}", ""]
    seen = 0
    delay = float(os.getenv("CATALOG_AGENT_TURN_DELAY", "0"))
    for t in turns:
        if delay and seen:
            await asyncio.sleep(delay)  # stay under free-tier per-minute limits
        state = await agent.ainvoke({"messages": [HumanMessage(t)]}, cfg)
        msgs = state["messages"]
        for m in msgs[seen:]:
            if m.type == "human":
                out += [f"**User:** {message_text(m)}", ""]
            elif m.type == "ai":
                for tc in m.tool_calls or []:
                    out.append(f"> tool call `{tc['name']}({json.dumps(tc['args'])})`")
                text = message_text(m)
                if text:
                    out += ["", f"**Agent:** {text}", ""]
            elif m.type == "tool":
                out.append(f"> tool result `{m.name}`: `{_short(str(m.content))}`")
        seen = len(msgs)
        sl = normalize_shortlist(state.get("shortlist"))
        sel = state.get("selected_product")
        out += [f"_state: selected={sel['id'] if sel else None}, "
                f"shortlist={[(i['id'], i['quantity']) for i in sl]}_", "", "---", ""]
    return "\n".join(out)


async def main() -> None:
    load_dotenv(ROOT / ".env")
    (ROOT / "demo").mkdir(exist_ok=True)
    for name, turns in DEMOS.items():
        md = await run_demo(name, turns)
        (ROOT / "demo" / f"{name}.md").write_text(md, encoding="utf-8")
        print(md)


if __name__ == "__main__":
    asyncio.run(main())
