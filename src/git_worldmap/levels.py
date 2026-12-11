"""Quantile leveling for rolling-window contribution counts.

Zero contributions stay at level 0 (dim land).  Non-zero counts are ranked
against the 25th, 50th, and 75th percentiles of the window's non-zero counts and
mapped to levels 1-4, mirroring GitHub's contribution graph.
"""

from __future__ import annotations

import math
from bisect import bisect_left

LEVEL_COLORS: tuple[str, str, str, str, str] = (
    "#2a272b",  # 0: dim land / no contributions
    "#3d3a3e",
    "#8a8588",
    "#c9c5c7",
    "#ffffff",
)


def _percentile(sorted_values: list[int], fraction: float) -> float:
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    position = fraction * (len(sorted_values) - 1)
    lower = int(math.floor(position))
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1.0 - weight) + sorted_values[upper] * weight


def quantile_levels(values: list[int] | tuple[int, ...]) -> list[int]:
    """Map contribution counts to ordered levels ``0..4``.

    Level 0 is reserved for zero (or missing) days.  With four levels for
    non-zero counts, the first quartile maps to level 1 and values above the
    third quartile map to level 4.  If every non-zero count is identical they all
    receive level 1, which keeps a uniform window from saturating the map.
    """

    nonzero = sorted(int(value) for value in values if value > 0)
    if not nonzero:
        return [0] * len(values)

    thresholds = [_percentile(nonzero, fraction) for fraction in (0.25, 0.50, 0.75)]
    levels: list[int] = []
    for value in values:
        if value <= 0:
            levels.append(0)
        else:
            levels.append(1 + bisect_left(thresholds, int(value)))
    return levels


def level_color(level: int, palette: tuple[str, str, str, str, str] = LEVEL_COLORS) -> str:
    """Return the hex colour for *level*, clamped to the palette range."""

    return palette[max(0, min(4, level))]
