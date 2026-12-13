"""Remove duplicate postings (same ad fetched twice, or reposted by the same employer)."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from app.schemas.posting import RawPosting

_NON_WORD = re.compile(r"[^a-z0-9]+")
_MIN_DATE = datetime.min.replace(tzinfo=UTC)


def _norm(text: str | None) -> str:
    return _NON_WORD.sub(" ", (text or "").lower()).strip()


def _city(location: str | None) -> str:
    return _norm((location or "").split(",")[0])


def _content_key(p: RawPosting) -> tuple[str, str, str]:
    return (_norm(p.title), _norm(p.company), _city(p.location))


def _when(p: RawPosting) -> datetime:
    return p.created or _MIN_DATE


def dedupe(postings: list[RawPosting]) -> tuple[list[RawPosting], int]:
    """Return (unique postings in first-seen order, number removed).

    Two postings are duplicates if they share an id, or share title + company + city
    (when a company is known). The newest copy is kept.
    """
    kept: dict[str, RawPosting] = {}
    content_index: dict[tuple[str, str, str], str] = {}
    for p in postings:
        key = _content_key(p)
        has_company = bool(key[1])
        existing_id = p.id if p.id in kept else (content_index.get(key) if has_company else None)
        if existing_id is None:
            kept[p.id] = p
            if has_company:
                content_index[key] = p.id
            continue
        if _when(p) > _when(kept[existing_id]):
            kept[existing_id] = p
    unique = list(kept.values())
    return unique, len(postings) - len(unique)
