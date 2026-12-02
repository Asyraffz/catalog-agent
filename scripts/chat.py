"""Interactive chat with the agent.

Run:  python scripts/chat.py           (add -v to see tool calls)
Commands: /state shows graph state, /new starts a new thread, /quit exits.
"""

from __future__ import annotations

import asyncio
import json
import logging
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


async def main() -> None:
    load_dotenv(ROOT / ".env")
    verbose = "-v" in sys.argv
    if verbose:
        logging.basicConfig(level=logging.INFO, format="  · %(message)s")
    agent = build_agent()
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
    print("Catalog assistant. /state, /new, /quit\n")
    while True:
        try:
            text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text == "/quit":
            break
        if text == "/new":
            cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
            print("(new conversation)\n")
            continue
        if text == "/state":
            st = (await agent.aget_state(cfg)).values
            print(json.dumps({
                "selected_product": st.get("selected_product"),
                "shortlist": normalize_shortlist(st.get("shortlist")),
                "seen_product_ids": st.get("seen_product_ids"),
            }, indent=2, ensure_ascii=False))
            continue
        before = len((await agent.aget_state(cfg)).values.get("messages", []))
        st = await agent.ainvoke({"messages": [HumanMessage(text)]}, cfg)
        for m in st["messages"][before + 1:]:
            if verbose and m.type == "ai":
                for tc in m.tool_calls or []:
                    print(f"  → {tc['name']}({json.dumps(tc['args'])})")
            if verbose and m.type == "tool":
                print(f"  ← {m.name}: {str(m.content)[:160]}")
        print(f"\nagent> {message_text(st['messages'][-1])}\n")


if __name__ == "__main__":
    asyncio.run(main())
