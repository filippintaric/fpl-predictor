from math import log

import numpy as np
import pandas as pd
import pytest
from helpers import match, table

from fpl_predictor.minutes import (
    OUTCOMES,
    chance_errors,
    gradient_boosting,
    honest_chances,
    last_4_chances,
    logistic_regression,
    outcome,
    predict_chances,
    predict_with_model,
)

THIS = "2023-24"


def results(*rows):
    """Rows of (chance of none, of under 60, of 60+, minutes played)."""
    return pd.DataFrame(rows, columns=[*OUTCOMES, "minutes"])


# --- the three outcomes ---


def test_outcome_of_a_match():
    minutes = pd.Series([0, 1, 59, 60, 90])
    assert outcome(minutes).tolist() == [
        "none", "under_60", "under_60", "60_plus", "60_plus",
    ]  # fmt: skip


# --- the measure ---


def test_log_loss_looks_at_the_chance_of_what_happened():
    # The first player didn't play (chance 0.7), the second played 60+ (chance 0.5).
    errors = chance_errors(results((0.7, 0.1, 0.2, 0), (0.4, 0.1, 0.5, 90)))
    assert errors["log loss"] == pytest.approx((-log(0.7) - log(0.5)) / 2)


def test_brier_score_adds_up_the_squared_misses():
    errors = chance_errors(results((0.7, 0.1, 0.2, 0)))
    assert errors["Brier score"] == pytest.approx(0.3**2 + 0.1**2 + 0.2**2)


def test_counts_the_predictions():
    assert chance_errors(results((0.7, 0.1, 0.2, 0)))["predictions"] == 1


@pytest.mark.parametrize(
    "chances",
    [
        (0.0, 0.5, 0.5),  # a chance of 0 would make the log loss infinite
        (0.5, 0.5, 0.5),  # adds up to more than 1
        (0.5, float("nan"), 0.5),
    ],
)
def test_refuses_impossible_chances(chances):
    # The player played 60+, so only a check can notice the 0 in the first example.
    with pytest.raises(ValueError, match="1 rows"):
        chance_errors(results((*chances, 90), (0.7, 0.1, 0.2, 0)))


# --- predicting one gameweek at a time ---


def test_predicts_every_match_without_showing_its_result():
    history = table(*[match(THIS, gw, points=2, minutes=gw * 10) for gw in (1, 2, 3)])
    seen = []

    def predict(past, upcoming):
        seen.append((past["gw"].tolist(), "minutes" in upcoming))
        return pd.DataFrame(
            {"none": 0.2, "under_60": 0.3, "60_plus": 0.5}, index=upcoming.index
        )

    predicted = predict_chances(history, predict, [THIS])
    assert seen == [([], False), ([1], False), ([1, 2], False)]
    assert predicted["gw"].tolist() == [1, 2, 3]
    assert predicted["minutes"].tolist() == [10, 20, 30]
    assert predicted[OUTCOMES].iloc[0].tolist() == [0.2, 0.3, 0.5]


def test_both_matches_of_a_double_gameweek_are_predicted_apart():
    history = table(match(THIS, 1, 2, day=7), match(THIS, 1, 2, day=10))

    def predict(past, upcoming):
        return pd.DataFrame(
            {"none": 0.2, "under_60": 0.3, "60_plus": 0.5}, index=upcoming.index
        )

    assert len(predict_chances(history, predict, [THIS])) == 2


# --- the simple prediction to beat ---


def upcoming(player, gw=30):
    return table(match(THIS, gw, None, player=player)).drop(
        columns=["total_points", "minutes"]
    )


def season_of(player, minutes):
    return [
        match(THIS, gw, 0, player=player, minutes=m)
        for gw, m in enumerate(minutes, start=1)
    ]


# Player 2 has all outcomes, so the position's average is never 0.
OTHER = season_of(2, [0, 0, 0, 30, 90])


def test_last_4_matches_plus_one_average_match():
    # Player 1's first match is too old. The other four: 60+ twice, 1-59 and none once.
    past = table(*season_of(1, [90, 90, 0, 30, 60]), *OTHER)
    chances = last_4_chances(past, upcoming(1)).iloc[0]
    # All 10 rows: 4 times none, 2 times under 60, 4 times 60+.
    assert chances["none"] == pytest.approx((1 + 0.4) / 5)
    assert chances["under_60"] == pytest.approx((1 + 0.2) / 5)
    assert chances["60_plus"] == pytest.approx((2 + 0.4) / 5)


def test_a_new_player_gets_the_position_average():
    chances = last_4_chances(table(*OTHER), upcoming(7)).iloc[0]
    assert chances.tolist() == pytest.approx([0.6, 0.2, 0.2])


def test_later_minutes_change_no_earlier_prediction():
    history = table(*season_of(1, [90, 90, 0, 30, 60, 90]), *season_of(2, [0, 30] * 3))
    nonsense = history.assign(minutes=history["minutes"].mask(history["gw"] >= 4, 1))

    def before(rows):
        predicted = predict_chances(rows, last_4_chances, [THIS])
        return predicted.loc[predicted["gw"].between(2, 4), OUTCOMES]

    assert len(before(history)) == 6
    pd.testing.assert_frame_equal(before(history), before(nonsense))


