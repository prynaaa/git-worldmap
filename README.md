# git-worldmap

A **rolling contribution window** drawn on a dotted world map. Every land cell is one day of your GitHub history; the newest day sits on the eastern edge and the map scrolls west as new days arrive. Output is pure SVG — no canvas or browser rendering.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="worldmap/worldmap-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="worldmap/worldmap-light.svg">
    <img src="worldmap/worldmap-dark.svg" width="571" alt="A dotted world map where land cells show the last year and a half of GitHub contributions">
  </picture>
</p>

*Preview uses `git-worldmap demo`. The scheduled workflow replaces these files with your live data.*

## How It Works

1. **Every land cell is a day.** Ocean cells are never drawn. Land cells are ordered **column-major**: west to east, and top to bottom within each column.
2. **The easternmost cell is today.** If the grid has `N` land cells and `days_per_cell = 1`, the map shows the last `N` days. The cell before today is yesterday, and the westernmost cell is the oldest day in the window.
3. **The map scrolls right to left.** Each day the action runs, every day moves exactly one cell west, the oldest day falls off the western edge, and today's contributions appear at the eastern edge.
4. **Window length.** `window days = land cells × days_per_cell`. With the default 60×30 grid there are **547 land cells**, so the default window is **547 days**. Set `days_per_cell: 2` to show roughly 1,094 days in the same grid.
5. **Brightness is relative.** Zero contributions use dim land `#2a272b`. Non-zero counts are split into four levels at the 25th/50th/75th percentiles of the *current window*: `#3d3a3e`, `#8a8588`, `#c9c5c7`, `#ffffff`.
6. **Missing history stays dim.** If your account is newer than the window, the earliest cells are left as dim land rather than invented data.
7. **Today means UTC.** Contribution days and the rolling window are calculated in UTC, not the machine's local timezone.

The collector chunks requests into **365-day pieces** because GitHub limits `contributionsCollection` to one year, then merges the daily counts.

```mermaid
flowchart LR
  GH[GitHub GraphQL API] --> C[collect.py<br/>365-day chunks]
  C --> W[window.py<br/>land cells + rolling days]
  M[(assets/land-mask-60x30.npy)] --> W
  W --> L[levels.py<br/>quartile levels]
  L --> R[render_svg.py<br/>pure SVG strings]
  R --> O[worldmap-dark.svg<br/>worldmap-light.svg]
```

## Quick Start (3 Steps)

### 1. Enable workflow write permissions

In your profile repository, open **Settings → Actions → General → Workflow permissions** and select **Read and write permissions**. The workflow commits the generated `worldmap/` SVGs back to the repository.

### 2. Add the workflow

Create `.github/workflows/worldmap.yml` in the repository whose README should show the map (usually your `<my-github-username>/<my-github-username>` profile repository):

```yaml
name: Update Worldmap

on:
  schedule:
    - cron: "10 0 * * *" # Daily, shortly after 00:00 UTC
  workflow_dispatch:
  push:
    branches: [main]
    paths-ignore:
      - "worldmap/**"

permissions:
  contents: write

jobs:
  worldmap:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: <my-github-username>/git-worldmap@<tag>
        with:
          theme: both # dark | light | both
          # token: ${{ secrets.GH_STATS_TOKEN }} # optional, includes private contributions
      - name: Commit worldmap
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add worldmap
          if git diff --cached --quiet; then
            echo "No worldmap changes to commit."
          else
            git commit -m "chore: update worldmap"
            git push
          fi
```

Run it once from **Actions → Update Worldmap → Run workflow**. The action collects the rolling window, renders both themes, and commits `worldmap/*` only when a file changed.

> **Fill in the placeholders.** Replace `<my-github-username>` with the GitHub account that owns the published action, and `<tag>` with the release tag you want to pin (for example `v1`). If you publish the action under your own account, that is simply your username; if the workflow lives in the same repository as the action source, use `uses: ./` instead of the repository reference, as `.github/workflows/worldmap.yml` in this project does.

### 3. Embed it in your profile README

```html
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"
            srcset="https://raw.githubusercontent.com/<my-github-username>/<my-github-username>/main/worldmap/worldmap-dark.svg">
    <source media="(prefers-color-scheme: light)"
            srcset="https://raw.githubusercontent.com/<my-github-username>/<my-github-username>/main/worldmap/worldmap-light.svg">
    <img src="https://raw.githubusercontent.com/<my-github-username>/<my-github-username>/main/worldmap/worldmap-dark.svg"
         width="571" alt="My rolling contribution world map">
  </picture>
</p>
```

Replace `<my-github-username>` with your account name (it appears twice: owner and repository) and change `main` if your default branch is named differently.

## Tuning the Window

The CLI prints the land-cell count and the resulting window length on every run, so you can tune `cols`, `rows`, and `days_per_cell` before committing:

```text
Grid 60x30: 547 land cells -> 547 day window (1 day(s)/cell)
```

Useful grid sizes (with the committed mask and `days_per_cell = 1`):

