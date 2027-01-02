"""Canonical identifiers for town entries."""

from .parser import normalize


def town_unique_id(town: str) -> str:
    """Treat accented and unaccented spellings as the same town."""
    return "dpmv_" + normalize(town)
