"""Run the agent from the terminal, handling both pauses interactively.

    python scripts/run_cli.py "Data Analyst" "Bangalore" --live --out ../samples/run1
    printf 'Software\nAustin\n' | python scripts/run_cli.py "Engineer" "Texas" --live

Pauses read from stdin, so answers can be piped in for reproducible sample runs.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langgraph.types import Command  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.core.errors import AgentError  # noqa: E402
from app.core.runtime import build_runtime  # noqa: E402
from app.schemas.request import HiringRequest  # noqa: E402


def ask(prompt: str) -> str:
    print(prompt, end="", flush=True)
    line = sys.stdin.readline()
    if not line:
        return ""
    print(line.rstrip())  # echo so piped runs read like a transcript
    return line.strip()


def handle_interrupt(payload: dict) -> object:
    if payload["type"] == "clarify":
        print(f"\n--- The agent needs a little more detail (round {payload['round']}) ---")
        if payload.get("ambiguities"):
            print("Unclear:", "; ".join(payload["ambiguities"]))
        answers = []
        for q in payload["questions"]:
            answers.append(ask(f"? {q}\n> "))
        return answers
    plan = payload["plan"]
    print("\n--- Proposed search plan ---")
    print(json.dumps(plan, indent=2))
    choice = ask("Approve? [Enter = approve, e = edit location/titles, r = reject]: ").lower()
    if choice.startswith("r"):
        return {"action": "reject", "feedback": ask("What should change? ")}
    if choice.startswith("e"):
        titles = ask(f"Title variants, comma separated [{', '.join(plan['title_variants'])}]: ")
        where = ask(f"Location [{plan['location']}]: ")
        edited = dict(plan)
        if titles:
            edited["title_variants"] = [t.strip() for t in titles.split(",") if t.strip()]
        if where:
            edited["location"] = where
        return {"action": "edit", "plan": edited}
    return {"action": "approve"}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("role")
    ap.add_argument("location")
    ap.add_argument("--seniority")
    ap.add_argument("--currency")
    ap.add_argument("--live", action="store_true", help="allow real Adzuna calls (cache first)")
    ap.add_argument("--auto-plan", action="store_true", help="skip the plan approval pause")
    ap.add_argument("--user", default="cli-user")
    ap.add_argument("--out", type=Path, help="folder for brief.json, brief.md, questions.json")
    args = ap.parse_args()

    overrides: dict = {"auto_approve_plan": args.auto_plan}
    if args.live:
        overrides["jobs_mode"] = "live"
    rt = build_runtime(Settings(**overrides))
    graph = rt.graph
    cfg = {"configurable": {"thread_id": f"cli-{uuid.uuid4().hex[:8]}"}}
    request = HiringRequest(
        role=args.role, location=args.location, seniority=args.seniority, currency=args.currency
    )
    payload: object = {"request": request, "user_id": args.user}
    asked: list[dict] = []

    try:
        while True:
            pending = None
            async for update in graph.astream(payload, cfg, stream_mode="updates"):
                for node, delta in update.items():
                    if node == "__interrupt__":
                        pending = delta[0].value
                    else:
                        print(f"[{node}]")
            if pending is None:
                break
            asked.append(pending)
            payload = Command(resume=handle_interrupt(pending))
    except AgentError as e:
        print(f"\nRun stopped: {e}")
        return 1

    state = (await graph.aget_state(cfg)).values
    brief = state["brief"]
    print("\n" + state["brief_markdown"])
    print(f"Adzuna calls used so far: {rt.budget.used}/{rt.settings.adzuna_hard_cap}")
    print(f"LLM spend so far: ${rt.spend.total_usd:.4f} of ${rt.spend.hard_cap_usd:.2f}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "brief.json").write_text(brief.model_dump_json(indent=2), encoding="utf-8")
        (args.out / "brief.md").write_text(state["brief_markdown"], encoding="utf-8")
        questions = {
            "pauses": asked,
            "questions_and_answers": [q.model_dump() for q in state.get("qa_log", [])],
        }
        (args.out / "questions.json").write_text(json.dumps(questions, indent=2), encoding="utf-8")
        print(f"Saved to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
