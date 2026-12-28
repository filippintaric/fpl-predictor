import pandas as pd
import pytest

from fpl_predictor.points import (
    best_rated,
    gradient_boosting,
    linear_regression,
    predict_points,
)

LAST, THIS = "2022-23", "2023-24"

both_models = pytest.mark.parametrize("model", [linear_regression, gradient_boosting])


def inputs(season, points_by_form, **changes):
    """25 players for each pair of (recent points, points in the next match)."""
    rows = [
        {"season": season, "gw": 1, "player": player, "fixture": 1, "minutes": 90,
         "total_points": points, "none": 0.1, "under_60": 0.2, "60_plus": 0.7,
         "recent_points": form, "club_position": 5, "opponent_position": 10,
         "home": True, "position": "MID", "price": 5.0, **changes}
        for player, (form, points) in enumerate(points_by_form * 25)
    ]  # fmt: skip
    return pd.DataFrame(rows)


PAST = inputs(LAST, [(1.0, 2), (5.0, 6)])


def both(*tables):
    return pd.concat(tables, ignore_index=True)


@both_models
def test_model_learns_from_earlier_seasons(model):
    rows = both(PAST, inputs(THIS, [(1.0, 0), (5.0, 0)]))
    results = predict_points(rows, model(), [THIS])
    assert results["predicted"].iloc[0] == pytest.approx(2, abs=0.2)
    assert results["predicted"].iloc[1] == pytest.approx(6, abs=0.2)
    assert results["actual"].tolist() == [0] * 50


@both_models
def test_model_does_not_learn_from_the_season_it_predicts_or_later(model):
    predicted = [
        predict_points(
            both(PAST, inputs(THIS, [(1.0, x)]), inputs("2024-25", [(1.0, x)])),
            model(),
            [THIS],
        )["predicted"].tolist()
        for x in (0, 20)
    ]
    assert predicted[0] == predicted[1]


@both_models
def test_two_matches_in_one_gameweek_are_added_up(model):
    match = inputs(THIS, [(5.0, 3)]).head(1)
    rows = both(PAST, match, match.assign(fixture=2, total_points=4, minutes=10))
    results = predict_points(rows, model(), [THIS])
    assert len(results) == 1
    assert results["predicted"].tolist() == pytest.approx([12], abs=0.4)
    assert results["actual"].tolist() == [7]
    assert results["minutes"].tolist() == [100]


@both_models
def test_model_refuses_a_gap(model):
    rows = both(PAST, inputs(THIS, [(1.0, 0)], recent_points=float("nan")))
    with pytest.raises(ValueError, match="recent_points"):
        predict_points(rows, model(), [THIS])


def test_best_rated_gives_the_real_points_of_the_highest_predictions():
    results = pd.DataFrame(
        {"season": THIS, "gw": [1, 1, 1, 2, 2, 2], "player": [1, 2, 3, 1, 2, 3],
         "predicted": [3.0, 2.0, 1.0, 1.0, 2.0, 3.0], "actual": [10, 4, 0, 0, 2, 0]}
    )  # fmt: skip
    # Gameweek 1: players 1 and 2 (10 and 4). Gameweek 2: players 3 and 2 (0 and 2).
    assert best_rated(results, n=2) == pytest.approx(4)
