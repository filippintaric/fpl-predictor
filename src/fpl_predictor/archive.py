"""An archive of FPL's own feed, saved every 6 hours since April 2021.

It fills two gaps in our data: injury news for gameweeks without a snapshot, and the
average manager's score. The archive is github.com/randdalf/fplcache (The Unlicense).
"""

import json
import lzma
from collections.abc import Callable, Sequence
from pathlib import Path

import pandas as pd

from fpl_predictor.history import PROJECT_ROOT, fetch_missing, fetch_url

# A fixed version of the archive, so the results can be reproduced later.
ARCHIVE_VERSION = "5194a2a745fc4508f885ace6d06fdf0395770b35"
LIST_URL = (
    "https://api.github.com/repos/randdalf/fplcache/git/trees/"
    f"{ARCHIVE_VERSION}?recursive=1"
)
FILE_URL = f"https://raw.githubusercontent.com/randdalf/fplcache/{ARCHIVE_VERSION}"
ARCHIVE_FOLDER = PROJECT_ROOT / "data" / "raw" / "fplcache"
# After the last match, FPL can still correct points for a while.
SETTLED_AFTER = pd.Timedelta(days=2)

Fetch = Callable[[str], bytes]


# --- the files in the archive ---


def saved_files(listing: dict) -> pd.DataFrame:
    """Every saved feed, oldest first: path and saved_at.

    The time is in the path: cache/{year}/{month}/{day}/{hour and minute}.json.xz
    """
    if listing["truncated"]:
        raise ValueError("The list of archive files is incomplete")
    paths = pd.Series([entry["path"] for entry in listing["tree"]], dtype=str)
    parts = paths.str.extract(
        r"^cache/(?P<year>\d+)/(?P<month>\d+)/(?P<day>\d+)"
        r"/(?P<hour>\d\d)(?P<minute>\d\d)\.json\.xz$"
    ).dropna()
    saved_at = pd.to_datetime(parts.astype(int), utc=True)
    return pd.DataFrame({"path": paths[parts.index], "saved_at": saved_at}).sort_values(
        "saved_at", ignore_index=True
    )


def load_saved_files(
    folder: Path = ARCHIVE_FOLDER, fetch: Fetch = fetch_url
) -> pd.DataFrame:
    list_file = folder / "files.json"
    fetch_missing(list_file, LIST_URL, fetch)
    return saved_files(json.loads(list_file.read_bytes()))


def read_feed(path: str, folder: Path = ARCHIVE_FOLDER, fetch: Fetch = fetch_url) -> dict:
    """One saved feed. Downloads it if we don't have it yet."""
    file = folder / path
    fetch_missing(file, f"{FILE_URL}/{path}", fetch)
    return json.loads(lzma.decompress(file.read_bytes()))


# --- the average manager ---


def average_scores(feed: dict) -> pd.Series:
    """The average manager's points in each finished gameweek."""
    return pd.Series(
        {
            event["id"]: event["average_entry_score"]
            for event in feed["events"]
            if event["finished"]
        }
    )


def load_average_scores(
    history: pd.DataFrame,
    seasons: Sequence[str],
    folder: Path = ARCHIVE_FOLDER,
    fetch: Fetch = fetch_url,
) -> pd.Series:
    """The average manager's points, by season and gameweek. From 2020-21 on."""
    saved = load_saved_files(folder, fetch)
    scores = {}
    for season in seasons:
        last_match = history.loc[history["season"] == season, "kickoff"].max()
        settled = saved[saved["saved_at"] > last_match + SETTLED_AFTER]
        scores[season] = average_scores(read_feed(settled["path"].iloc[0], folder, fetch))
    return pd.concat(scores, names=["season", "gw"])
