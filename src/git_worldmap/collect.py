"""GitHub GraphQL collector for the rolling contribution window.

GitHub limits ``contributionsCollection`` queries to at most one year, so the
requested lookback is split into 365-day chunks.  Daily counts from every chunk
are merged into one snapshot.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

import requests

from .history import ContributionDay, Snapshot, utc_today

GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"
MAX_CHUNK_DAYS = 365

ACCOUNT_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def collect_snapshot(
    login: str,
    *,
    days: int,
    token: str | None = None,
    today: date | None = None,
    session: requests.Session | None = None,
) -> Snapshot:
    """Collect the last *days* UTC days of contributions for *login*.

    A token is read from ``GH_STATS_TOKEN`` (use this for a personal token that
    can see private contributions), then ``GITHUB_TOKEN`` / ``GH_TOKEN``.  If no
    token exists, the GitHub CLI (``gh api graphql``) is attempted so local users
    can rely on their existing authentication.
    """

    login = login.strip()
    if not login:
        raise ValueError("a GitHub login is required")
    if days <= 0:
        raise ValueError("days must be positive")

    today = today or utc_today()
    start = today - timedelta(days=days - 1)

    token = (
        token
        or os.environ.get("GH_STATS_TOKEN")
        or os.environ.get("GITHUB_TOKEN")
        or os.environ.get("GH_TOKEN")
    )

    day_counts: dict[date, int] = {}
    if token and token.strip():
        for chunk_start, chunk_end in year_chunks(start, today):
            payload = _fetch_via_requests(login, token.strip(), chunk_start, chunk_end, session)
            day_counts.update(parse_graphql_days(payload))
    elif shutil.which("gh"):
        for chunk_start, chunk_end in year_chunks(start, today):
            payload = _fetch_via_gh_cli(login, chunk_start, chunk_end)
            day_counts.update(parse_graphql_days(payload))
    else:
        raise RuntimeError(
            "No GitHub token found. Set GH_STATS_TOKEN (recommended for private "
            "contributions) or GITHUB_TOKEN, install/authenticate the GitHub CLI, "
            "or pass --token."
        )

    contributions = tuple(
        ContributionDay(day, count)
        for day, count in sorted(day_counts.items())
        if start <= day <= today
    )
    return Snapshot(login=login, today=today, contributions=contributions)


def year_chunks(start: date, end: date) -> Iterator[tuple[date, date]]:
    """Yield inclusive chunks of at most 365 days covering ``start..end``."""

    if end < start:
        return
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + timedelta(days=MAX_CHUNK_DAYS - 1), end)
        yield cursor, chunk_end
        cursor = chunk_end + timedelta(days=1)


def parse_graphql_days(payload: dict[str, Any]) -> dict[date, int]:
    """Extract ``date -> count`` from one ``contributionsCollection`` response."""

    user = (payload.get("data") or {}).get("user")
    if not user:
        raise RuntimeError("GitHub user was not found")

    raw_days: dict[date, int] = {}
    calendar = (user.get("contributionsCollection") or {}).get("contributionCalendar") or {}
    for week in calendar.get("weeks") or []:
        for item in (week or {}).get("contributionDays") or []:
            if not item:
                continue
            try:
                day = date.fromisoformat(str(item["date"]))
            except (KeyError, TypeError, ValueError):
                continue
            raw_days[day] = max(0, int(item.get("contributionCount", 0)))
    return raw_days


def _fetch_via_requests(
    login: str,
    token: str,
    start: date,
    end: date,
    session: requests.Session | None,
) -> dict[str, Any]:
    payload = {
        "query": ACCOUNT_QUERY,
        "variables": {
            "login": login,
            "from": f"{start.isoformat()}T00:00:00Z",
            "to": f"{end.isoformat()}T23:59:59Z",
        },
    }
    headers = {
        "Authorization": f"bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "git-worldmap",
    }
    client = session or requests
    try:
        response = client.post(GITHUB_GRAPHQL_URL, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
    except requests.RequestException as error:
        raise RuntimeError(f"GitHub GraphQL request failed: {error}") from error
    return _decode_graphql_response(response.json())


def _fetch_via_gh_cli(login: str, start: date, end: date) -> dict[str, Any]:
    command = [
        "gh",
        "api",
        "graphql",
        "-f",
        f"query={ACCOUNT_QUERY}",
        "-f",
        f"login={login}",
        "-f",
        f"from={start.isoformat()}T00:00:00Z",
        "-f",
        f"to={end.isoformat()}T23:59:59Z",
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        raise RuntimeError(f"could not execute gh: {error}") from error
    if completed.returncode != 0:
        message = completed.stderr.strip() or completed.stdout.strip() or "gh api graphql failed"
        raise RuntimeError(message)
    try:
        return _decode_graphql_response(json.loads(completed.stdout))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"invalid JSON from gh api graphql: {error}") from error


def _decode_graphql_response(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise RuntimeError("unexpected GraphQL response")
    errors = payload.get("errors")
    if errors:
        messages = "; ".join(
            str(item.get("message", item)) if isinstance(item, dict) else str(item)
            for item in errors
        )
        raise RuntimeError(f"GitHub GraphQL error: {messages}")
    return payload
