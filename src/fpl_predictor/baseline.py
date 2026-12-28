"""Simple predictions. Any real model has to beat `last_10_average`.

Each function gets:
  past      every player-match row known before the deadline, oldest first
  upcoming  the rows to predict, without their results
and returns the predicted points for each row of `upcoming`.

Run with: uv run fpl-baseline
"""

import sys

import pandas as pd

from fpl_predictor.evaluate import TUNING_SEASONS, errors, evaluate
from fpl_predictor.history import load_history


def this_and_last_season(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
    """The rows of `past` that are recent enough to use."""
    this_season = upcoming["season"].iloc[0]
    start = int(this_season[:4]) - 1
    last_season = f"{start}-{(start + 1) % 100:02d}"
    return past[past["season"] >= last_season]


def position_average(
    past: pd.DataFrame, upcoming: pd.DataFrame, column: str = "total_points"
) -> pd.Series:
    """The average of `column` for each row's position, missed matches included."""
    recent = this_and_last_season(past, upcoming)
    averages = recent.groupby("position")[column].mean()
    return upcoming["position"].map(averages)


def season_average(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.Series:
    """The player's average this season. Without a match yet: their position's."""
    this_season = past[past["season"] == upcoming["season"].iloc[0]]
    averages = this_season.groupby("player")["total_points"].mean()
    return upcoming["player"].map(averages).fillna(position_average(past, upcoming))


def last_n_average(past: pd.DataFrame, upcoming: pd.DataFrame, n: int, column: str = 'total_points') -> pd.Series:
    """The average of `column` over the player's last `n` matches.

    - A match the player missed counts too. (Those rows are already in `past`.)
    - Only matches from this season and the last one count.
    - With fewer than `n` matches, each missing one counts as the position's average.
    """
    recent = this_and_last_season(past, upcoming)
    last_n = recent.groupby('player').tail(n)
    points = last_n.groupby('player')[column].sum()
    matches = last_n.groupby('player')[column].size()

    points = upcoming["player"].map(points).fillna(0)
    matches = upcoming["player"].map(matches).fillna(0)
    pos_average = position_average(past, upcoming, column)

    return (points + (n - matches) * pos_average) / n


def last_5_average(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.Series:
    return last_n_average(past, upcoming, n=5)


def last_10_average(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.Series:
    """The score to beat. Of 3, 5, 10 and 20 matches, 10 and 20 had the lowest RMSE."""
    return last_n_average(past, upcoming, n=10)


def main() -> None:
    try:
        history = load_history()
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history")

    methods = {
        "season average": season_average,
        "last 5 matches": last_5_average,
        "last 10 matches": last_10_average,
    }
    tables = {
        name: errors(evaluate(history, predict, TUNING_SEASONS))
        for name, predict in methods.items()
    }
    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}\n")
    print(pd.concat(tables).to_string(float_format="{:.3f}".format))
