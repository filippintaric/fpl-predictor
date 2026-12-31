"""The final test: two seasons the model has never seen, opened only once.

Rehearse on the tuning seasons:  uv run fpl-final
The real test, only once:        uv run fpl-final --open
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fpl_predictor.ahead import last_10_ahead, predict_ahead
from fpl_predictor.archive import load_average_scores
from fpl_predictor.history import PROJECT_ROOT, load_history
from fpl_predictor.injuries import load_injuries
from fpl_predictor.replay import WEEKS, replay_seasons
from fpl_predictor.squads import share_better

FINAL_SEASONS = ["2024-25", "2025-26"]
# The tuning seasons for which we know the average manager's score.
REHEARSAL_SEASONS = ["2020-21", "2021-22", "2022-23", "2023-24"]
RESULT = PROJECT_ROOT / "results" / "final_test.csv"
DETAILS = PROJECT_ROOT / "data" / "final_test"  # squads and predictions, not published
CLEARLY = 0.95  # in at least this share of the re-draws

PLAYER = ["season", "gw", "player"]


# --- the three targets ---


def compare_errors(
    ours: pd.DataFrame, theirs: pd.DataFrame, draws: int = 2000
) -> pd.DataFrame:
    """RMSE of both predictions for the next gameweek: one line per season.

    Both tables have season, gw, player, predicted and actual. `share` is how often we
    are better if we draw the gameweeks again at random.
    """
    both = ours.merge(theirs[[*PLAYER, "predicted"]], on=PLAYER, validate="1:1")
    if not len(both) == len(ours) == len(theirs):
        raise ValueError("The two predictions are not about the same players")
    table = both.assign(
        ours=(both["predicted_x"] - both["actual"]) ** 2,
        theirs=(both["predicted_y"] - both["actual"]) ** 2,
        players=1,
    )
    lines = {}
    for season, rows in table.groupby("season"):
        weeks = rows.groupby("gw")[["ours", "theirs", "players"]].sum().to_numpy()
        picks = np.random.default_rng(0).integers(0, len(weeks), (draws, len(weeks)))
        drawn = weeks[picks].sum(axis=1)
        rmse = (rows[["ours", "theirs"]].mean() ** 0.5).to_dict()
        lines[season] = {
            **rmse,
            "better": rmse["ours"] < rmse["theirs"],
            "share": (drawn[:, 0] < drawn[:, 1]).mean(),
        }
    return pd.DataFrame(lines).T.astype({"better": bool, "share": float})


def compare_points(ours: pd.Series, theirs: pd.Series) -> pd.DataFrame:
    """Points in the gameweeks both have: one line per season."""
    both = pd.DataFrame({"ours": ours, "theirs": theirs}).dropna()
    lines = {}
    for season, rows in both.groupby("season"):
        total = rows.sum()
        lines[season] = {
            **total.to_dict(),
            "better": total["ours"] > total["theirs"],
            "share": share_better(rows["ours"], rows["theirs"]),
        }
    return pd.DataFrame(lines).T.astype({"better": bool, "share": float})


def in_words(better: bool, share: float) -> str:
    """What we say about a comparison. Agreed before the test (decision 43)."""
    if not better:
        return "not better"
    return "clearly better" if share >= CLEARLY else "better, but could be luck"


# --- running it ---


def refuse_second(result: Path) -> None:
    if result.exists():
        sys.exit(f"The final test has already run. Its result is in {result}")


def run(
    history: pd.DataFrame,
    injuries: pd.DataFrame,
    average: pd.Series,
    seasons: list[str],
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """The three comparisons, and everything they are based on."""
    predictions = {
        "model": predict_ahead(history, injuries, seasons, WEEKS),
        "last 10": last_10_ahead(history, seasons, WEEKS),
    }
    replays = {
        name: replay_seasons(history, table, seasons, WEEKS)
        for name, table in predictions.items()
    }
    actual = history.groupby(PLAYER)["total_points"].sum().rename("actual")
    next_week = {
        name: table[table["ahead"] == 0].join(actual, on=PLAYER)
        for name, table in predictions.items()
    }
    points = {
        name: table.set_index(["season", "gw"])["points"]
        for name, table in replays.items()
    }
    comparisons = {
        "1. Error of the predictions (RMSE), against the last 10 matches": (
            compare_errors(next_week["model"], next_week["last 10"])
        ),
        "2. Points in the replay, against the last 10 matches": (
            compare_points(points["model"], points["last 10"])
        ),
        "3. Points in the replay, against the average manager": (
            compare_points(points["model"], average)
        ),
    }
    details = {
        "gameweeks": pd.DataFrame({**points, "average manager": average})
        .dropna(subset=["model"])
        .reset_index(),
        **{f"predictions {name}": table for name, table in next_week.items()},
        **{f"replay {name}": table for name, table in replays.items()},
    }
    return comparisons, details


def main() -> None:
    opened = sys.argv[1:] == ["--open"]
    if sys.argv[1:] and not opened:
        sys.exit("Use: uv run fpl-final, or uv run fpl-final --open for the real test")
    seasons = FINAL_SEASONS if opened else REHEARSAL_SEASONS
    if opened:
        refuse_second(RESULT)

    try:
        history = load_history()
        injuries = load_injuries(history)
        average = load_average_scores(history, seasons)
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history and fpl-injuries")

    history = history[history["season"] <= seasons[-1]]
    print("The final test" if opened else "A rehearsal on tuning seasons")
    print("This takes several minutes.")
    comparisons, details = run(history, injuries, average, seasons)

    if opened:
        DETAILS.mkdir(parents=True, exist_ok=True)
        for name, table in details.items():
            table.to_pickle(DETAILS / f"{name}.pkl")
        RESULT.parent.mkdir(exist_ok=True)
        details["gameweeks"].to_csv(RESULT, index=False)
    for title, table in comparisons.items():
        verdict = [
            in_words(b, s) for b, s in zip(table["better"], table["share"], strict=True)
        ]
        shown = table.drop(columns="better").assign(verdict=verdict)
        print(f"\n{title}")
        print(shown.to_string(float_format="{:.3f}".format))
