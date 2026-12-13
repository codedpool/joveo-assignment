"""Checkpointer setup.

The checkpointer stores graph state at every step, which is what lets a run pause at
`interrupt()` and resume later on the same `thread_id`. Our state holds Pydantic models, so
their types are registered with the serializer explicitly instead of relying on the
"unregistered type" fallback that LangGraph is phasing out.
"""

from __future__ import annotations

import importlib
import inspect

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from pydantic import BaseModel

SCHEMA_MODULES = (
    "app.schemas.request",
    "app.schemas.plan",
    "app.schemas.posting",
    "app.schemas.analysis",
    "app.schemas.brief",
    "app.schemas.prefs",
)


def schema_types() -> list[tuple[str, str]]:
    """(module, class name) for every Pydantic model our state can contain."""
    found: list[tuple[str, str]] = []
    for module_name in SCHEMA_MODULES:
        module = importlib.import_module(module_name)
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseModel) and obj.__module__ == module_name:
                found.append((module_name, name))
    return found


def make_checkpointer() -> MemorySaver:
    return MemorySaver(serde=JsonPlusSerializer(allowed_msgpack_modules=schema_types()))
