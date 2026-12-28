import pandas as pd
import pytest

from fpl_predictor.points import (
    best_rated,
    gradient_boosting,
    if_playing,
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
         "recent_points": form, "opponent_position": 10, "home": True,
         "position": "MID", "price": 5.0, **changes}
        for player, (form, points) in enumerate(points_by_form * 25)
    ]  # fmt: skip
    return pd.DataFrame(rows)


PAST = inputs(LAST, [(1.0, 2), (5.0, 6)])


def both(*tables):
    return pd.concat(tables, ignore_index=True)


# --- inputs that only count if the player plays. Filip's part. ---


def one_row(chance, home=True):
    return pd.DataFrame(
        {"60_plus": [chance], "recent_points": [4.0], "price": [6.0],
         "opponent_position": [10], "home": [home]}
    )  # fmt: skip


def test_if_playing_multiplies_each_input_by_the_chance_of_60_minutes():
    row = if_playing(one_row(0.25)).iloc[0]
    assert row["recent_points_if_playing"] == 1.0
    assert row["price_if_playing"] == 1.5
    assert row["opponent_position_if_playing"] == 2.5
    assert row["home_if_playing"] == 0.25


def test_if_playing_gives_no_home_bonus_away():
    assert if_playing(one_row(0.5, home=False))["home_if_playing"].tolist() == [0.0]


def test_if_playing_keeps_the_inputs_themselves():
    row = one_row(0.5)
    result = if_playing(row)
    pd.testing.assert_frame_equal(result[row.columns], one_row(0.5))
    pd.testing.assert_frame_equal(row, one_row(0.5))  # the original didn't change


# --- the models ---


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
