"""Predict the chance that a player doesn't play, plays 1-59 or plays 60+ minutes.

Run with: uv run fpl-minutes
"""

import sys
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from fpl_predictor.baseline import last_n_average, position_average
from fpl_predictor.evaluate import (
    KNOWN_BEFORE_DEADLINE,
    TUNING_SEASONS,
    Split,
    walk_forward,
    with_last_season,
)
from fpl_predictor.features import inputs_by_gameweek, minutes_inputs
from fpl_predictor.history import load_history
from fpl_predictor.injuries import load_injuries

OUTCOMES = ["none", "under_60", "60_plus"]  # FPL gives 0, 1 and 2 points for these
NUMBERS = [
    "played_share", "played_60_share", "played_share_3", "played_60_share_3",
    "last_minutes", "price",
]  # fmt: skip
CATEGORIES = ["status", "position"]
INPUTS = [*NUMBERS, "chance", *CATEGORIES]
FIRST_SEASON = "2016-17"  # only for learning

# Gets (past, upcoming) and returns one column per outcome, for each row of upcoming.
PredictChances = Callable[[pd.DataFrame, pd.DataFrame], pd.DataFrame]


# --- measuring ---


def outcome(minutes: pd.Series) -> pd.Series:
    """Which of the three outcomes happened."""
    names = np.select([minutes == 0, minutes < 60], OUTCOMES[:2], default=OUTCOMES[2])
    return pd.Series(names, index=minutes.index)


def predict_chances(
    history: pd.DataFrame,
    predict: PredictChances,
    seasons: Sequence[str],
    split: Split = walk_forward,
) -> pd.DataFrame:
    """Predict every gameweek of `seasons`: one row per player per match."""
    weeks = []
    for season in seasons:
        for past, upcoming in split(with_last_season(history, season), [season]):
            known = [c for c in KNOWN_BEFORE_DEADLINE if c in upcoming]
            chances = predict(past, upcoming[known])  # the results stay hidden
            weeks.append(upcoming.join(chances[OUTCOMES]))
    return pd.concat(weeks, ignore_index=True)


def chance_errors(results: pd.DataFrame) -> pd.Series:
    """Log loss and Brier score of the predicted chances. Lower is better for both.

    log loss     minus the logarithm of the chance we gave to what happened
    Brier score  squared differences between the chances and what happened (1 or 0)
    """
    chances = results[OUTCOMES]
    possible = (chances > 0).all(axis=1) & np.isclose(chances.sum(axis=1), 1)
    if not possible.all():
        raise ValueError(
            f"{(~possible).sum()} rows with a chance of 0 or less, or not adding up to 1"
        )

    happened = pd.get_dummies(outcome(results["minutes"])).reindex(
        columns=OUTCOMES, fill_value=False
    )
    chance_of_what_happened = chances.where(happened).sum(axis=1)
    return pd.Series(
        {
            "log loss": -np.log(chance_of_what_happened).mean(),
            "Brier score": ((chances - happened) ** 2).sum(axis=1).mean(),
            "predictions": len(results),
        }
    )


# --- the simple prediction to beat ---