| Grid | Land cells | Window |
| --- | --- | --- |
| 30 × 15 | 136 | 136 days |
| 40 × 20 | 246 | 246 days |
| **60 × 30 (default)** | **547** | **547 days** |
| 80 × 40 | 974 | 974 days |
| 120 × 60 | 2,188 | 2,188 days |

`window days = land cells × days_per_cell`. The mask is always resampled from the committed 60×30 asset; no geodata is downloaded at runtime.

## Action Inputs

| Input | Default | Description |
| --- | --- | --- |
| `login` | `${{ github.repository_owner }}` | GitHub account whose contributions to draw. |
| `token` | `${{ github.token }}` | Token used for the GraphQL API. See [private contributions](#private-contributions). |
| `cols` | `60` | Map columns. |
| `rows` | `30` | Map rows. |
| `days_per_cell` | `1` | Days represented by each land cell. |
| `theme` | `dark` | `dark`, `light`, or `both`. |
| `output-dir` | `worldmap` | Folder that receives `worldmap-dark.svg` and/or `worldmap-light.svg`. |
| `animate` | `"false"` | Set to `"true"` for a CSS-only west-to-east reveal. |

Output files are always theme-suffixed: `worldmap-dark.svg` and `worldmap-light.svg`.

## Themes

| Level | Dark theme | Light theme |
| --- | --- | --- |
| 0 (none) | `#2a272b` | `#e7e3e6` |
| 1 | `#3d3a3e` | `#c9c5c7` |
| 2 | `#8a8588` | `#8a8588` |
| 3 | `#c9c5c7` | `#3d3a3e` |
| 4 | `#ffffff` | `#121012` |

The dark theme is the requested `#121012` background with a dim-to-white ramp. The light theme uses a white background and mirrors the ramp so busier days stay high-contrast instead of disappearing into the background.

### Animation

`animate: "true"` (or `--animate`) adds a small CSS-only wipe from west to east. It contains no JavaScript and is disabled automatically for users who prefer reduced motion.

## Private Contributions

GitHub only includes private contributions when the request is authenticated as the account owner. The workflow's default `GITHUB_TOKEN` sees public contributions only.

To include private activity, create a personal access token for your account and add it to the repository as a secret named `GH_STATS_TOKEN`. Then pass it explicitly:

```yaml
- uses: <my-github-username>/git-worldmap@<tag>
  with:
    theme: both
    token: ${{ secrets.GH_STATS_TOKEN }}
```

Replace `<my-github-username>` and `<tag>` with your own values; use `uses: ./` when the workflow runs in the action's own repository.

The action forwards that value as `GH_STATS_TOKEN`, which the collector checks before `GITHUB_TOKEN`/`GH_TOKEN`. Never commit the token.

## Local CLI

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate

pip install -e ".[dev]"

# Deterministic fake data, both themes
git-worldmap demo --out out

# Same layout as the action
git-worldmap demo --out worldmap --theme both --cols 60 --rows 30 --days-per-cell 1

# Live data; GH_STATS_TOKEN is optional but enables private contributions
export GH_STATS_TOKEN=ghp_...
git-worldmap render --user octocat --out out --theme both

# Reproduce a specific date (also useful for tests)
git-worldmap render --user octocat --out out --today 2026-06-01
```

`render` uses `requests` against `https://api.github.com/graphql`. If no token is set, it falls back to `gh api graphql` when the GitHub CLI is installed and authenticated.

## Project Structure

```text
.
├── .github/workflows/
│   ├── ci.yml                  # Ruff + pytest on push/PR
│   └── worldmap.yml            # daily/manual/push render + commit
├── assets/
│   └── land-mask-60x30.npy     # committed Natural Earth 110m land mask
├── src/git_worldmap/
│   ├── __init__.py
│   ├── cli.py                  # render | demo
│   ├── collect.py              # GraphQL collector with 365-day chunks
│   ├── history.py              # contribution models and demo data
│   ├── levels.py               # quartile leveling
│   ├── mask.py                 # loads/resamples the committed land mask
│   ├── render_svg.py           # pure SVG string renderer
│   └── window.py               # ordered land cells + rolling window
├── tests/                      # window shift, ordering, levels, chunking, SVG
├── tools/build_mask.py         # one-time Natural Earth rasteriser
├── action.yml
├── pyproject.toml
└── README.md
```

### Rebuilding the land mask

The committed mask was generated once from Natural Earth 110m land with Shapely + pyshp:

```bash
pip install shapely pyshp requests
python tools/build_mask.py
```

The raster covers **84°N to 58°S** in equirectangular space at 60×30 cells and contains **547 land cells**. `tools/build_mask.py` is the only place that fetches geodata; the action and renderer only read the committed `.npy` asset.

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
pytest
```

The test suite covers the committed mask lookup, column-major cell ordering, rolling-window placement, the day-to-day one-cell westward shift, quantile leveling, 365-day chunking and merging, and both SVG themes.

## License

MIT © 2026 git-worldmap contributors
