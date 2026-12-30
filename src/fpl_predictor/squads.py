"""Do better predictions give better squads?

Run with: uv run fpl-squads
"""

import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from fpl_predictor.baseline import last_10_average
from fpl_predictor.evaluate import TUNING_SEASONS, evaluate
from fpl_predictor.history import load_history
from fpl_predictor.injuries import load_injuries
from fpl_predictor.lineup import points_scored, results_by_gameweek
from fpl_predictor.optimiser import best_squad
from fpl_predictor.points import all_inputs, linear_regression, predict_points

PLAYER = ["season", "gw", "player"]


def real_points(predictions: pd.DataFrame, history: pd.DataFrame) -> pd.Series:
    """What the best squad for these predictions really scored, for each gameweek.

    `predictions` has one row per player per gameweek, with predicted. Every gameweek
    gets a new squad from scratch, at that week's prices.
    """
    details = history.drop_duplicates(PLAYER)[
        [*PLAYER, "name", "position", "club", "value"]
    ]
    table = (
        predictions[[*PLAYER, "predicted"]]
        .merge(details, on=PLAYER, validate="1:1")
        .merge(results_by_gameweek(history), on=PLAYER, validate="1:1")
    )
    table["price"] = table["value"] / 10
    weeks = dict(list(table.groupby(["season", "gw"])))

    def score(week: pd.DataFrame) -> int:
        return points_scored(best_squad(week))

    with ThreadPoolExecutor(max_workers=4) as pool:
        points = list(pool.map(score, weeks.values()))
    index = pd.MultiIndex.from_tuples(weeks, names=["season", "gw"])
    return pd.Series(points, index=index)


def share_better(ours: pd.Series, theirs: pd.Series, draws: int = 2000) -> float:
    """How often `ours` has more points if we draw the gameweeks again at random.

    Each draw takes as many gameweeks as there are, and some come up more than once. A
    share near 1 means the lead doesn't depend on a few lucky weeks.
    """
    lead = (ours - theirs).to_numpy()
    picks = np.random.default_rng(0).integers(0, len(lead), (draws, len(lead)))
    return float((lead[picks].mean(axis=1) > 0).mean())


def main() -> None:
    try:
        history = load_history()
        injuries = load_injuries(history)
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history and fpl-injuries")

    history = history[history["season"] <= TUNING_SEASONS[-1]]
    inputs = all_inputs(history, injuries)
    model = predict_points(inputs, linear_regression(), TUNING_SEASONS)
    baseline = evaluate(history, last_10_average, TUNING_SEASONS)
    points = pd.DataFrame(
        {
            "our model": real_points(model, history),
            "last 10 matches": real_points(baseline, history),
        }
    )

    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}\n")
    print("Real points per gameweek, with a new squad every week")
    per_season = points.groupby("season").mean()
    per_season.loc["all"] = points.mean()
    print(per_season.round(1).to_string())
    share = share_better(points["our model"], points["last 10 matches"])
    print(f"\nOur model scores more in {share:.1%} of 2,000 random re-draws")
