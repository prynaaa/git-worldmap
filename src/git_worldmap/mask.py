"""Load the committed Natural Earth land mask.

The action never downloads geodata or rasterises polygons at runtime.  The
60x30 boolean array is generated once by ``tools/build_mask.py`` and shipped
with the package.  Non-default grid sizes are nearest-neighbour resampled from
that same asset.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

MASK_FILENAME = "land-mask-60x30.npy"
BASE_COLS = 60
BASE_ROWS = 30
LAT_MAX = 84.0
LAT_MIN = -58.0
LON_MIN = -180.0
LON_MAX = 180.0


@dataclass(frozen=True, slots=True)
class LandMask:
    """A boolean land mask indexed as ``cells[row, col]`` (north to south)."""

    cells: np.ndarray
    lat_max: float = LAT_MAX
    lat_min: float = LAT_MIN
    lon_min: float = LON_MIN
    lon_max: float = LON_MAX

    @property
    def rows(self) -> int:
        return int(self.cells.shape[0])

    @property
    def cols(self) -> int:
        return int(self.cells.shape[1])

    @property
    def land_count(self) -> int:
        """Number of land cells in the grid."""

        return int(np.count_nonzero(self.cells))

    def is_land(self, col: int, row: int) -> bool:
        if not (0 <= col < self.cols and 0 <= row < self.rows):
            return False
        return bool(self.cells[row, col])

    def cell_center(self, col: int, row: int) -> tuple[float, float]:
        """Return ``(longitude, latitude)`` at the centre of a cell."""

        longitude = self.lon_min + (col + 0.5) * (self.lon_max - self.lon_min) / self.cols
        latitude = self.lat_max - (row + 0.5) * (self.lat_max - self.lat_min) / self.rows
        return longitude, latitude

    def row_for_latitude(self, latitude: float) -> int:
        """Return the row containing *latitude* (clamped to the mask)."""

        fraction = (self.lat_max - latitude) / (self.lat_max - self.lat_min)
        row = int(np.floor(fraction * self.rows))
        return max(0, min(self.rows - 1, row))

    def col_for_longitude(self, longitude: float) -> int:
        """Return the column containing *longitude* (clamped to the mask)."""

        fraction = (longitude - self.lon_min) / (self.lon_max - self.lon_min)
        col = int(np.floor(fraction * self.cols))
        return max(0, min(self.cols - 1, col))


def _candidate_paths(explicit: Path | None) -> list[Path]:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)

    env_path = os.environ.get("GIT_WORLDMAP_MASK")
    if env_path:
        candidates.append(Path(env_path))

    package_dir = Path(__file__).resolve().parent
    candidates.extend(
        [
            package_dir / "assets" / MASK_FILENAME,
            # Editable / source checkout: src/git_worldmap/mask.py -> repository root.
            package_dir.parents[1] / "assets" / MASK_FILENAME,
            Path.cwd() / "assets" / MASK_FILENAME,
        ]
    )
    return candidates


def resolve_mask_path(explicit: str | Path | None = None) -> Path:
    """Find the committed mask in a package, checkout, or explicit location."""

    for candidate in _candidate_paths(Path(explicit) if explicit else None):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"could not find {MASK_FILENAME}; run `python tools/build_mask.py` or set GIT_WORLDMAP_MASK"
    )


def load_base_mask(path: str | Path | None = None) -> np.ndarray:
    """Load the committed 60x30 boolean land mask."""

    resolved = resolve_mask_path(path)
    array = np.load(resolved)
    if array.ndim != 2:
        raise ValueError(f"{resolved} is not a 2-D mask")
    return array.astype(bool)


def load_mask(
    cols: int = BASE_COLS,
    rows: int = BASE_ROWS,
    path: str | Path | None = None,
    *,
    lat_max: float = LAT_MAX,
    lat_min: float = LAT_MIN,
) -> LandMask:
    """Load the mask, nearest-neighbour resampling for custom grids."""

    if cols <= 0 or rows <= 0:
        raise ValueError("cols and rows must be positive")

    base = load_base_mask(path)
    if base.shape != (rows, cols):
        row_indices = (
            np.floor((np.arange(rows) + 0.5) * base.shape[0] / rows)
            .astype(int)
            .clip(0, base.shape[0] - 1)
        )
        col_indices = (
            np.floor((np.arange(cols) + 0.5) * base.shape[1] / cols)
            .astype(int)
            .clip(0, base.shape[1] - 1)
        )
        base = base[np.ix_(row_indices, col_indices)]

    return LandMask(
        cells=np.ascontiguousarray(base, dtype=bool),
        lat_max=lat_max,
        lat_min=lat_min,
    )
