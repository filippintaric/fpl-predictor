"""Download past seasons and turn them into one clean table.

One row is one player in one match, also when the player didn't play (0 minutes).

Run with: uv run fpl-history
"""

import sys
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path

import pandas as pd

from fpl_predictor.scoring import defensive_points, points_from_stats

SEASONS = [f"{year}-{(year + 1) % 100:02d}" for year in range(2016, 2026)]
FILES = {
    "merged_gw.csv": "gws/merged_gw.csv",  # one row per player per match
    "players_raw.csv": "players_raw.csv",  # one row per player, end of season
}
# A fixed version of the dataset, so the results can be reproduced later.
DATASET_VERSION = "7ca01d3821a68ced454cd1f2195be40ed697629b"
DATASET_URL = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_FOLDER = PROJECT_ROOT / "data" / "raw" / "vaastav"

POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
MANAGER = 5  # 2024-25 only: the "assistant manager" chip

# Columns to keep. Left out on purpose: xP, which may hold later information.
# fmt: off
STATS = [
    "minutes", "total_points", "goals_scored", "assists", "clean_sheets",
    "goals_conceded", "own_goals", "penalties_saved", "penalties_missed",
    "yellow_cards", "red_cards", "saves", "bonus", "bps", "influence",
    "creativity", "threat", "ict_index", "value", "selected", "transfers_in",
    "transfers_out",
]
STATS_ADDED_LATER = [
    "starts", "expected_goals", "expected_assists", "expected_goals_conceded",
    "defensive_contribution",
]
# fmt: on


# --- downloading ---