# --- the model ---


def inputs(season, minutes_by_share, **changes):
    """20 rows for each pair of (share of 60+ matches, minutes in the next match)."""
    rows = [
        {"season": season, "gw": 1, "player": 1, "fixture": 1, "minutes": minutes,
         "played_share": share, "played_60_share": share, "played_share_3": share,
         "played_60_share_3": share, "last_minutes": share * 90, "status": "a",
         "chance": 100.0, "price": 5.0, "position": "MID", **changes}
        for share, minutes in minutes_by_share * 20
    ]  # fmt: skip
    return pd.DataFrame(rows)


# In the past, regulars played on, others stayed out, and those in between came on.
PAST = inputs("2022-23", [(1.0, 90), (0.0, 0), (0.5, 30)])


both_models = pytest.mark.parametrize(
    "model", [logistic_regression, gradient_boosting]
)


@both_models
def test_model_learns_from_earlier_seasons(model):
    rows = pd.concat([PAST, inputs(THIS, [(1.0, 0), (0.0, 0)])], ignore_index=True)
    predicted = predict_with_model(rows, model(), [THIS])
    assert len(predicted) == 40
    assert predicted[OUTCOMES].iloc[0].idxmax() == "60_plus"
    assert predicted[OUTCOMES].iloc[1].idxmax() == "none"
    chance_errors(predicted)  # accepts the chances


@both_models
def test_model_does_not_learn_from_the_season_it_predicts_or_later(model):
    chances = [
        predict_with_model(
            pd.concat(
                [PAST, inputs(THIS, [(1.0, m), (0.0, m)]), inputs("2024-25", [(1.0, m)])],
                ignore_index=True,
            ),
            model(),
            [THIS],
        )[OUTCOMES]
        for m in (0, 90)
    ]
    pd.testing.assert_frame_equal(*chances)


@both_models
def test_model_handles_a_missing_snapshot_and_a_status_it_never_saw(model):
    rows = pd.concat(
        [
            PAST,
            inputs(THIS, [(1.0, 90)], status="unknown", chance=float("nan")),
            inputs(THIS, [(1.0, 90)], status="s", chance=0.0),
        ],
        ignore_index=True,
    )
    chance_errors(predict_with_model(rows, model(), [THIS]))


@both_models
def test_model_can_learn_from_seasons_without_any_snapshot(model):
    # Like 2016-17: no injury information at all.
    past = PAST.assign(status="unknown", chance=float("nan"))
    rows = pd.concat([past, inputs(THIS, [(1.0, 90)])], ignore_index=True)
    chance_errors(predict_with_model(rows, model(), [THIS]))


@both_models
def test_model_refuses_a_gap_in_any_other_input(model):
    rows = pd.concat([PAST, inputs(THIS, [(1.0, 90)], price=float("nan"))])
    with pytest.raises(ValueError, match="price"):
        predict_with_model(rows, model(), [THIS])


@both_models
def test_an_input_can_be_left_out(model):
    columns = ["played_60_share", "position"]
    rows = pd.concat([PAST, inputs(THIS, [(1.0, 90)])], ignore_index=True)
    needed = rows[["season", "minutes", *columns]]
    predicted = predict_with_model(needed, model(columns), [THIS])
    assert predicted[OUTCOMES].iloc[0].idxmax() == "60_plus"


def test_gradient_boosting_gives_the_same_result_every_time():
    # Above 10,000 rows it holds back a random part, to know when to stop learning.
    past = pd.concat([PAST] * 200, ignore_index=True)
    past["minutes"] = np.random.default_rng(1).choice([0, 30, 90], len(past))
    past["price"] = np.random.default_rng(2).uniform(4, 13, len(past))
    rows = pd.concat([past, inputs(THIS, [(1.0, 90), (0.5, 0)])], ignore_index=True)
    first, second = (
        predict_with_model(rows, gradient_boosting(), [THIS]) for _ in range(2)
    )
    pd.testing.assert_frame_equal(first, second)


def test_honest_chances_never_come_from_a_model_that_saw_the_result():
    # The first season has no earlier one, so its gameweeks are split into groups.
    first = pd.concat([PAST.assign(gw=gw) for gw in range(1, 11)])
    rows = pd.concat([first, inputs(THIS, [(1.0, 90)])], ignore_index=True)
    changed = rows.assign(minutes=rows["minutes"].mask(rows["gw"] == 3, 30))

    def chances_in_gameweek_3(table):
        chances = honest_chances(table, logistic_regression())
        assert len(chances) == len(rows)
        chance_errors(chances)
        first_season = chances["season"] == "2022-23"
        return chances.loc[first_season & (chances["gw"] == 3), OUTCOMES]

    pd.testing.assert_frame_equal(
        chances_in_gameweek_3(rows), chances_in_gameweek_3(changed)
    )


def test_honest_chances_keep_the_order_of_the_rows():
    # Gradient boosting learns slightly differently from the same rows in another order.
    first = pd.concat([PAST.assign(gw=gw) for gw in range(1, 11)])
    rows = pd.concat([first, inputs(THIS, [(1.0, 90)])], ignore_index=True)
    chances = honest_chances(rows, logistic_regression())
    pd.testing.assert_frame_equal(chances[rows.columns], rows)