def last_4_chances(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
    """How often each outcome happened in the player's last 4 matches.

    One imaginary match with the position's average is added. Without it, an outcome
    that didn't happen in 4 matches would get a chance of 0.
    """
    happened = outcome(past["minutes"])
    past = past.assign(**{name: happened == name for name in OUTCOMES})
    return pd.DataFrame(
        {
            name: (
                4 * last_n_average(past, upcoming, n=4, column=name)
                + position_average(past, upcoming, column=name)
            )
            / 5
            for name in OUTCOMES
        }
    )


# --- the model ---


def _prepare(columns: Sequence[str]) -> ColumnTransformer:
    """Turn these input columns into numbers a model can use."""
    # Only the chance has gaps: no snapshot. The status "unknown" then tells the model.
    fill_gaps = SimpleImputer(
        strategy="constant", fill_value=100, keep_empty_features=True
    )
    return ColumnTransformer(
        [
            # Same scale for all numbers, so their weights can be compared.
            ("numbers", StandardScaler(), [c for c in NUMBERS if c in columns]),
            (
                "chance",
                make_pipeline(fill_gaps, StandardScaler()),
                [c for c in ["chance"] if c in columns],
            ),
            # One yes/no column per status and per position.
            (
                "categories",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                [c for c in CATEGORIES if c in columns],
            ),
        ]
    )


def logistic_regression(columns: Sequence[str] = INPUTS) -> Pipeline:
    """The simple model: it adds up the effect of each input."""
    return make_pipeline(_prepare(columns), LogisticRegression(max_iter=1000))


def gradient_boosting(columns: Sequence[str] = INPUTS) -> Pipeline:
    """The stronger model: many small decision trees, so it can combine inputs.

    Default settings. The fixed random state gives the same result every time.
    """
    return make_pipeline(
        _prepare(columns), HistGradientBoostingClassifier(random_state=0)
    )


def predict_with_model(
    inputs: pd.DataFrame, model: Pipeline, seasons: Sequence[str]
) -> pd.DataFrame:
    """Predict each season with a model that learned from all earlier seasons."""
    refuse_gaps(inputs, [*NUMBERS, *CATEGORIES])
    predicted = [
        learn_and_predict(
            model, inputs[inputs["season"] < season], inputs[inputs["season"] == season]
        )
        for season in seasons
    ]
    return pd.concat(predicted, ignore_index=True)


def honest_chances(inputs: pd.DataFrame, model: Pipeline) -> pd.DataFrame:
    """Chances for every row, each from a model that hadn't seen its result.

    The points model learns from these. With chances from a model that had seen the
    results, it would trust them too much.

    The first season has no earlier one to learn from. Its gameweeks are split into
    five groups, and each group is predicted by a model that learned from the others.
    """
    first_season, *later = sorted(inputs["season"].unique())
    first = inputs[inputs["season"] == first_season]
    group = first["gw"] % 5
    predicted = [
        learn_and_predict(model, first[group != g], first[group == g])
        for g in sorted(group.unique())
    ]
    # Back in the original order: gradient boosting learns slightly differently from the
    # same rows in another order.
    in_order = pd.concat(predicted).sort_index()
    return pd.concat(
        [in_order, predict_with_model(inputs, model, later)], ignore_index=True
    )


def refuse_gaps(inputs: pd.DataFrame, columns: Sequence[str]) -> None:
    """Stop if there are gaps. Gradient boosting would accept them without a word."""
    gaps = inputs[inputs.columns.intersection(columns)].isna().any()
    if gaps.any():
        raise ValueError(f"Gaps in the inputs: {list(gaps[gaps].index)}")


def learn_and_predict(
    model: Pipeline, known: pd.DataFrame, upcoming: pd.DataFrame
) -> pd.DataFrame:
    fitted = clone(model).fit(known, outcome(known["minutes"]))
    chances = pd.DataFrame(
        fitted.predict_proba(upcoming),
        columns=fitted.classes_,  # scikit-learn's own order, not ours
        index=upcoming.index,
    )
    return upcoming.join(chances[OUTCOMES])


def main() -> None:
    try:
        history = load_history()
        injuries = load_injuries(history)
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history and fpl-injuries")

    history = history[history["season"] <= TUNING_SEASONS[-1]]
    inputs = inputs_by_gameweek(
        history,
        [FIRST_SEASON, *TUNING_SEASONS],
        lambda past, upcoming: minutes_inputs(past, upcoming, injuries),
    )
    methods = {
        "last 4 matches": predict_chances(history, last_4_chances, TUNING_SEASONS),
        "logistic regression": predict_with_model(
            inputs, logistic_regression(), TUNING_SEASONS
        ),
        "gradient boosting": predict_with_model(
            inputs, gradient_boosting(), TUNING_SEASONS
        ),
    }
    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}\n")
    errors = {name: chance_errors(results) for name, results in methods.items()}
    print(pd.DataFrame(errors).T.round(3).to_string())

    print("\nLog loss per season")
    per_season = {
        name: {s: chance_errors(rows)["log loss"] for s, rows in results.groupby("season")}
        for name, results in methods.items()
    }
    print(pd.DataFrame(per_season).round(3).to_string())
