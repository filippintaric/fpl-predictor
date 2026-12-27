"""The most important test: later results must not change a prediction."""

from helpers import match, table

from fpl_predictor.baseline import last_5_average, last_10_average, season_average
from fpl_predictor.evaluate import evaluate

SEASONS = ["2022-23", "2023-24"]


def predictions_before(history, predict, gw):
    """What we'd predict in 2023-24, up to and including gameweek `gw`."""
    results = evaluate(history, predict, SEASONS[1:])
    return results.loc[results["gw"] <= gw, "predicted"].tolist()


def test_changing_results_after_the_deadline_changes_no_prediction():
    history = table(
        *[
            match(season, gw, points=(gw * player) % 7, player=player)
            for season in SEASONS
            for gw in range(1, 9)
            for player in (1, 2, 3)
        ]
    )
    # Gameweek 4 of the last season and everything after it: nonsense results.
    not_known_yet = (history["season"] == SEASONS[1]) & (history["gw"] >= 4)
    nonsense = history.assign(
        total_points=history["total_points"].mask(not_known_yet, 1000)
    )

    for predict in (season_average, last_5_average, last_10_average):
        real = predictions_before(history, predict, gw=4)
        assert len(real) == 12
        assert predictions_before(nonsense, predict, gw=4) == real
