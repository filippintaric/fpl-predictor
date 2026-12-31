"""Past injury status, as it was known before each gameweek's deadline.

The dataset keeps only the latest player list, but its git history holds older
versions. Each one is a snapshot of who was injured or suspended at that moment.
Gameweeks without one are filled from an archive of FPL's own feed (archive.py).

Run with: uv run fpl-injuries
"""

import json
import sys
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from fpl_predictor.archive import ARCHIVE_FOLDER, load_saved_files, read_feed
from fpl_predictor.history import (
    DATASET_URL,
    DATASET_VERSION,
    RAW_FOLDER,
    SEASONS,
    fetch_missing,
    fetch_url,
    load_history,
    read_csv,
)

COMMITS_URL = (
    "https://api.github.com/repos/vaastav/Fantasy-Premier-League/commits"
    f"?sha={DATASET_VERSION}&per_page=100&path=data/{{season}}/players_raw.csv"
)
# FPL's deadline today. If an older season's deadline was closer to the match, this
# is too strict: we may lose a snapshot, but never use one that came too late.
DEADLINE_BEFORE_FIRST_MATCH = pd.Timedelta(minutes=90)
PLAYERS_IN_A_MATCH = 22  # at least this many get minutes, 11 a side


# --- which snapshot was known before which deadline ---


def deadlines(history: pd.DataFrame) -> pd.DataFrame:
    """One row per gameweek: season, gw, deadline."""
    first_match = history.groupby(["season", "gw"])["kickoff"].min()
    deadline = first_match - DEADLINE_BEFORE_FIRST_MATCH
    return deadline.rename("deadline").reset_index()


def saved_times(commits: list[dict]) -> pd.DataFrame:
    """When each snapshot was saved: one row per commit, sha and saved_at.

    Git records when a change was written and when it was added to the project.
    We take the later one, so a snapshot never looks older than it is.
    """
    rows = [
        {
            "sha": commit["sha"],
            "saved_at": max(
                pd.Timestamp(commit["commit"][who]["date"])
                for who in ("author", "committer")
            ),
        }
        for commit in commits
    ]
    return pd.DataFrame(rows).sort_values("saved_at", ignore_index=True)


def match_snapshots(weeks: pd.DataFrame, saved: pd.DataFrame) -> pd.DataFrame:
    """For each gameweek of one season, the last snapshot before its deadline.

    It must also be newer than the previous deadline, because "chance of playing
    next round" refers to the next gameweek at that time. Gameweeks without such a
    snapshot are left out.
    """
    weeks = weeks.sort_values("deadline")
    weeks = weeks.assign(previous_deadline=weeks["deadline"].shift())
    matched = pd.merge_asof(
        weeks,
        saved,
        left_on="deadline",
        right_on="saved_at",
        direction="backward",
        allow_exact_matches=False,  # saved exactly at the deadline is too late
    )
    fresh = matched["previous_deadline"].isna() | (
        matched["saved_at"] >= matched["previous_deadline"]
    )
    matched = matched[matched["saved_at"].notna() & fresh]
    age = matched["deadline"] - matched["saved_at"]
    return matched.assign(age_hours=age / pd.Timedelta(hours=1)).drop(
        columns="previous_deadline"
    )


def fill_gaps(
    weeks: pd.DataFrame, have: set[tuple[str, int]], saved: pd.DataFrame
) -> pd.DataFrame:
    """The gameweeks we don't `have` yet, each matched with a saved feed.

    The same rules as above decide which file is known at which deadline.
    """
    matched = pd.concat(
        [match_snapshots(season, saved) for _, season in weeks.groupby("season")],
        ignore_index=True,
    )
    missing = [
        week not in have for week in zip(matched["season"], matched["gw"], strict=True)
    ]
    return matched[missing].reset_index(drop=True)


# --- reading the snapshots ---


def read_snapshot(raw_players: pd.DataFrame, week: Mapping) -> pd.DataFrame:
    """The injury columns of one snapshot, labelled with its gameweek."""
    return pd.DataFrame(
        {
            "season": week["season"],
            "gw": week["gw"],
            "player": raw_players["code"],
            "status": raw_players["status"],
            "chance": pd.to_numeric(
                raw_players["chance_of_playing_next_round"], errors="coerce"
            ),
            "news": raw_players["news"],
            "news_added": pd.to_datetime(
                raw_players["news_added"], utc=True, errors="coerce", format="ISO8601"
            ),
            "minutes_so_far": raw_players["minutes"],
            "deadline": week["deadline"],
            "age_hours": week["age_hours"],
        }
    )


