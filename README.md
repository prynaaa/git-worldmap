# git-worldmap

A **rolling contribution window** drawn on a dotted world map. Every land cell is one day of your GitHub history. The newest day sits on the eastern edge, and the whole map scrolls west as new days arrive. Output is pure SVG, with no canvas or browser rendering.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="worldmap/worldmap-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="worldmap/worldmap-light.svg">
    <img src="worldmap/worldmap-dark.svg" width="571" alt="A dotted world map where land cells show the last year and a half of GitHub contributions">
  </picture>
</p>

*Preview uses demo data. The workflow replaces it with your real contributions.*

---

## Setup (2 minutes, copy and paste)

You need a profile repository, which is a public repo named exactly like your username (`YOUR-USERNAME/YOUR-USERNAME`). If you don't have one yet, create it on GitHub and tick "Add a README".

### 1. Allow the workflow to save the map

In your profile repo go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and click **Save**.

### 2. Add the workflow

Create the file `.github/workflows/worldmap.yml` in your profile repo and paste this in **exactly as it is**. There is nothing to edit; it automatically uses the account that owns the repo.

```yaml
name: Update Worldmap

on:
  schedule:
    - cron: "10 0 * * *" # every day, shortly after 00:00 UTC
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
      - uses: actions/checkout@v5
      - uses: prynaaa/git-worldmap@main
        with:
          theme: both # dark | light | both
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

### 3. Run it once

Go to **Actions → Update Worldmap → Run workflow**. After about a minute a `worldmap/` folder with `worldmap-dark.svg` and `worldmap-light.svg` appears in your repo. From then on it updates by itself every day.

### 4. Show it on your profile

Paste this into your profile `README.md` and replace **`YOUR-USERNAME`** with your GitHub username. It appears **six times** (twice in each of the three links), so use find-and-replace.

```html
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"
            srcset="https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-USERNAME/main/worldmap/worldmap-dark.svg">
    <source media="(prefers-color-scheme: light)"
            srcset="https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-USERNAME/main/worldmap/worldmap-light.svg">
    <img src="https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-USERNAME/main/worldmap/worldmap-dark.svg"
         width="571" alt="My rolling contribution world map">
  </picture>
</p>
```

That's it. If the image looks broken, make sure step 3 finished successfully and that your default branch is called `main`. GitHub caches images for a few minutes, so a fresh update can take a moment to show up.

---

## Include private contributions (optional)

The default token only sees **public** contributions. To count private ones too:

1. On GitHub open **Settings → Developer settings → Personal access tokens** and create a token for your account with the `read:user` scope.
2. In your profile repo go to **Settings → Secrets and variables → Actions**, click **New repository secret**, name it `GH_STATS_TOKEN`, and paste the token.
3. In your profile settings, make sure **"Include private contributions on my profile"** is enabled.
4. In the workflow, add the `token` line under `with:`:

```yaml
      - uses: prynaaa/git-worldmap@main
        with:
          theme: both
          token: ${{ secrets.GH_STATS_TOKEN }}
```

Never commit the token itself.

---

## Options

Set these under `with:` in the workflow. All of them are optional.

| Input | Default | Description |
| --- | --- | --- |
| `login` | repo owner | GitHub account whose contributions to draw. |
| `token` | `${{ github.token }}` | Token for the GitHub API (see private contributions above). |
| `theme` | `dark` | `dark`, `light`, or `both`. |
| `cols` | `60` | Map columns. |
| `rows` | `30` | Map rows. |
| `days_per_cell` | `1` | Days represented by each land cell. |
| `output-dir` | `worldmap` | Folder that receives the SVG files. |
| `animate` | `"false"` | `"true"` adds a CSS-only west-to-east reveal (no JavaScript, disabled for users who prefer reduced motion). |

Output files are always named `worldmap-dark.svg` and `worldmap-light.svg`.

Example with a few options:

```yaml
      - uses: prynaaa/git-worldmap@main
        with:
          theme: both
          days_per_cell: 2
          animate: "true"
