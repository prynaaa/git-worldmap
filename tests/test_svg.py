from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from git_worldmap.history import demo_snapshot
from git_worldmap.mask import load_mask
from git_worldmap.render_svg import render_maps

TODAY = date(2026, 6, 1)


def _render(tmp_path: Path, *, animate: bool = False, theme: str = "both"):
    mask = load_mask()
    snapshot = demo_snapshot(days=mask.land_count, today=TODAY)
    artifacts = render_maps(
        snapshot,
        tmp_path,
        theme=theme,
        animate=animate,
        mask=mask,
    )
    return mask, artifacts


def test_render_maps_writes_valid_svg_for_both_themes(tmp_path: Path) -> None:
    mask, artifacts = _render(tmp_path)

    assert {artifact.theme for artifact in artifacts} == {"dark", "light"}
    dark = next(artifact for artifact in artifacts if artifact.theme == "dark")
    light = next(artifact for artifact in artifacts if artifact.theme == "light")

    assert dark.svg_path.name == "worldmap-dark.svg"
    assert light.svg_path.name == "worldmap-light.svg"

    dark_text = dark.svg_path.read_text(encoding="utf-8")
    light_text = light.svg_path.read_text(encoding="utf-8")
    ET.fromstring(dark_text)
    ET.fromstring(light_text)

    assert 'fill="#121012"' in dark_text
    assert 'fill="#ffffff"' in light_text
    assert "@demo-user contribution world map" in dark_text
    assert "Less" in dark_text and "More" in dark_text
    assert "\r\n" not in dark_text
    assert "\r\n" not in light_text

    footer = f"{dark.window.total_contributions} contributions in the last {mask.land_count} days"
    assert footer in dark_text
    assert footer in light_text

    # Ocean cells are never emitted: one path segment per land cell only.
    assert dark_text.count("h8v8h-8z") == mask.land_count
    assert light_text.count("h8v8h-8z") == mask.land_count
    assert "worldmap-reveal" not in dark_text


def test_animate_adds_css_only_reveal(tmp_path: Path) -> None:
    _, artifacts = _render(tmp_path, animate=True)
    text = artifacts[0].svg_path.read_text(encoding="utf-8")

    assert "worldmap-reveal" in text
    assert "@keyframes" in text
    assert "<script" not in text


def test_single_theme_still_uses_a_theme_suffix(tmp_path: Path) -> None:
    _, artifacts = _render(tmp_path, theme="light")

    assert [artifact.theme for artifact in artifacts] == ["light"]
    assert artifacts[0].svg_path.name == "worldmap-light.svg"
    assert artifacts[0].window.window_days == artifacts[0].land_cells