def find_leaks(injuries: pd.DataFrame, history: pd.DataFrame) -> list[str]:
    """Check the content too, in case a save time is wrong.

    A snapshot counts each player's minutes this season. If that is more than they
    played in earlier gameweeks, it was taken after the deadline. One later match
    would show up for at least 22 players; fewer means FPL corrected a total. The
    first gameweek is skipped: before it, FPL still shows last season's minutes.
    """
    played = history.groupby(["season", "gw", "player"])["minutes"].sum().reset_index()
    problems = []
    for (season, gw), snapshot in injuries.groupby(["season", "gw"]):
        late_news = (snapshot["news_added"] >= snapshot["deadline"]).sum()
        if late_news:
            problems.append(
                f"{season} gameweek {gw}: news from after the deadline "
                f"({late_news} players)"
            )

        this_season = played[played["season"] == season]
        if gw == this_season["gw"].min():
            continue
        earlier = this_season[this_season["gw"] < gw]
        known = earlier.groupby("player")["minutes"].sum()
        allowed = snapshot["player"].map(known).fillna(0)
        too_many = (snapshot["minutes_so_far"] > allowed).sum()
        if too_many >= PLAYERS_IN_A_MATCH:
            problems.append(
                f"{season} gameweek {gw}: snapshot counts minutes from after the "
                f"deadline ({too_many} players)"
            )
    return problems


# --- putting it together ---


def load_injuries(
    history: pd.DataFrame,
    folder: Path = RAW_FOLDER,
    archive: Path = ARCHIVE_FOLDER,
    fetch: Callable[[str], bytes] = fetch_url,
) -> pd.DataFrame:
    """Every usable snapshot, one row per player per gameweek."""
    weeks = deadlines(history)
    jobs = []
    for season in SEASONS:
        commits_file = folder / season / "players_raw_commits.json"
        fetch_missing(commits_file, COMMITS_URL.format(season=season), fetch)
        saved = saved_times(json.loads(commits_file.read_bytes()))
        matched = match_snapshots(weeks[weeks["season"] == season], saved)
        jobs += matched.to_dict("records")

    def load(week: dict) -> pd.DataFrame:
        season, sha = week["season"], week["sha"]
        path = folder / season / "players_raw_history" / f"{sha}.csv"
        url = f"{DATASET_URL}/{sha}/data/{season}/players_raw.csv"
        fetch_missing(path, url, fetch)
        return read_snapshot(read_csv(path), week)

    def load_from_archive(week: dict) -> pd.DataFrame:
        feed = read_feed(week["path"], archive, fetch)
        return read_snapshot(pd.DataFrame(feed["elements"]), week)

    have = {(week["season"], week["gw"]) for week in jobs}
    gaps = fill_gaps(weeks, have, load_saved_files(archive, fetch)).to_dict("records")
    with ThreadPoolExecutor(max_workers=8) as pool:
        tables = [*pool.map(load, jobs), *pool.map(load_from_archive, gaps)]
    return pd.concat(tables, ignore_index=True)


def summarise(injuries: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """One line per season: how many gameweeks have a usable snapshot."""
    ages = injuries.groupby(["season", "gw"])["age_hours"].first()
    by_season = ages.groupby("season")
    return pd.DataFrame(
        {
            "gameweeks": history.groupby("season")["gw"].nunique(),
            "usable": by_season.size(),
            "up to 24 h old": (ages <= 24).groupby("season").sum(),
            "up to 48 h old": (ages <= 48).groupby("season").sum(),
            "median age (h)": by_season.median().round(),
        }
    ).fillna({"usable": 0, "up to 24 h old": 0, "up to 48 h old": 0})


def main() -> None:
    try:
        history = load_history()
        injuries = load_injuries(history)
    except (OSError, ValueError) as error:
        sys.exit(f"Could not build the injury table: {error}")

    print(summarise(injuries, history).to_string(float_format="{:.0f}".format))
    print(f"\n{len(injuries):,} player-gameweek rows")

    leaks = find_leaks(injuries, history)
    if leaks:
        sys.exit("Later information found:\n" + "\n".join(leaks))
    print("No later information found")