def fetch_url(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def fetch_missing(path: Path, url: str, fetch: Callable[[str], bytes]) -> None:
    """Download one file, unless we already have it."""
    if path.exists():
        return
    content = fetch(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Rename at the end, so half a file never looks like a whole one.
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.rename(path)


def download(
    folder: Path, fetch: Callable[[str], bytes], seasons: Sequence[str] = SEASONS
) -> None:
    """Fetch the season files we don't have yet."""
    for season in seasons:
        for name, remote_path in FILES.items():
            url = f"{DATASET_URL}/{DATASET_VERSION}/data/{season}/{remote_path}"
            fetch_missing(folder / season / name, url, fetch)


# --- cleaning ---


def read_csv(path: Path) -> pd.DataFrame:
    """Read a CSV. The first three seasons use an older text encoding (cp1252)."""
    try:
        return pd.read_csv(path, encoding="utf-8", low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="cp1252", low_memory=False)


def clean_season(
    season: str, matches: pd.DataFrame, players: pd.DataFrame
) -> pd.DataFrame:
    """One season as clean player-match rows."""
    unknown = set(matches["element"]) - set(players["id"])
    if unknown:
        raise ValueError(f"{season}: players missing from the player list: {unknown}")

    # A postponed match leaves rows without a score, next to the real ones.
    matches = matches.dropna(subset=["team_h_score", "team_a_score"])
    matches = matches.drop_duplicates()
    matches = matches.merge(
        players[["id", "code", "element_type"]],
        left_on="element",
        right_on="id",
        validate="many_to_one",
    )
    matches = matches[matches["element_type"] != MANAGER]
    matches = _add_clubs(matches, players)

    clean = pd.DataFrame(
        {
            "season": season,
            "gw": matches["GW"],
            "kickoff": pd.to_datetime(matches["kickoff_time"], utc=True),
            "fixture": matches["fixture"],
            "player": matches["code"],  # stays the same across seasons
            "element": matches["element"],  # changes every season
            "name": matches["name"],
            "position": matches["element_type"].map(POSITIONS),
            "club": matches["club"],
            "opponent": matches["opponent"],
            "home": matches["was_home"].astype(bool),
        }
    )
    # The score from this club's side, so each match reads the same for both clubs.
    home_goals = matches["team_h_score"].astype(int)
    away_goals = matches["team_a_score"].astype(int)
    clean["club_goals"] = home_goals.where(clean["home"], away_goals)
    clean["opponent_goals"] = away_goals.where(clean["home"], home_goals)
    for column in STATS:
        clean[column] = matches[column]
    for column in STATS_ADDED_LATER:  # empty, not 0, where it wasn't recorded
        clean[column] = matches[column] if column in matches else float("nan")
    clean["defensive_points"] = defensive_points(clean)  # already in total_points

    return clean.sort_values(["kickoff", "fixture", "element"], ignore_index=True)


def _add_clubs(matches: pd.DataFrame, players: pd.DataFrame) -> pd.DataFrame:
    """Add each row's club and opponent, as permanent club codes.

    The player list gives the club at the END of the season, so it would leak
    transfers. Each match tells us instead: the home players' club is whoever the
    away players faced.
    """
    other_side = matches[["fixture", "was_home", "opponent_team"]].drop_duplicates()
    other_side = other_side.assign(was_home=~other_side["was_home"].astype(bool))
    other_side = other_side.rename(columns={"opponent_team": "club_number"})
    matches = matches.merge(
        other_side, on=["fixture", "was_home"], how="left", validate="many_to_one"
    )

    club_code = players.drop_duplicates("team").set_index("team")["team_code"]
    return matches.assign(
        club=matches["club_number"].map(club_code),
        opponent=matches["opponent_team"].map(club_code),
    )


def load_history(folder: Path = RAW_FOLDER) -> pd.DataFrame:
    """All seasons in one clean table, oldest match first."""
    return pd.concat(
        [
            clean_season(
                season,
                read_csv(folder / season / "merged_gw.csv"),
                read_csv(folder / season / "players_raw.csv"),
            )
            for season in SEASONS
        ],
        ignore_index=True,
    )


# --- checking ---


def find_problems(history: pd.DataFrame) -> list[str]:
    """Things that must never be true of the clean table. Empty means all good."""
    problems = []
    for season, rows in history.groupby("season"):
        repeated = rows.duplicated(["player", "fixture"]).sum()
        if repeated:
            problems.append(f"{season}: {repeated} repeated player-match rows")

        without_club = rows[["club", "opponent"]].isna().any(axis=1).sum()
        if without_club:
            problems.append(f"{season}: {without_club} rows without a club")

        wrong = (points_from_stats(rows) != rows["total_points"]).sum()
        if wrong:
            problems.append(f"{season}: {wrong} rows whose points don't fit the stats")

        wrong = _scores_without_scorers(rows)
        if wrong:
            problems.append(f"{season}: {wrong} scores that don't fit the scorers")

        # If gameweeks overlapped, "earlier gameweek" wouldn't mean "already known".
        weeks = rows.groupby("gw")["kickoff"].agg(["min", "max"])
        for earlier, later in zip(weeks.index, weeks.index[1:]):
            if weeks.loc[later, "min"] <= weeks.loc[earlier, "max"]:
                problems.append(
                    f"{season}: gameweek {later} starts before {earlier} ends"
                )
    return problems


def _scores_without_scorers(rows: pd.DataFrame) -> int:
    """How often a club's goals differ from its scorers plus the other side's own goals."""
    sides = rows.groupby(["fixture", "club"]).agg(
        opponent=("opponent", "first"),
        club_goals=("club_goals", "first"),
        scored=("goals_scored", "sum"),
        own_goals=("own_goals", "sum"),
    )
    other_side = pd.MultiIndex.from_arrays(
        [sides.index.get_level_values("fixture"), sides["opponent"]]
    )
    gifted = sides["own_goals"].reindex(other_side, fill_value=0).to_numpy()
    return int((sides["club_goals"] != sides["scored"] + gifted).sum())


def summarise(history: pd.DataFrame) -> pd.DataFrame:
    """One line per season, for the report."""
    per_week = history.groupby(["season", "gw", "player"]).size()
    by_season = history.groupby("season")
    return pd.DataFrame(
        {
            "rows": by_season.size(),
            "players": by_season["player"].nunique(),
            "matches": by_season["fixture"].nunique(),
            "gameweeks": by_season["gw"].nunique(),
            "didn't play": by_season["minutes"].agg(
                lambda minutes: f"{(minutes == 0).mean():.0%}"
            ),
            "double weeks": (per_week > 1).groupby("season").sum(),
        }
    )


def main() -> None:
    try:
        download(RAW_FOLDER, fetch_url)
        history = load_history()
    except (OSError, ValueError) as error:
        sys.exit(f"Could not build the table: {error}")

    print(summarise(history).to_string())
    print(f"\n{len(history):,} rows in total")

    problems = find_problems(history)
    if problems:
        sys.exit("Problems found:\n" + "\n".join(problems))
    print("All checks passed")
