import pytest
from helpers import match, table

from fpl_predictor.baseline import (
    last_5_average,
    last_10_average,
    position_average,
    season_average,
)

THIS, LAST, OLD = "2023-24", "2022-23", "2021-22"


def upcoming(*players, position="MID", gw=30):
    rows = table(*[match(THIS, gw, None, player=p, position=position) for p in players])
    return rows.drop(columns=["total_points", "minutes"])


def season_of(points, season=THIS, **options):
    return [match(season, gw, p, **options) for gw, p in enumerate(points, start=1)]


# --- the average for the position ---


def test_position_average_uses_only_the_same_position():
    past = table(*season_of([2, 4]), *season_of([9], player=2, position="FWD"))
    assert position_average(past, upcoming(7)).tolist() == [3.0]


def test_position_average_ignores_seasons_before_the_last_one():
    past = table(*season_of([100], OLD), *season_of([2], LAST), *season_of([4]))
    assert position_average(past, upcoming(7)).tolist() == [3.0]


# --- the simplest baseline: season average ---


def test_season_average_uses_only_this_season():
    past = table(*season_of([9, 9], LAST), *season_of([1, 2, 6]))
    assert season_average(past, upcoming(1)).tolist() == [3.0]


def test_season_average_of_a_new_player_is_the_position_average():
    past = table(*season_of([1, 5], player=2))
    assert season_average(past, upcoming(1)).tolist() == [3.0]


# --- last 5 matches ---


def test_last_5_averages_the_five_most_recent_matches():
    past = table(*season_of([100, 1, 2, 3, 4, 5]))
    assert last_5_average(past, upcoming(1)).tolist() == [3.0]


def test_last_5_counts_a_missed_match_as_zero():
    # Played gameweeks 1, 2 and 6 and missed 3 to 5. Gameweek 1 is too long ago.
    past = table(
        match(THIS, 1, 50),
        match(THIS, 2, 10),
        *[match(THIS, gw, 0, minutes=0) for gw in (3, 4, 5)],
        match(THIS, 6, 5),
    )
    assert last_5_average(past, upcoming(1)).tolist() == [3.0]


def test_last_5_fills_missing_matches_with_the_position_average():
    # One match with 12 points. Midfielders average (12 + 5 x 0) / 6 = 2.
    past = table(*season_of([12]), *season_of([0] * 5, player=2))
    assert last_5_average(past, upcoming(1)).tolist() == [(12 + 4 * 2) / 5]


def test_last_5_of_a_player_without_matches_is_the_position_average():
    past = table(*season_of([1, 2, 3, 4, 5], player=2))
    assert last_5_average(past, upcoming(1)).tolist() == [3.0]


def test_last_5_reaches_back_into_last_season():
    past = table(*season_of([100, 1, 2, 3], LAST), *season_of([4, 5]))
    assert last_5_average(past, upcoming(1)).tolist() == [3.0]


def test_last_5_ignores_matches_from_two_seasons_ago():
    # Player 1 was away last season, so only the position average (3) is left.
    past = table(
        *season_of([100] * 5, OLD), *season_of([3, 3, 3, 3, 3], LAST, player=2)
    )
    assert last_5_average(past, upcoming(1)).tolist() == [3.0]


def test_last_5_gives_each_player_their_own_prediction():
    past = table(*season_of([1] * 5), *season_of([7] * 5, player=2))
    rows = upcoming(2, 1)
    rows.index = [50, 40]  # the answer must keep the rows' own labels
    predicted = last_5_average(past, rows)
    assert predicted.loc[rows.index[rows["player"] == 1]].tolist() == [1.0]
    assert predicted.loc[rows.index[rows["player"] == 2]].tolist() == [7.0]


def test_last_5_predicts_both_matches_of_a_double_gameweek():
    past = table(*season_of([1, 2, 3, 4, 5]))
    assert last_5_average(past, upcoming(1, 1)).tolist() == pytest.approx([3.0, 3.0])


# --- the score to beat: last 10 matches ---


def test_last_10_averages_the_ten_most_recent_matches():
    past = table(*season_of([100, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]))
    assert last_10_average(past, upcoming(1)).tolist() == [5.5]


def test_last_10_fills_missing_matches_up_to_ten():
    # One match with 12 points. Midfielders average (12 + 5 x 0) / 6 = 2.
    past = table(*season_of([12]), *season_of([0] * 5, player=2))
    assert last_10_average(past, upcoming(1)).tolist() == [(12 + 9 * 2) / 10]
