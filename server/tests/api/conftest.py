import json

import httpx
import pytest

from app.core.runtime import Runtime
from app.main import create_app
from app.services.brief_store import BriefStore
from app.services.jobs.budget import CallBudget
from app.services.spend import SpendTracker
from tests.graph.helpers import make_app


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.replace("\r\n", "\n").strip().split("\n\n"):
        name, data = "message", ""
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data += line[5:].strip()
        if data:
            events.append((name, json.loads(data)))
    return events


@pytest.fixture
def make_client(tmp_path):
    def build(chat, jobs, **settings) -> httpx.AsyncClient:
        graph, deps = make_app(chat, jobs, **settings)
        runtime = Runtime(
            settings=deps.settings,
            graph=graph,
            spend=SpendTracker(tmp_path / "spend.json", 1.0),
            budget=CallBudget(tmp_path / "budget.json", 25, 4, already_used=2),
            store=deps.store,
            briefs=BriefStore(tmp_path / "briefs"),
        )
        transport = httpx.ASGITransport(app=create_app(runtime))
        return httpx.AsyncClient(transport=transport, base_url="http://test")

    return build
