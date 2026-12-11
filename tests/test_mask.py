from __future__ import annotations

from git_worldmap.mask import MASK_FILENAME, load_base_mask, load_mask, resolve_mask_path


def test_committed_mask_asset_and_lookup() -> None:
    path = resolve_mask_path()
    assert path.name == MASK_FILENAME
    base = load_base_mask()
    assert base.shape == (30, 60)
    assert base.dtype == bool

    mask = load_mask()
    assert mask.land_count == 547
    assert mask.is_land(
        mask.col_for_longitude(10.0),
        mask.row_for_latitude(50.0),
    )  # central Europe
    assert not mask.is_land(
        mask.col_for_longitude(-140.0),
        mask.row_for_latitude(0.0),
    )  # central Pacific
    assert not mask.is_land(
        mask.col_for_longitude(-30.0),
        mask.row_for_latitude(0.0),
    )  # central Atlantic
    assert mask.is_land(
        mask.col_for_longitude(-60.0),
        mask.row_for_latitude(-10.0),
    )  # South America


def test_mask_resamples_to_custom_grid_sizes() -> None:
    small = load_mask(30, 15)
    assert small.cells.shape == (15, 30)
    assert small.land_count > 0
    assert small.is_land(
        small.col_for_longitude(10.0),
        small.row_for_latitude(50.0),
    )
    assert not small.is_land(
        small.col_for_longitude(-140.0),
        small.row_for_latitude(0.0),
    )


def test_cell_centres_stay_inside_the_latitude_band() -> None:
    mask = load_mask()
    top_lon, top_lat = mask.cell_center(0, 0)
    bottom_lon, bottom_lat = mask.cell_center(0, mask.rows - 1)
    assert -180.0 < top_lon < -170.0
    assert 58.0 < top_lat < 84.0
    assert -58.0 < bottom_lat < -55.0
