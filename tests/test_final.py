import pandas as pd
import pytest

from fpl_predictor.final import compare_errors, compare_points, in_words, refuse_second

WEEKS = pd.MultiIndex.from_product([["2024-25"], range(1, 39)], names=["season", "gw"])


def points(value):
    return pd.Series(value, index=WEEKS, dtype=float)


def predictions(miss):
    """Two players a week who both score 2 points, predicted `miss` too high."""
    return pd.DataFrame(
        {"season": "2024-25", "gw": gw, "player": player, "predicted": 2.0 + miss,
         "actual": 2}
        for gw in range(1, 39)
        for player in (1, 2)
    )  # fmt: skip


# --- the three targets ---


def test_smaller_errors_meet_the_target():
    line = compare_errors(predictions(1.0), predictions(1.5)).loc["2024-25"]
    assert (line["ours"], line["theirs"]) == (1.0, 1.5)
    assert line["better"] and line["share"] == 1.0


def test_larger_errors_do_not():
    line = compare_errors(predictions(1.5), predictions(1.0)).loc["2024-25"]
    assert not line["better"] and line["share"] == 0.0


def test_more_points_meet_the_target():
    line = compare_points(points(60), points(55)).loc["2024-25"]
    assert (line["ours"], line["theirs"]) == (60 * 38, 55 * 38)
    assert line["better"] and line["share"] == 1.0


def test_only_gameweeks_that_both_have_are_compared():
    # FPL cancelled gameweek 7 of 2022-23, but its feed still lists it.
    line = compare_points(points(60).drop(("2024-25", 7)), points(55)).loc["2024-25"]
    assert (line["ours"], line["theirs"]) == (60 * 37, 55 * 37)


def test_every_season_is_judged_apart():
    other = points(50).rename(index={"2024-25": "2025-26"}, level="season")
    lines = compare_points(pd.concat([points(60), other]), pd.concat(
        [points(55), other + 5]))  # fmt: skip
    assert lines["better"].to_dict() == {"2024-25": True, "2025-26": False}


# --- the words, agreed beforehand ---


@pytest.mark.parametrize(
    ("better", "share", "words"),
    [
        (True, 0.95, "clearly better"),
        (True, 0.94, "better, but could be luck"),
        (False, 0.40, "not better"),
    ],
)
def test_what_we_say(better, share, words):
    assert in_words(better, share) == words


def test_the_final_test_runs_only_once(tmp_path):
    result = tmp_path / "final_test.csv"
    refuse_second(result)  # nothing there yet: fine
    result.write_text("season,gw\n")
    with pytest.raises(SystemExit, match="already"):
        refuse_second(result)
