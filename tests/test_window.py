from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from git_worldmap.history import ContributionDay, Snapshot
from git_worldmap.mask import load_mask
from git_worldmap.render_svg import render_maps
from git_worldmap.window import build_window, ordered_land_cells, window_days_for

TODAY = date(2026, 6, 1)


def _data(end: date = TODAY, days: int = 700) -> tuple[ContributionDay, ...]:
    return tuple(
        ContributionDay(end - timedelta(days=offset), (offset % 9) + (1 if offset % 4 == 0 else 0))
        for offset in range(days - 1, -1, -1)
    )


def test_land_cells_are_ordered_column_major_west_to_east() -> None:
    mask = load_mask()
    cells = ordered_land_cells(mask)

    assert len(cells) == mask.land_count == 547
    assert [cell.index for cell in cells] == list(range(len(cells)))
    assert [(cell.col, cell.row) for cell in cells] == sorted(
        (cell.col, cell.row) for cell in cells
    )
    assert all(mask.is_land(cell.col, cell.row) for cell in cells)


def test_window_places_today_in_the_easternmost_cell() -> None:
    mask = load_mask()
    data = _data()
    window = build_window(data, mask, today=TODAY)

    assert window.window_days == window_days_for(mask) == mask.land_count
    assert window.cells[-1].end_date == TODAY
    assert window.cells[-1].count == data[-1].count
    assert window.cells[0].start_date == TODAY - timedelta(days=mask.land_count - 1)
    assert window.index_for_date(TODAY) == len(window.cells) - 1
    assert window.total_contributions == sum(day.count for day in data[-mask.land_count :])


def test_every_day_moves_exactly_one_cell_west_when_today_advances(tmp_path: Path) -> None:
    mask = load_mask()
    data = _data()

    first = render_maps(
        Snapshot("demo", TODAY, data),
        tmp_path / "first",
        theme="dark",
        mask=mask,
    )[0]
    next_day = render_maps(
        Snapshot("demo", TODAY + timedelta(days=1), data),
        tmp_path / "next",
        theme="dark",
        mask=mask,
    )[0]

    first_dates = {cell.start_date for cell in first.window.cells if cell.start_date}
    next_dates = {cell.start_date for cell in next_day.window.cells if cell.start_date}
    shared = first_dates & next_dates

    assert len(shared) == mask.land_count - 1
    for day in shared:
        before = first.window.index_for_date(day)
        after = next_day.window.index_for_date(day)
        assert before is not None and after is not None
        assert after == before - 1

    assert first.window.index_for_date(TODAY) == mask.land_count - 1
    assert next_day.window.index_for_date(TODAY) == mask.land_count - 2
    assert next_day.window.index_for_date(TODAY - timedelta(days=mask.land_count - 1)) is None
    assert first.svg_path.read_text(encoding="utf-8") != next_day.svg_path.read_text(
        encoding="utf-8"
    )


def test_missing_history_leaves_the_earliest_cells_dim() -> None:
    mask = load_mask()
    data = tuple(ContributionDay(TODAY - timedelta(days=offset), 1) for offset in range(10))
    window = build_window(data, mask, today=TODAY)

    expected_dim = mask.land_count - 10
    assert all(not cell.has_data for cell in window.cells[:expected_dim])
    assert all(cell.has_data for cell in window.cells[expected_dim:])
    assert window.first_date == TODAY - timedelta(days=9)
    assert window.last_date == TODAY
    assert window.total_contributions == 10


def test_days_per_cell_buckets_consecutive_days() -> None:
    mask = load_mask()
    data = _data()
    counts = {day.date: day.count for day in data}
    window = build_window(data, mask, today=TODAY, days_per_cell=2)

    assert window.window_days == mask.land_count * 2
    newest = window.cells[-1]
    assert newest.start_date == TODAY - timedelta(days=1)
    assert newest.end_date == TODAY
    assert newest.count == counts[TODAY] + counts[TODAY - timedelta(days=1)]
    assert window.index_for_date(TODAY) == newest.index
    assert window.index_for_date(TODAY - timedelta(days=1)) == newest.index
