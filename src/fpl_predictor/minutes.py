"""Predict the chance that a player doesn't play, plays 1-59 or plays 60+ minutes.

Run with: uv run fpl-minutes
"""

import sys
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

from fpl_predictor.baseline import last_n_average, position_average
from fpl_predictor.evaluate import (
    KNOWN_BEFORE_DEADLINE,
    TUNING_SEASONS,
    Split,
    walk_forward,
)
from fpl_predictor.history import load_history

OUTCOMES = ["none", "under_60", "60_plus"]  # FPL gives 0, 1 and 2 points for these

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
    for past, upcoming in split(history, seasons):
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


def main() -> None:
    try:
        history = load_history()
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history")

    results = predict_chances(history, last_4_chances, TUNING_SEASONS)
    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}\n")
    print(pd.DataFrame({"last 4 matches": chance_errors(results)}).T.round(3).to_string())
