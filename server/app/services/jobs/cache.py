"""On-disk cache of raw API responses, keyed by the search parameters.

Raw JSON is stored (not our parsed model) so parsing can improve without spending API calls.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.services.jobs.base import SearchParams


class ResponseCache:
    def __init__(self, directory: Path) -> None:
        self._dir = directory

    @staticmethod
    def key(params: SearchParams) -> str:
        canonical = json.dumps(params.model_dump(), sort_keys=True)
        return hashlib.sha1(canonical.encode()).hexdigest()[:20]

    def _path(self, params: SearchParams) -> Path:
        return self._dir / f"{params.country}_{self.key(params)}.json"

    def get(self, params: SearchParams) -> dict[str, Any] | None:
        try:
            entry = json.loads(self._path(params).read_text(encoding="utf-8"))
            return entry["response"]
        except (OSError, ValueError, KeyError):
            return None

    def put(self, params: SearchParams, response: dict[str, Any]) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "params": params.model_dump(),
            "fetched_at": datetime.now(UTC).isoformat(),
            "response": response,
        }
        path = self._path(params)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entry), encoding="utf-8")
        tmp.replace(path)
