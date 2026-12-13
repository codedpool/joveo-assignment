"""Split postings into batches for parallel analysis."""

from __future__ import annotations

from typing import TypeVar

T = TypeVar("T")


def make_batches(items: list[T], size: int) -> list[list[T]]:
    """Consecutive chunks of at most `size` items; empty input gives no batches."""
    if size < 1:
        raise ValueError("batch size must be at least 1")
    return [items[i : i + size] for i in range(0, len(items), size)]
