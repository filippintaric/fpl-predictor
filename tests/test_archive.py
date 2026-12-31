import json
import lzma

import pandas as pd
import pytest

from fpl_predictor.archive import (
    ARCHIVE_VERSION,
    average_scores,
    load_average_scores,
    saved_files,
)
from fpl_predictor.injuries import fill_gaps


def utc(text):
    return pd.Timestamp(text, tz="UTC")


def listing(*paths):
    return {"truncated": False, "tree": [{"path": p, "type": "blob"} for p in paths]}


# --- which files are there, and when were they saved? ---


def test_the_time_comes_from_the_path():
    saved = saved_files(listing("cache/2025/9/3/0541.json.xz"))
    assert saved["path"].tolist() == ["cache/2025/9/3/0541.json.xz"]
    assert saved["saved_at"].tolist() == [utc("2025-09-03 05:41")]


def test_other_files_are_ignored_and_the_oldest_comes_first():
    saved = saved_files(
        listing(
            "README.md", "cache.py", "cache/2025/10/1/0000.json.xz",
            "cache/2025/9/30/1800.json.xz",
        )
    )  # fmt: skip
    assert saved["saved_at"].dt.day.tolist() == [30, 1]


def test_an_incomplete_list_is_refused():
    with pytest.raises(ValueError, match="incomplete"):
        saved_files({"truncated": True, "tree": []})


# --- only the gameweeks we're missing ---


def test_fills_only_missing_gameweeks_with_the_last_file_before_the_deadline():
    weeks = pd.DataFrame(
        {"season": "2025-26", "gw": [1, 2, 3], "deadline": [
            utc("2025-08-15 17:30"), utc("2025-08-22 17:30"), utc("2025-08-30 10:00"),
        ]}
    )  # fmt: skip
    saved = saved_files(
        listing(
            "cache/2025/8/15/1200.json.xz",
            "cache/2025/8/22/0600.json.xz",
            "cache/2025/8/22/1200.json.xz",
            "cache/2025/8/22/1800.json.xz",  # after the deadline of gameweek 2
            "cache/2025/8/30/0600.json.xz",
        )
    )
    filled = fill_gaps(weeks, have={("2025-26", 1), ("2025-26", 3)}, saved=saved)
    assert filled["gw"].tolist() == [2]
    assert filled["path"].tolist() == ["cache/2025/8/22/1200.json.xz"]
    assert filled["age_hours"].tolist() == [5.5]


def test_a_file_from_before_the_previous_deadline_is_too_old():
    weeks = pd.DataFrame(
        {"season": "2025-26", "gw": [1, 2],
         "deadline": [utc("2025-08-15 17:30"), utc("2025-08-22 17:30")]}
    )  # fmt: skip
    saved = saved_files(listing("cache/2025/8/15/1200.json.xz"))
    assert fill_gaps(weeks, have={("2025-26", 1)}, saved=saved).empty


# --- the average manager ---

FEED = {
    "events": [
        {"id": 1, "average_entry_score": 57, "finished": True},
        {"id": 2, "average_entry_score": 48, "finished": True},
        {"id": 3, "average_entry_score": 0, "finished": False},
    ]
}


def test_average_scores_of_finished_gameweeks():
    assert average_scores(FEED).to_dict() == {1: 57, 2: 48}


def test_average_scores_come_from_a_file_saved_after_the_season(tmp_path):
    history = pd.DataFrame({"season": ["2024-25"], "kickoff": [utc("2025-05-25 15:00")]})
    index = listing(
        "cache/2025/5/25/1800.json.xz",  # bonus points may still change
        "cache/2025/5/28/0000.json.xz",
        "cache/2025/5/29/0000.json.xz",
    )
    asked = []

    def fetch(url):
        asked.append(url)
        if "api.github.com" in url:
            return json.dumps(index).encode()
        return lzma.compress(json.dumps(FEED).encode())

    scores = load_average_scores(history, ["2024-25"], tmp_path, fetch)
    assert scores.to_dict() == {("2024-25", 1): 57, ("2024-25", 2): 48}
    assert asked[-1].endswith(f"{ARCHIVE_VERSION}/cache/2025/5/28/0000.json.xz")

    load_average_scores(history, ["2024-25"], tmp_path, fetch)
    assert len(asked) == 2  # nothing is downloaded twice
