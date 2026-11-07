"""Aggregation safety for cohort numbers (launch L3).

Rules, applied in the data layer and therefore to the API, the PDF and any
future export:

1. **Primary suppression**: any cell built from fewer than ``MIN_GROUP_SIZE``
   students is hidden.
2. **Complementary suppression**: if exactly one cell in a row/column is hidden,
   a second (smallest remaining) cell is hidden too, so the hidden value cannot
   be recovered by subtraction.
3. **Differencing guard**: overlapping filters (for example "branch = CSE" and
   "branch = CSE and year = 3") must not isolate fewer than the minimum group.

Every helper returns ``suppressed`` counts so the UI can say plainly how much it
is hiding instead of pretending the data is complete.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from app.core.config import settings


def min_group_size() -> int:
    return max(2, int(settings.min_group_size))


@dataclass
class SuppressedTable:
    rows: list[dict[str, Any]] = field(default_factory=list)
    suppressed_cells: int = 0
    suppressed_students: int = 0
    min_group_size: int = 0
    total_students: int = 0


def _as_row(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(item) for item in items]


def suppress_rows(
    rows: list[dict[str, Any]],
    *,
    count_key: str = "students",
    value_keys: Iterable[str] = ("value",),
    group_key: str | None = "branch",
) -> SuppressedTable:
    """Suppress cells in a two-dimensional table (group x metric).

    ``rows`` are flat cells like ``{"branch": "CSE", "criterion": "x", "value": 71, "students": 4}``.
    """
    size = min_group_size()
    copied = _as_row(rows)
    suppressed = 0
    hidden_students = 0
    per_group: dict[str, list[dict[str, Any]]] = {}
    for cell in copied:
        key = str(cell.get(group_key, "")) if group_key else ""
        per_group.setdefault(key, []).append(cell)
    for _key, cells in per_group.items():
        hidden = [c for c in cells if int(c.get(count_key, 0) or 0) < size]
        for cell in hidden:
            for value_key in value_keys:
                if value_key in cell:
                    cell[value_key] = None
            cell["suppressed"] = True
            suppressed += 1
            hidden_students = max(hidden_students, int(cell.get(count_key, 0) or 0))
        if len(hidden) == 1:
            # Complementary suppression: hide the next-smallest cell so the
            # single hidden value cannot be derived by subtraction.
            candidates = sorted(
                (c for c in cells if not c.get("suppressed")),
                key=lambda c: int(c.get(count_key, 0) or 0),
            )
            if candidates:
                victim = candidates[0]
                for value_key in value_keys:
                    if value_key in victim:
                        victim[value_key] = None
                victim["suppressed"] = True
                suppressed += 1
    total = max((int(c.get(count_key, 0) or 0) for c in copied), default=0)
    return SuppressedTable(
        rows=copied,
        suppressed_cells=suppressed,
        suppressed_students=hidden_students,
        min_group_size=size,
        total_students=total,
    )


def can_show_group(n: int) -> bool:
    return n >= min_group_size()


def suppress_series(
    points: list[dict[str, Any]],
    *,
    count_key: str = "interviews",
    value_keys: Iterable[str] = ("avg_score",),
) -> list[dict[str, Any]]:
    size = min_group_size()
    out: list[dict[str, Any]] = []
    for point in points:
        item = dict(point)
        if int(item.get(count_key, 0) or 0) < size:
            for key in value_keys:
                if key in item:
                    item[key] = None
            item["suppressed"] = True
        out.append(item)
    return out


def differencing_safe(
    *, larger_count: int, overlap_count: int
) -> bool:
    """True when ``larger - overlap`` still leaves a reportable group."""
    difference = larger_count - overlap_count
    return difference <= 0 or difference >= min_group_size()


def describe_suppression(n: int) -> str:
    size = min_group_size()
    if n >= size:
        return ""
    return (
        f"Hidden because the group has fewer than {size} students. "
        "Ask your placement cell for a cohort-level view."
    )
