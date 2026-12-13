"""Human-in-the-loop pause #1: ask the user 1-3 questions and resume with their answers."""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt

from app.graph.state import AgentState
from app.schemas.request import QA

NO_ANSWER = "(no answer given)"


def normalise_answers(raw: Any, questions: list[str]) -> list[str]:
    """Accept {question|index: answer}, a list aligned with the questions, or one string."""
    if isinstance(raw, dict):
        answers = []
        for i, q in enumerate(questions):
            value = raw.get(q, raw.get(str(i), raw.get(i)))
            answers.append(str(value).strip() if value is not None else "")
    elif isinstance(raw, list | tuple):
        answers = [str(a).strip() if a is not None else "" for a in raw]
        answers += [""] * (len(questions) - len(answers))
    elif raw is None:
        answers = []
    else:
        answers = [str(raw).strip()]
    answers += [""] * (len(questions) - len(answers))
    return [a or NO_ANSWER for a in answers[: len(questions)]]


def make_clarify():
    async def clarify(state: AgentState) -> dict:
        # Nothing with side effects may run before interrupt(): on resume LangGraph re-executes
        # this node from the top, and interrupt() then returns the user's answer.
        clarity = state["clarity"]
        rounds = state.get("clarify_rounds", 0)
        questions = clarity.questions
        raw = interrupt(
            {
                "type": "clarify",
                "round": rounds + 1,
                "questions": questions,
                "ambiguities": clarity.ambiguities,
                "default_if_unanswered": clarity.defaults_if_unanswered,
            }
        )
        answers = normalise_answers(raw, questions)
        return {
            "qa_log": [
                QA(question=q, answer=a, round=rounds + 1)
                for q, a in zip(questions, answers, strict=True)
            ],
            "clarify_rounds": rounds + 1,
        }

    return clarify
