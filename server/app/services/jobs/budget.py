"""Call budget for the jobs API: a persistent lifetime cap plus a per-run cap."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from app.core.errors import BudgetExceeded


class CallBudget:
    """Counts real network calls. Cache hits never touch this."""

    def __init__(self, path: Path, hard_cap: int, max_per_run: int, already_used: int = 0) -> None:
        self._path = path
        self._hard_cap = hard_cap
        self._max_per_run = max_per_run
        self._lock = threading.Lock()
        self._per_run: dict[str, int] = {}
        self._used = self._load(already_used)

    def _load(self, seed: int) -> int:
        try:
            return int(json.loads(self._path.read_text(encoding="utf-8"))["used"])
        except (OSError, ValueError, KeyError):
            self._write(seed)
            return seed

    def _write(self, used: int) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps({"used": used, "cap": self._hard_cap}), encoding="utf-8")

    @property
    def used(self) -> int:
        return self._used

    @property
    def remaining(self) -> int:
        return max(self._hard_cap - self._used, 0)

    def run_used(self, run_id: str) -> int:
        return self._per_run.get(run_id, 0)

    def consume(self, run_id: str = "") -> None:
        """Reserve one network call, or raise `BudgetExceeded`."""
        with self._lock:
            if self._used >= self._hard_cap:
                raise BudgetExceeded(
                    f"Jobs API call budget exhausted ({self._used}/{self._hard_cap} used)"
                )
            if run_id and self.run_used(run_id) >= self._max_per_run:
                raise BudgetExceeded(
                    f"Per-run call limit reached ({self._max_per_run} calls for this run)"
                )
            self._used += 1
            if run_id:
                self._per_run[run_id] = self.run_used(run_id) + 1
            self._write(self._used)

    def snapshot(self) -> dict[str, int]:
        return {"used": self._used, "cap": self._hard_cap, "remaining": self.remaining}
