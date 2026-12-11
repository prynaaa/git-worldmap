from __future__ import annotations

from git_worldmap.levels import LEVEL_COLORS, level_color, quantile_levels


def test_quantile_levels_are_ordered_and_zero_safe() -> None:
    values = [0, 1, 2, 3, 4, 8, 0]
    levels = quantile_levels(values)

    assert levels[0] == 0
    assert levels[-1] == 0
    assert levels[4] == 3
    assert levels[5] == 4
    nonzero = [level for value, level in zip(values, levels, strict=True) if value > 0]
    assert nonzero == sorted(nonzero)
    assert min(nonzero) >= 1
    assert max(nonzero) == 4


def test_all_zero_and_uniform_windows() -> None:
    assert quantile_levels([0, 0, 0]) == [0, 0, 0]
    assert quantile_levels([5, 5, 5, 5]) == [1, 1, 1, 1]


def test_level_colors_match_the_documented_ramp() -> None:
    assert LEVEL_COLORS == ("#2a272b", "#3d3a3e", "#8a8588", "#c9c5c7", "#ffffff")
    assert level_color(0) == "#2a272b"
    assert level_color(4) == "#ffffff"
    assert level_color(99) == "#ffffff"
