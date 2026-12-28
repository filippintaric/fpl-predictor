"""Predict how many points a player scores.

Run with: uv run fpl-points
"""

import sys
from collections.abc import Sequence

import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from fpl_predictor import minutes
from fpl_predictor.baseline import last_10_average
from fpl_predictor.evaluate import TUNING_SEASONS, errors, evaluate
from fpl_predictor.features import inputs_by_gameweek, minutes_inputs, points_inputs
from fpl_predictor.history import load_history
from fpl_predictor.injuries import load_injuries

INPUTS = [
    *minutes.OUTCOMES, "recent_points", "opponent_position", "home", "position", "price",
]  # fmt: skip
IF_PLAYING = [
    "recent_points_if_playing", "price_if_playing", "opponent_position_if_playing",
    "home_if_playing",
]  # fmt: skip


def if_playing(inputs: pd.DataFrame) -> pd.DataFrame:
    """Add four inputs that count only as much as the player is likely to play.

    A weak opponent is worth nothing to someone on the bench. So each of these is an
    input multiplied by the chance of 60+ minutes (the column "60_plus"):

    recent_points_if_playing, price_if_playing, opponent_position_if_playing,
    home_if_playing

    The columns that were already there stay as they are.
    """
    return inputs.assign(
        recent_points_if_playing = inputs['recent_points']*inputs['60_plus'],
        price_if_playing=inputs['price'] * inputs['60_plus'],
        opponent_position_if_playing = inputs['opponent_position'] * inputs['60_plus'],
        home_if_playing = inputs['home'] * inputs['60_plus']
    )


# --- the models ---


def _prepare(columns: Sequence[str]) -> ColumnTransformer:
    """Turn these input columns into numbers a model can use."""
    return ColumnTransformer(
        [
            ("numbers", StandardScaler(), [c for c in columns if c != "position"]),
            (
                "position",
                OneHotEncoder(sparse_output=False),
                [c for c in columns if c == "position"],
            ),
        ]
    )


def linear_regression(columns: Sequence[str] = (*INPUTS, *IF_PLAYING)) -> Pipeline:
    """The simple model: it adds up the effect of each input."""
    return make_pipeline(_prepare(columns), LinearRegression())


def gradient_boosting(columns: Sequence[str] = (*INPUTS, *IF_PLAYING)) -> Pipeline:
    """The stronger model: many small decision trees, so it can combine inputs."""
    return make_pipeline(
        _prepare(columns), HistGradientBoostingRegressor(random_state=0)
    )


def predict_points(
    inputs: pd.DataFrame, model: Pipeline, seasons: Sequence[str]
) -> pd.DataFrame:
    """Predict each season with a model that learned from all earlier seasons.

    One row per player per gameweek, like `evaluate`, so `errors` can score it.
    """
    minutes.refuse_gaps(inputs, INPUTS)
    inputs = if_playing(inputs)
    predicted = []
    for season in seasons:
        earlier = inputs[inputs["season"] < season]
        upcoming = inputs[inputs["season"] == season]
        fitted = clone(model).fit(earlier, earlier["total_points"])
        predicted.append(upcoming.assign(predicted=fitted.predict(upcoming)))

    # Two matches in one gameweek count together, as they do in FPL.
    return (
        pd.concat(predicted)
        .groupby(["season", "gw", "player"], as_index=False)
        .agg(
            predicted=("predicted", "sum"),
            actual=("total_points", "sum"),
            minutes=("minutes", "sum"),
        )
    )


# --- measuring ---


def best_rated(results: pd.DataFrame, n: int = 20) -> float:
    """What the `n` players with the highest predictions really scored, on average."""
    best = results.sort_values("predicted", ascending=False)
    return best.groupby(["season", "gw"]).head(n)["actual"].mean()


def all_inputs(history: pd.DataFrame, injuries: pd.DataFrame) -> pd.DataFrame:
    """Every input of the points model, for the first season and the tuning seasons."""

    def make_inputs(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
        for_points = points_inputs(past, upcoming)
        for_minutes = minutes_inputs(past, upcoming, injuries)
        only_here = for_points.columns.difference(for_minutes.columns)
        return for_minutes.join(for_points[only_here])

    seasons = [minutes.FIRST_SEASON, *TUNING_SEASONS]
    inputs = inputs_by_gameweek(history, seasons, make_inputs)
    return minutes.honest_chances(inputs, minutes.gradient_boosting())


def main() -> None:
    try:
        history = load_history()
        injuries = load_injuries(history)
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history and fpl-injuries")

    history = history[history["season"] <= TUNING_SEASONS[-1]]
    inputs = all_inputs(history, injuries)
    methods = {
        "last 10 matches": evaluate(history, last_10_average, TUNING_SEASONS),
        "linear regression": predict_points(
            inputs, linear_regression(), TUNING_SEASONS
        ),
        "gradient boosting": predict_points(
            inputs, gradient_boosting(), TUNING_SEASONS
        ),
    }

    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}\n")
    tables = {name: errors(results) for name, results in methods.items()}
    print(pd.concat(tables).to_string(float_format="{:.3f}".format))

    print("\nRMSE per season, all players")
    per_season = {
        name: {
            season: errors(rows).loc["all players", "RMSE"]
            for season, rows in results.groupby("season")
        }
        for name, results in methods.items()
    }
    print(pd.DataFrame(per_season).round(3).to_string())

    print("\nReal points of the 20 highest predictions in each gameweek, on average")
    print(pd.Series({n: best_rated(r) for n, r in methods.items()}).round(2).to_string())
