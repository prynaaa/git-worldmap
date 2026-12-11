"""Command-line interface for git-worldmap."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .collect import collect_snapshot
from .history import Snapshot, demo_snapshot, utc_today
from .mask import load_mask
from .render_svg import RenderArtifact, render_maps
from .window import window_days_for


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="git-worldmap",
        description="Render a rolling contribution window on a dotted world map.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    render = subparsers.add_parser(
        "render",
        help="Collect GitHub contributions and render SVG world maps.",
    )
    render.add_argument("--user", required=True, help="GitHub login to collect.")
    _add_common_options(render)
    render.add_argument(
        "--token",
        default=None,
        help=(
            "GitHub token. Defaults to GH_STATS_TOKEN (private contributions), "
            "GITHUB_TOKEN/GH_TOKEN, or the gh CLI."
        ),
    )

    demo = subparsers.add_parser(
        "demo",
        help="Render deterministic fake contributions for a local preview.",
    )
    demo.add_argument("--user", default="demo-user", help="Name shown in the SVG title.")
    _add_common_options(demo)
    demo.add_argument("--seed", type=int, default=0, help="Fake-data seed (default: 0).")

    return parser


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--out",
        "-o",
        type=Path,
        default=Path("out"),
        help="Output directory (default: out).",
    )
    parser.add_argument("--cols", type=_positive_int, default=60, help="Map columns (default: 60).")
    parser.add_argument("--rows", type=_positive_int, default=30, help="Map rows (default: 30).")
    parser.add_argument(
        "--days-per-cell",
        type=_positive_int,
        default=1,
        help="Days represented by each land cell (default: 1).",
    )
    parser.add_argument(
        "--theme",
        choices=("dark", "light", "both"),
        default="both",
        help="Theme to render (default: both).",
    )
    parser.add_argument(
        "--animate",
        action="store_true",
        help="Add a CSS-only west-to-east reveal animation.",
    )
    parser.add_argument(
        "--today",
        type=date.fromisoformat,
        default=None,
        help="UTC date to treat as today, in YYYY-MM-DD form (default: now).",
    )


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _report(
    artifacts: list[RenderArtifact],
) -> None:
    window = artifacts[0].window
    if window.first_date is not None and window.last_date is not None:
        print(f"Data: {window.first_date.isoformat()} to {window.last_date.isoformat()} UTC")
    else:
        print("Data: none")
    for artifact in artifacts:
        print(
            f"{artifact.theme}: wrote {artifact.svg_path} "
            f"({artifact.svg_bytes:,} bytes, {artifact.land_cells} cells)"
        )


def _snapshot_for(args: argparse.Namespace, window_days: int) -> Snapshot:
    if args.command == "render":
        return collect_snapshot(
            args.user,
            days=window_days,
            token=args.token,
            today=args.today,
        )
    return demo_snapshot(
        args.user,
        days=window_days,
        today=args.today or utc_today(),
        seed=args.seed,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        mask = load_mask(args.cols, args.rows)
        window_days = window_days_for(mask, args.days_per_cell)
        print(
            f"Grid {args.cols}x{args.rows}: {mask.land_count} land cells -> "
            f"{window_days} day window ({args.days_per_cell} day(s)/cell)"
        )
        snapshot = _snapshot_for(args, window_days)
        artifacts = render_maps(
            snapshot,
            args.out,
            cols=args.cols,
            rows=args.rows,
            days_per_cell=args.days_per_cell,
            theme=args.theme,
            animate=args.animate,
            mask=mask,
        )
        _report(artifacts)
        return 0
    except (RuntimeError, ValueError, OSError) as error:
        print(f"git-worldmap: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
