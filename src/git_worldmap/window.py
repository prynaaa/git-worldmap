"""Map the rolling contribution window onto ordered land cells.

Land cells are ordered column-major from west to east.  Within a column they run
top to bottom.  The last land cell is the newest (today); earlier cells hold
older days.  Each day the window advances by one cell, so every day moves one
cell to the west and the oldest day falls off the map.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from .history import ContributionDay
from .levels import quantile_levels
from .mask import LandMask


@dataclass(frozen=True, slots=True)
class LandCell:
    """A land cell and its position in the west-to-east ordering."""

    index: int
    col: int
    row: int


@dataclass(frozen=True, slots=True)
class WindowCell:
    """One land cell and the day (or day bucket) it represents."""

    index: int
    col: int
    row: int
    start_date: date | None
    end_date: date | None
    count: int
    level: int

    @property
    def has_data(self) -> bool:
        return self.start_date is not None


@dataclass(frozen=True, slots=True)
class RollingWindow:
    """The land-cell window ending on ``today``."""

    cells: tuple[WindowCell, ...]
    window_days: int
    days_per_cell: int
    total_contributions: int
    first_date: date | None
    last_date: date | None

    def index_for_date(self, day: date) -> int | None:
        """Return the cell index that holds *day*, or ``None`` outside the window."""

        for cell in self.cells:
            if cell.start_date is None or cell.end_date is None:
                continue
            if cell.start_date <= day <= cell.end_date:
                return cell.index
        return None

    def cell_for_date(self, day: date) -> WindowCell | None:
        """Return the cell that holds *day*, or ``None`` outside the window."""

        index = self.index_for_date(day)
        return None if index is None else self.cells[index]


def ordered_land_cells(mask: LandMask) -> tuple[LandCell, ...]:
    """Return land cells ordered column-major, west to east then top to bottom."""

    cells: list[LandCell] = []
    for col in range(mask.cols):
        for row in range(mask.rows):
            if mask.is_land(col, row):
                cells.append(LandCell(index=len(cells), col=col, row=row))
    return tuple(cells)


def window_days_for(mask: LandMask, days_per_cell: int = 1) -> int:
    """Return the number of days represented by the full land-cell window."""

    if days_per_cell <= 0:
        raise ValueError("days_per_cell must be positive")
    return mask.land_count * days_per_cell


def build_window(
    contributions: Iterable[ContributionDay],
    mask: LandMask,
    *,
    today: date,
    days_per_cell: int = 1,
) -> RollingWindow:
    """Place the rolling window on *mask*, newest contributions in the east.

    ``days_per_cell`` groups consecutive days into one cell.  A cell stores the
    sum of its bucket.  If the available history starts after the window's west
    edge, the earliest cells are left without data and render as dim land.
    """

    if days_per_cell <= 0:
        raise ValueError("days_per_cell must be positive")

    land_cells = ordered_land_cells(mask)
    window_days = len(land_cells) * days_per_cell
    window_start = today - timedelta(days=window_days - 1)

    counts = {
        day.date: max(0, int(day.count))
        for day in contributions
        if window_start <= day.date <= today
    }
    data_start = min(counts) if counts else None

    buckets: list[tuple[date | None, date | None, int]] = []
    for cell in land_cells:
        end = today - timedelta(days=(len(land_cells) - 1 - cell.index) * days_per_cell)
        start = end - timedelta(days=days_per_cell - 1)
        if data_start is None or end < data_start:
            buckets.append((None, None, 0))
            continue
        count = sum(
            counts.get(start + timedelta(days=offset), 0) for offset in range(days_per_cell)
        )
        buckets.append((start, end, count))

    levels = quantile_levels([count for _, _, count in buckets])
    cells = tuple(
        WindowCell(
            index=cell.index,
            col=cell.col,
            row=cell.row,
            start_date=start,
            end_date=end,
            count=count,
            level=level,
        )
        for cell, (start, end, count), level in zip(land_cells, buckets, levels, strict=True)
    )

    first_date = max(window_start, data_start) if data_start is not None else None
    last_date = today if data_start is not None else None
    return RollingWindow(
        cells=cells,
        window_days=window_days,
        days_per_cell=days_per_cell,
        total_contributions=sum(count for _, _, count in buckets),
        first_date=first_date,
        last_date=last_date,
    )
