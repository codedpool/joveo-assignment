"""Assemble the StateGraph.

load_preferences -> intake -> assess_clarity --(unclear)--> clarify (INTERRUPT) -> assess_clarity
                                    |(clear)
                                    v
                   plan_search -> approve_plan (INTERRUPT) --(rejected)--> plan_search
                                    |(approved / edited)
                                    v
     fetch_agent <-> tools -> dedupe_filter -> check_enough --(too few, max 2 retries)--+
          ^                                        |                                    |
          +----------------- broaden_search <------|------------------------------------+
                                                   |(enough, or retries used up)
                                                   v
                         analyze_batch x N (Send, parallel) -> merge_analysis -> write_brief
                                                   -> save_preferences -> END
"""

from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.graph import routing
from app.graph.deps import Deps
from app.graph.nodes.analysis import make_analyze_batch, make_merge_analysis
from app.graph.nodes.approve_plan import make_approve_plan
from app.graph.nodes.assess_clarity import make_assess_clarity
from app.graph.nodes.broaden_search import make_broaden_search
from app.graph.nodes.check_enough import make_check_enough
from app.graph.nodes.clarify import make_clarify
from app.graph.nodes.dedupe_filter import make_dedupe_filter
from app.graph.nodes.fetch_agent import make_fetch_agent
from app.graph.nodes.intake import make_intake
from app.graph.nodes.plan_search import make_plan_search
from app.graph.nodes.preferences import make_load_preferences, make_save_preferences
from app.graph.nodes.write_brief import make_write_brief
from app.graph.state import AgentState


def build_graph(deps: Deps, checkpointer: BaseCheckpointSaver | None = None):
    s = deps.settings
    g = StateGraph(AgentState)

    g.add_node("load_preferences", make_load_preferences())
    g.add_node("intake", make_intake())
    g.add_node("assess_clarity", make_assess_clarity(deps))
    g.add_node("clarify", make_clarify())
    g.add_node("plan_search", make_plan_search(deps))
    g.add_node("approve_plan", make_approve_plan(deps))
    g.add_node("fetch_agent", make_fetch_agent(deps))
    g.add_node("tools", ToolNode([deps.search_tool]))
    g.add_node("dedupe_filter", make_dedupe_filter())
    g.add_node("check_enough", make_check_enough(s))
    g.add_node("broaden_search", make_broaden_search(deps))
    g.add_node("analyze_batch", make_analyze_batch(deps))
    g.add_node("merge_analysis", make_merge_analysis())
    g.add_node("write_brief", make_write_brief(deps))
    g.add_node("save_preferences", make_save_preferences())

    g.add_edge(START, "load_preferences")
    g.add_edge("load_preferences", "intake")
    g.add_edge("intake", "assess_clarity")
    g.add_conditional_edges(
        "assess_clarity",
        routing.route_after_clarity,
        {"clarify": "clarify", "plan_search": "plan_search"},
    )
    g.add_edge("clarify", "assess_clarity")
    g.add_edge("plan_search", "approve_plan")
    g.add_conditional_edges(
        "approve_plan",
        routing.make_route_after_plan_decision(s),
        {"plan_search": "plan_search", "fetch_agent": "fetch_agent"},
    )
    g.add_conditional_edges(
        "fetch_agent",
        routing.make_route_after_fetch_agent(s),
        {"tools": "tools", "dedupe_filter": "dedupe_filter"},
    )
    g.add_edge("tools", "fetch_agent")
    g.add_edge("dedupe_filter", "check_enough")
    g.add_conditional_edges(
        "check_enough",
        routing.make_route_after_check(s),
        ["broaden_search", "merge_analysis", "analyze_batch"],
    )
    g.add_edge("broaden_search", "fetch_agent")
    g.add_edge("analyze_batch", "merge_analysis")
    g.add_edge("merge_analysis", "write_brief")
    g.add_edge("write_brief", "save_preferences")
    g.add_edge("save_preferences", END)
    return g.compile(checkpointer=checkpointer, store=deps.store)
