import pandas as pd
import pytest
from helpers import match, table

from fpl_predictor.evaluate import errors, evaluate


def one_step(past_rows, upcoming_rows):
    """A stand-in split, so these tests don't depend on walk_forward."""
    return lambda history, seasons: [(table(*past_rows), table(*upcoming_rows))]


def test_adds_up_both_matches_of_a_double_gameweek():
    split = one_step(
        [match("2023-24", 1, points=4)],
        [match("2023-24", 2, 5, day=14), match("2023-24", 2, 1, day=17, minutes=0)],
    )
    result = evaluate(None, lambda past, new: new["gw"] * 0 + 2.5, [], split).iloc[0]
    assert (result["predicted"], result["actual"], result["minutes"]) == (5.0, 6, 90)


def test_the_prediction_function_never_sees_the_results():
    seen = []

    def predict(past, upcoming):
        seen.extend(upcoming.columns)
        return pd.Series(0.0, index=upcoming.index)

    new = match("2023-24", 2, 5) | {"value": 55}
    evaluate(None, predict, [], one_step([match("2023-24", 1, 4)], [new]))
    assert {"position", "value"} <= set(seen)
    assert not {"total_points", "minutes"} & set(seen)


def test_a_missing_prediction_is_an_error_not_a_zero():
    split = one_step([match("2023-24", 1, 4)], [match("2023-24", 2, 5)])
    with pytest.raises(ValueError, match="without a prediction"):
        evaluate(
            None, lambda past, new: pd.Series(float("nan"), index=new.index), [], split
        )


def test_errors_for_everyone_and_for_those_who_played():
    results = pd.DataFrame(
        {"predicted": [1.0, 5.0, 0.0, 0.0], "actual": [4, 1, 0, 0],
         "minutes": [90, 60, 0, 0]}
    )  # fmt: skip
    table_ = errors(results)
    # Misses: 3, 4, 0, 0.
    assert table_.loc["all players", "MAE"] == pytest.approx(7 / 4)
    assert table_.loc["all players", "RMSE"] == pytest.approx((25 / 4) ** 0.5)
    assert table_.loc["those who played", "MAE"] == pytest.approx(7 / 2)
    assert table_.loc["those who played", "RMSE"] == pytest.approx((25 / 2) ** 0.5)
