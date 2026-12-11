#!/usr/bin/env python3
"""Build the committed equirectangular land mask from Natural Earth 110m land.

This is a tool-only script.  The action itself never downloads geodata; it loads
the generated ``assets/land-mask-60x30.npy`` asset.

Usage::

    pip install shapely pyshp requests
    python tools/build_mask.py
    python tools/build_mask.py --source ne_110m_land.shp --out assets/land-mask-60x30.npy
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import requests
import shapefile
from shapely.geometry import Point, shape
from shapely.ops import unary_union
from shapely.prepared import prep

NATURAL_EARTH_URL = "https://naturalearth.s3.amazonaws.com/110m_physical/ne_110m_land.zip"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "assets" / "land-mask-60x30.npy"
DEFAULT_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "natural-earth"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cols", type=int, default=60)
    parser.add_argument("--rows", type=int, default=30)
    parser.add_argument("--lat-max", type=float, default=84.0)
    parser.add_argument("--lat-min", type=float, default=-58.0)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="Existing .shp, .zip, or directory. Downloads Natural Earth when omitted.",
    )
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--force", action="store_true", help="Re-download the source archive.")
    return parser.parse_args()


def download_land(cache_dir: Path, force: bool = False) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    archive = cache_dir / "ne_110m_land.zip"
    if force or not archive.is_file():
        print(f"Downloading {NATURAL_EARTH_URL}")
        response = requests.get(NATURAL_EARTH_URL, timeout=60)
        response.raise_for_status()
        archive.write_bytes(response.content)
    extract_dir = cache_dir / "ne_110m_land"
    marker = extract_dir / ".complete"
    if force or not marker.is_file():
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as bundle:
            bundle.extractall(extract_dir)
        marker.write_text("ok\n", encoding="utf-8")
    shapefiles = list(extract_dir.glob("*.shp"))
    if not shapefiles:
        raise FileNotFoundError(f"no .shp found in {extract_dir}")
    return shapefiles[0]


def resolve_shapefile(source: Path | None, cache_dir: Path, force: bool) -> Path:
    if source is None:
        return download_land(cache_dir, force)
    if source.is_dir():
        shapefiles = list(source.glob("*.shp"))
        if not shapefiles:
            raise FileNotFoundError(f"no .shp found in {source}")
        return shapefiles[0]
    if source.suffix.lower() == ".zip":
        target = cache_dir / "custom"
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(source) as bundle:
            bundle.extractall(target)
        shapefiles = list(target.glob("*.shp"))
        if not shapefiles:
            raise FileNotFoundError(f"no .shp found in {source}")
        return shapefiles[0]
    return source


def load_land(shapefile_path: Path):
    reader = shapefile.Reader(str(shapefile_path))
    polygons = []
    for record in reader.iterShapes():
        try:
            geometry = shape(record.__geo_interface__)
        except Exception as error:  # pragma: no cover - defensive for odd shapefiles
            print(f"Skipping invalid shape: {error}", file=sys.stderr)
            continue
        if geometry.is_empty:
            continue
        if not geometry.is_valid:
            geometry = geometry.buffer(0)
        if not geometry.is_empty:
            polygons.append(geometry)
    if not polygons:
        raise RuntimeError(f"no polygons read from {shapefile_path}")
    return unary_union(polygons)


def rasterize(land, cols: int, rows: int, lat_max: float, lat_min: float) -> np.ndarray:
    prepared = prep(land)
    mask = np.zeros((rows, cols), dtype=bool)
    lon_step = 360.0 / cols
    lat_step = (lat_max - lat_min) / rows
    for row in range(rows):
        latitude = lat_max - (row + 0.5) * lat_step
        for col in range(cols):
            longitude = -180.0 + (col + 0.5) * lon_step
            if prepared.covers(Point(longitude, latitude)):
                mask[row, col] = True
    return mask


def main() -> int:
    args = parse_args()
    if args.cols <= 0 or args.rows <= 0:
        raise SystemExit("--cols and --rows must be positive")
    if args.lat_max <= args.lat_min:
        raise SystemExit("--lat-max must be greater than --lat-min")

    shapefile_path = resolve_shapefile(args.source, args.cache_dir, args.force)
    print(f"Reading {shapefile_path}")
    land = load_land(shapefile_path)
    print(
        f"Rasterising {args.cols}x{args.rows} between {args.lat_max:.1f}N and {args.lat_min:.1f}N"
    )
    mask = rasterize(land, args.cols, args.rows, args.lat_max, args.lat_min)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.save(args.out, mask, allow_pickle=False)
    digest = hashlib.sha256(mask.tobytes()).hexdigest()[:16]
    land_cells = int(mask.sum())
    percent = 100.0 * land_cells / mask.size
    print(f"Wrote {args.out} ({args.out.stat().st_size} bytes)")
    print(f"Land cells: {land_cells}/{mask.size} ({percent:.1f}%), sha256:{digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