```

---

## How it works

1. **Every land cell is a day.** Ocean cells are never drawn. Land cells are ordered column by column, west to east, and top to bottom within each column.
2. **The easternmost cell is today.** The cell before it is yesterday, and the westernmost cell is the oldest day in the window.
3. **The map scrolls right to left.** Each day the action runs, every day moves exactly one cell west, the oldest day falls off the western edge, and today appears on the eastern edge.
4. **Brightness is relative.** Zero contributions use dim land. Non-zero days are split into four brightness levels at the 25th, 50th, and 75th percentiles of the current window.
5. **Missing history stays dim.** If your account is newer than the window, the earliest cells stay dim rather than showing invented data.
6. **"Today" means UTC.** The rolling window is calculated in UTC, not in your local timezone.

GitHub limits one API query to a year of contributions, so the collector requests the history in 365-day pieces and merges them.

```mermaid
flowchart LR
  GH[GitHub GraphQL API] --> C[collect.py<br/>365-day chunks]
  C --> W[window.py<br/>land cells + rolling days]
  M[(assets/land-mask-60x30.npy)] --> W
  W --> L[levels.py<br/>quartile levels]
  L --> R[render_svg.py<br/>pure SVG strings]
  R --> O[worldmap-dark.svg<br/>worldmap-light.svg]
```

### Choosing how much history to show

`window days = land cells x days_per_cell`. The CLI prints this on every run, for example:

```text
Grid 60x30: 547 land cells -> 547 day window (1 day(s)/cell)
```

| Grid | Land cells | Window (1 day per cell) |
| --- | --- | --- |
| 30 x 15 | 136 | 136 days |
| 40 x 20 | 246 | 246 days |
| **60 x 30 (default)** | **547** | **547 days** |
| 80 x 40 | 974 | 974 days |
| 120 x 60 | 2,188 | 2,188 days |

For roughly one year, pick a grid with about 365 land cells (between 40 x 20 and 60 x 30). For longer history, raise `days_per_cell`. The land mask is always resampled from the committed 60x30 asset, and no geodata is downloaded at runtime.

### Themes

| Level | Dark theme | Light theme |
| --- | --- | --- |
| 0 (none) | `#2a272b` | `#e7e3e6` |
| 1 | `#3d3a3e` | `#c9c5c7` |
| 2 | `#8a8588` | `#8a8588` |
| 3 | `#c9c5c7` | `#3d3a3e` |
| 4 | `#ffffff` | `#121012` |

The dark theme uses a `#121012` background with a dim-to-white ramp. The light theme uses a white background and mirrors the ramp so busy days stay high-contrast.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Unable to resolve action ... repository not found` | The `uses:` line must be exactly `prynaaa/git-worldmap@main`, with no `<` `>` placeholders. |
| `Can't find 'action.yml'` | You used `uses: ./`. That only works inside the action's own repo. Use `prynaaa/git-worldmap@main`. |
| Workflow can't push (`403`) | Do step 1 (Read and write permissions) and keep `permissions: contents: write` in the workflow. |
| Image is broken in the profile README | Run the workflow once (step 3), check that the `worldmap/` folder exists, and check that the username and branch in the URLs are correct. |
| Numbers look lower than expected | Private contributions need the optional token setup above. |

---

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e ".[dev]"

# fake data, both themes
git-worldmap demo --out out

# live data (GH_STATS_TOKEN is optional but enables private contributions)
export GH_STATS_TOKEN=ghp_...
git-worldmap render --user YOUR-USERNAME --out out --theme both

# reproduce a specific date
git-worldmap render --user YOUR-USERNAME --out out --today 2026-06-01
```

`render` calls the GitHub GraphQL API with `requests`. If no token is set, it falls back to `gh api graphql` when the GitHub CLI is installed and logged in.

## Project structure

```text
.
├── .github/workflows/
│   ├── ci.yml                  # ruff + pytest on push/PR
│   └── worldmap.yml            # daily/manual/push render + commit
├── assets/
│   └── land-mask-60x30.npy     # committed Natural Earth 110m land mask
├── src/git_worldmap/
│   ├── cli.py                  # render | demo
│   ├── collect.py              # GraphQL collector, 365-day chunks
│   ├── history.py              # contribution models and demo data
│   ├── levels.py               # quartile leveling
│   ├── mask.py                 # loads/resamples the land mask
│   ├── render_svg.py           # pure SVG string renderer
│   └── window.py               # ordered land cells + rolling window
├── tests/
├── tools/build_mask.py         # one-time Natural Earth rasteriser
├── action.yml
└── pyproject.toml
```

To rebuild the land mask (needs network, only for maintainers):

```bash
pip install shapely pyshp requests
python tools/build_mask.py
```

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
pytest
```

The tests cover mask lookup, cell ordering, the one-cell westward shift per day, quantile leveling, 365-day chunking and merging, and both SVG themes.

## Credits

Land shapes come from [Natural Earth](https://www.naturalearthdata.com/) (public domain). Built with AI assistance (Claude) and reviewed by the author.

## License

MIT © 2026 git-worldmap contributors