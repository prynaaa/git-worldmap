from __future__ import annotations

import shutil
from datetime import date, timedelta

import pytest

from git_worldmap.collect import collect_snapshot, parse_graphql_days, year_chunks


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _RecordingSession:
    def __init__(self) -> None:
        self.variables: list[dict] = []
        self.headers: list[dict] = []

    def post(self, url, json, headers, timeout):  # noqa: ANN001
        self.variables.append(json["variables"])
        self.headers.append(headers)
        start = date.fromisoformat(json["variables"]["from"][:10])
        count = len(self.variables)
        payload = {
            "data": {
                "user": {
                    "contributionsCollection": {
                        "contributionCalendar": {
                            "weeks": [
                                {
                                    "contributionDays": [
                                        {
                                            "date": start.isoformat(),
                                            "contributionCount": count,
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                }
            }
        }
        return _FakeResponse(payload)


def test_year_chunks_cover_the_range_without_overlap() -> None:
    start = date(2023, 5, 1)
    end = date(2026, 12, 12)
    chunks = list(year_chunks(start, end))

    assert chunks[0][0] == start
    assert chunks[-1][1] == end
    assert (
        sum((chunk_end - chunk_start).days + 1 for chunk_start, chunk_end in chunks)
        == (end - start).days + 1
    )
    for chunk_start, chunk_end in chunks:
        assert chunk_start <= chunk_end
        assert (chunk_end - chunk_start).days + 1 <= 365
    for previous, following in zip(chunks, chunks[1:], strict=False):
        assert following[0] == previous[1] + timedelta(days=1)


def test_collect_merges_counts_from_multiple_years() -> None:
    session = _RecordingSession()
    snapshot = collect_snapshot(
        "octocat",
        days=400,
        token="test-token",
        today=date(2026, 1, 31),
        session=session,
    )

    assert len(session.variables) == 2
    assert [day.date for day in snapshot.contributions] == [
        date(2024, 12, 28),
        date(2025, 12, 28),
    ]
    assert [day.count for day in snapshot.contributions] == [1, 2]
    assert snapshot.start_date == date(2024, 12, 28)
    assert snapshot.end_date == date(2025, 12, 28)


def test_gh_stats_token_is_used_for_private_contributions(monkeypatch) -> None:
    monkeypatch.setenv("GH_STATS_TOKEN", "private-token")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    session = _RecordingSession()

    collect_snapshot(
        "octocat",
        days=1,
        today=date(2026, 7, 15),
        session=session,
    )

    assert session.headers[0]["Authorization"] == "bearer private-token"


def test_missing_token_and_cli_raises(monkeypatch) -> None:
    monkeypatch.delenv("GH_STATS_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: None)

    with pytest.raises(RuntimeError, match="No GitHub token"):
        collect_snapshot("octocat", days=1)


def test_graphql_days_ignores_null_entries() -> None:
    payload = {
        "data": {
            "user": {
                "contributionsCollection": {
                    "contributionCalendar": {
                        "weeks": [
                            {
                                "contributionDays": [
                                    {"date": "2026-01-01", "contributionCount": 3},
                                    None,
                                    {"date": None, "contributionCount": 2},
                                ]
                            },
                            None,
                        ]
                    }
                }
            }
        }
    }

    assert parse_graphql_days(payload) == {date(2026, 1, 1): 3}
