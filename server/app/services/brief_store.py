"""Finished briefs saved as one JSON file each, so a restart or a refresh does not lose them."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_ID = re.compile(r"^[0-9a-f]{32}$")
KEEP_LATEST = 60  # older files are removed so the folder cannot grow without limit


class BriefStore:
    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def _path(self, brief_id: str) -> Path | None:
        # Ids come from the URL, so only the exact shape we generate may reach the file system.
        return self._dir / f"{brief_id}.json" if _ID.match(brief_id) else None

    def save(
        self,
        brief_id: str,
        user_id: str,
        brief: dict[str, Any],
        markdown: str,
        stats: dict[str, Any],
    ) -> None:
        path = self._path(brief_id)
        if path is None:
            return
        self._dir.mkdir(parents=True, exist_ok=True)
        request = brief.get("run_notes", {}).get("request", {})
        entry = {
            "id": brief_id,
            "user_id": user_id,
            "created_at": datetime.now(UTC).isoformat(),
            "role": request.get("role", ""),
            "location": request.get("location", ""),
            "outlook": brief.get("hiring_outlook", {}).get("label", ""),
            "n_relevant": stats.get("n_relevant", 0),
            "brief": brief,
            "markdown": markdown,
            "stats": stats,
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entry), encoding="utf-8")
        tmp.replace(path)
        self._prune()

    def get(self, brief_id: str) -> dict[str, Any] | None:
        path = self._path(brief_id)
        if path is None:
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def list(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """Newest first, without the heavy fields."""
        items: list[dict[str, Any]] = []
        for path in self._dir.glob("*.json") if self._dir.exists() else []:
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if entry.get("user_id") == user_id:
                items.append({k: entry[k] for k in _SUMMARY if k in entry})
        items.sort(key=lambda e: e["created_at"], reverse=True)
        return items[:limit]

    def _prune(self) -> None:
        files = sorted(self._dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[KEEP_LATEST:]:
            old.unlink(missing_ok=True)


_SUMMARY = ("id", "created_at", "role", "location", "outlook", "n_relevant")
