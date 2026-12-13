"""Per-posting cache of what the model extracted, so a repeat run does not pay for it again.

A cached extraction is only reused when everything that shaped it is unchanged: the posting text,
the requested role and titles, the model, and the extraction prompt itself.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.prompts.extract import SYSTEM
from app.schemas.posting import Posting, PostingExtraction

_PROMPT_ID = hashlib.sha1(SYSTEM.encode()).hexdigest()[:10]


def _sha(*parts: str) -> str:
    return hashlib.sha1("\x1f".join(parts).encode()).hexdigest()


class ExtractionCache:
    def __init__(self, directory: Path) -> None:
        self._dir = directory

    @staticmethod
    def namespace(role: str, titles: list[str], model: str) -> str:
        wanted = sorted(t.strip().lower() for t in titles)
        return _sha(role.strip().lower(), json.dumps(wanted), model, _PROMPT_ID)

    def _path(self, ns: str, posting: Posting, max_chars: int) -> Path:
        text = _sha(
            posting.id, posting.title, posting.company or "", posting.description[:max_chars]
        )
        return self._dir / f"{_sha(ns, text)[:24]}.json"

    def get(self, ns: str, posting: Posting, max_chars: int) -> PostingExtraction | None:
        try:
            data = json.loads(self._path(ns, posting, max_chars).read_text(encoding="utf-8"))
            return PostingExtraction.model_validate(data)
        except (OSError, ValueError):
            return None

    def put(self, ns: str, posting: Posting, max_chars: int, extraction: PostingExtraction) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._path(ns, posting, max_chars)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(extraction.model_dump_json(), encoding="utf-8")
        tmp.replace(path)
