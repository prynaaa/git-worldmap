"""Contribution history models shared by the collector, window, and CLI.

The project no longer maps a calendar year onto the map.  History is simply an
ordered set of UTC days; :mod:`git_worldmap.window` decides which land cell each
day occupies for the rolling window ending today.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta


@dataclass(frozen=True, slots=True)
class ContributionDay:
    """One day in a GitHub contribution calendar (UTC)."""

    date: date
    count: int


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Contribution history collected for one GitHub account."""

    login: str
    today: date
    contributions: tuple[ContributionDay, ...]

    @property
    def start_date(self) -> date | None:
        """Oldest day present in the snapshot, if any."""

        return self.contributions[0].date if self.contributions else None

    @property
    def end_date(self) -> date | None:
        """Newest day present in the snapshot, if any."""

        return self.contributions[-1].date if self.contributions else None

    def counts_by_date(self) -> dict[date, int]:
        """Return the snapshot as a ``date -> count`` mapping."""

        return {day.date: day.count for day in self.contributions}


def utc_today() -> date:
    """Return the current date in UTC.

    GitHub contribution calendars are day-based in UTC, so "today" always means
    the UTC calendar date.  The CLI and action use this helper rather than the
    machine's local timezone.
    """

    return datetime.now(UTC).date()


def demo_snapshot(
    login: str = "demo-user",
    *,
    days: int,
    today: date | None = None,
    seed: int = 0,
) -> Snapshot:
    """Create deterministic fake contribution data for local previews."""

    if days <= 0:
        raise ValueError("days must be positive")
    today = today or utc_today()

    rng = random.Random(seed)
    contributions: list[ContributionDay] = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        roll = rng.random()
        if roll < 0.18:
            count = 0
        else:
            # A right-skewed spread: most days are small, a few are busy.
            count = 1 + int((roll - 0.18) / 0.82 * 26 * rng.random() ** 1.8)
            if day.weekday() >= 5:
                count = max(0, count // 2)
        contributions.append(ContributionDay(date=day, count=count))

    return Snapshot(login=login, today=today, contributions=tuple(contributions))
