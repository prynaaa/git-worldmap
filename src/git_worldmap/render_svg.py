"""Render rolling-window contribution maps as standalone SVG documents.

The output is pure string templating: no canvas, no browser, and no binary
assets.  Cells are grouped by contribution level into five ``<path>`` elements,
and the optional reveal animation is CSS-only.
"""

from __future__ import annotations

import html
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .history import Snapshot
from .levels import LEVEL_COLORS
from .mask import LandMask, load_mask
from .window import RollingWindow, WindowCell, build_window, window_days_for

CELL_SIZE = 8.0
CELL_GAP = 1.2
PITCH = CELL_SIZE + CELL_GAP
MARGIN = 10.0
FOOTER_HEIGHT = 46.0
FONT_FAMILY = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"

LIGHT_LEVELS: tuple[str, str, str, str, str] = (
    "#e7e3e6",  # 0: dim land
    "#c9c5c7",
    "#8a8588",
    "#3d3a3e",
    "#121012",
)


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    background: str
    levels: tuple[str, str, str, str, str]
    text: str
    muted: str
    border: str


THEMES: dict[str, Theme] = {
    "dark": Theme(
        name="dark",
        background="#121012",
        levels=LEVEL_COLORS,
        text="#f4f1f4",
        muted="#8a8588",
        border="#3d3a3e",
    ),
    "light": Theme(
        name="light",
        background="#ffffff",
        levels=LIGHT_LEVELS,
        text="#1f2328",
        muted="#5f5b5e",
        border="#d0ccd0",
    ),
}


@dataclass(frozen=True, slots=True)
class RenderArtifact:
    theme: str
    svg_path: Path
    svg_bytes: int
    window: RollingWindow
    land_cells: int


def _fmt(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _cell_path(cells: Iterable[WindowCell]) -> str:
    parts: list[str] = []
    for cell in cells:
        x = MARGIN + cell.col * PITCH
        y = MARGIN + cell.row * PITCH
        parts.append(
            f"M{_fmt(x)} {_fmt(y)}h{_fmt(CELL_SIZE)}v{_fmt(CELL_SIZE)}h-{_fmt(CELL_SIZE)}z"
        )
    return "".join(parts)


def build_svg(
    window: RollingWindow,
    *,
    theme: Theme,
    cols: int,
    rows: int,
    animate: bool = False,
    login: str = "",
) -> str:
    """Build the SVG document for an already-resolved rolling window."""

    width = MARGIN * 2 + cols * PITCH - CELL_GAP
    map_bottom = MARGIN + rows * PITCH - CELL_GAP
    height = map_bottom + FOOTER_HEIGHT
    footer_y = map_bottom + 17.0
    legend_y = footer_y - 7.0

    grouped: list[list[WindowCell]] = [[] for _ in range(5)]
    for cell in window.cells:
        grouped[cell.level].append(cell)

    paths = "\n".join(
        f'<path class="l{level}" d="{_cell_path(cells)}"/>'
        for level, cells in enumerate(grouped)
        if cells
    )

    style = [
        f"text{{font-family:{FONT_FAMILY}}}",
        f".foot{{font-size:11px;fill:{theme.text}}}",
        f".legend-label{{font-size:10px;fill:{theme.muted}}}",
        f".swatch{{stroke:{theme.border};stroke-width:.5}}",
    ]
    style.extend(f".l{level}{{fill:{color}}}" for level, color in enumerate(theme.levels))
    if animate:
        style.append(
            "@media (prefers-reduced-motion: no-preference){"
            ".cells{animation:worldmap-reveal 1.4s ease-out both}"
            "@keyframes worldmap-reveal{"
            "from{clip-path:inset(0 100% 0 0);opacity:.15}"
            "to{clip-path:inset(0 0 0 0);opacity:1}}}"
        )

    footer = f"{window.total_contributions} contributions in the last {window.window_days} days"
    title = f"@{login} contribution world map" if login else "Contribution world map"

    swatch_size = 8.0
    swatch_gap = 3.0
    legend_block_width = 5 * swatch_size + 4 * swatch_gap
    more_x = width - MARGIN
    block_x = more_x - 30.0 - 6.0 - legend_block_width
    less_x = block_x - 6.0

    swatches = "\n".join(
        (
            f'<rect class="swatch" x="{_fmt(block_x + index * (swatch_size + swatch_gap))}" '
            f'y="{_fmt(legend_y)}" width="{_fmt(swatch_size)}" '
            f'height="{_fmt(swatch_size)}" fill="{color}"/>'
        )
        for index, color in enumerate(theme.levels)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(width)}" height="{_fmt(height)}" viewBox="0 0 {_fmt(width)} {_fmt(height)}" role="img" aria-labelledby="title desc">
<title id="title">{html.escape(title)}</title>
<desc id="desc">{html.escape(footer)}</desc>
<style>
{chr(10).join(style)}
</style>
<rect width="{_fmt(width)}" height="{_fmt(height)}" fill="{theme.background}"/>
<g class="cells" shape-rendering="crispEdges">
{paths}
</g>
<text class="foot" x="{_fmt(MARGIN)}" y="{_fmt(footer_y)}">{html.escape(footer)}</text>
<text class="legend-label" x="{_fmt(less_x)}" y="{_fmt(legend_y + 7.5)}" text-anchor="end">Less</text>
{swatches}
<text class="legend-label" x="{_fmt(more_x)}" y="{_fmt(legend_y + 7.5)}" text-anchor="end">More</text>
</svg>
"""


def render_maps(
    snapshot: Snapshot,
    output_dir: str | Path,
    *,
    cols: int = 60,
    rows: int = 30,
    days_per_cell: int = 1,
    theme: str = "both",
    animate: bool = False,
    mask: LandMask | None = None,
) -> list[RenderArtifact]:
    """Render ``worldmap-{theme}.svg`` for one or both themes."""

    if theme not in {"dark", "light", "both"}:
        raise ValueError("theme must be dark, light, or both")

    mask = mask or load_mask(cols, rows)
    expected = window_days_for(mask, days_per_cell)
    window = build_window(
        snapshot.contributions,
        mask,
        today=snapshot.today,
        days_per_cell=days_per_cell,
    )
    if window.window_days != expected:
        raise AssertionError("window length does not match the land-cell count")

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    theme_names = ("dark", "light") if theme == "both" else (theme,)

    artifacts: list[RenderArtifact] = []
    for theme_name in theme_names:
        svg = build_svg(
            window,
            theme=THEMES[theme_name],
            cols=cols,
            rows=rows,
            animate=animate,
            login=snapshot.login,
        )
        path = output_path / f"worldmap-{theme_name}.svg"
        path.write_text(svg, encoding="utf-8", newline="\n")
        artifacts.append(
            RenderArtifact(
                theme=theme_name,
                svg_path=path,
                svg_bytes=len(svg.encode("utf-8")),
                window=window,
                land_cells=mask.land_count,
            )
        )
    return artifacts
