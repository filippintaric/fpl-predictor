"""Test a prediction method the way it would be used: one gameweek at a time."""

from collections.abc import Callable, Iterable, Iterator, Sequence

import pandas as pd

# 2016-17 is only used as history. 2024-25 and 2025-26 are the final test and stay
# closed until milestone 4.
TUNING_SEASONS = [
    "2017-18", "2018-19", "2019-20", "2020-21", "2021-22", "2022-23", "2023-24",
]  # fmt: skip

# What a prediction method may see about the matches it predicts.
KNOWN_BEFORE_DEADLINE = [
    "season", "gw", "kickoff", "fixture", "player", "element", "name", "position",
    "club", "opponent", "home", "value",
]  # fmt: skip

# Gets (past, upcoming) and returns points for each row of upcoming.
Predict = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]
Split = Callable[
    [pd.DataFrame, Sequence[str]], Iterable[tuple[pd.DataFrame, pd.DataFrame]]
]


def walk_forward(
    history: pd.DataFrame, seasons: Sequence[str]
) -> Iterator[tuple[pd.DataFrame, pd.DataFrame]]:
    """Step through `seasons` one gameweek at a time, in time order.

    For each gameweek, give two tables:
      past      every row from earlier gameweeks, including all earlier seasons
      upcoming  the rows of this gameweek

    Nothing from this gameweek or later may be in `past`.
    """
    for season in seasons:
        rows = history[history['season']==season]
        for gw in rows['gw'].unique():
            upcoming = rows[rows['gw']== gw]
            past = history[
                ((history['gw']<gw) & (history['season'] == season ))| 
                (history['season']<season)
            ]
            yield (past, upcoming)


def with_last_season(history: pd.DataFrame, season: str) -> pd.DataFrame:
    """The rows of `season` and of the season before it.

    Nothing we use looks further back, and a smaller table is much faster.
    """
    last_season = history.loc[history["season"] < season, "season"].max()
    return history[history["season"].isin([last_season, season])]


def evaluate(
    history: pd.DataFrame,
    predict: Predict,
    seasons: Sequence[str],
    split: Split = walk_forward,
) -> pd.DataFrame:
    """Predict every gameweek of `seasons`: one row per player per gameweek."""
    weeks = []
    for past, upcoming in split(history, seasons):
        known = [c for c in KNOWN_BEFORE_DEADLINE if c in upcoming]
        predicted = predict(past, upcoming[known])  # the results stay hidden
        weeks.append(upcoming.assign(predicted=predicted))
    rows = pd.concat(weeks, ignore_index=True)

    missing = rows["predicted"].isna().sum()
    if missing:
        raise ValueError(f"{missing} rows without a prediction")

    # Two matches in one gameweek count together, as they do in FPL.
    return rows.groupby(["season", "gw", "player"], as_index=False).agg(
        predicted=("predicted", "sum"),
        actual=("total_points", "sum"),
        minutes=("minutes", "sum"),
    )


def errors(results: pd.DataFrame) -> pd.DataFrame:
    """MAE and RMSE, for everyone and for those who played.

    Who played is only known afterwards, so the second line is for reporting.
    """
    groups = {
        "all players": results,
        "those who played": results[results["minutes"] > 0],
    }
    lines = {}
    for name, group in groups.items():
        miss = group["predicted"] - group["actual"]
        lines[name] = {
            "MAE": miss.abs().mean(),
            "RMSE": (miss**2).mean() ** 0.5,
            "predictions": len(group),
        }
    return pd.DataFrame(lines).T
