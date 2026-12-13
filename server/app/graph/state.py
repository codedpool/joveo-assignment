"""The graph's typed state.

Fields with an `Annotated[..., reducer]` are merged when several writers touch them (parallel
batch workers, repeated fetches); every other field is simply overwritten by the last writer.
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from app.schemas.analysis import BatchAnalysis, MarketStats
from app.schemas.brief import MarketBrief
from app.schemas.plan import PlanDecision, SearchPlan
from app.schemas.posting import Posting, RawPosting, SearchLogEntry
from app.schemas.prefs import UserPrefs
from app.schemas.request import QA, ClarityAssessment, HiringRequest


class AgentState(TypedDict, total=False):
    # --- intake and clarification -----------------------------------------------------------
    request: HiringRequest  # what the user asked for (updated when answers resolve ambiguity)
    user_id: str  # key for long-term preferences
    preferences: UserPrefs  # loaded from the Store at the start of the run
    clarity: ClarityAssessment  # latest "is this clear?" verdict
    qa_log: Annotated[list[QA], operator.add]  # every question asked and answer given
    clarify_rounds: int  # pauses used so far (capped)
    # --- planning ---------------------------------------------------------------------------
    plan: SearchPlan  # titles, country, location, window, target size
    plan_decision: PlanDecision  # the user's response to the plan-approval pause
    plan_rounds: int  # times the plan was (re)drafted
    # --- fetching (tool loop) ---------------------------------------------------------------
    messages: Annotated[list[AnyMessage], add_messages]  # only used by the fetch tool loop
    raw_postings: Annotated[list[RawPosting], operator.add]  # everything the tool returned
    search_log: Annotated[list[SearchLogEntry], operator.add]  # each API request made
    market_total: int | None  # total matches the API reports for the main query
    postings: list[Posting]  # deduplicated candidates
    n_duplicates_removed: int
    retries: int  # broaden attempts used (max 2)
    fetch_blocked: bool  # jobs API budget exhausted: stop fetching and broadening
    # --- analysis ---------------------------------------------------------------------------
    batch_results: Annotated[list[BatchAnalysis], operator.add]  # fan-in from parallel workers
    stats: MarketStats  # deterministic numbers
    # --- output -----------------------------------------------------------------------------
    brief: MarketBrief
    brief_markdown: str
    warnings: Annotated[list[str], operator.add]  # problems met, surfaced in run notes
    assumptions: Annotated[list[str], operator.add]  # assumptions made, surfaced in run notes
