import pandas as pd

from fpl_predictor.features import defensive_rate

NEW, OLD = "2025-26", "2024-25"


def match(player, points, *, season=NEW, position="DEF", minutes=90):
    return {"season": season, "player": player, "position": position,
            "minutes": minutes, "defensive_points": points}  # fmt: skip


def rate(*past, player=1, position="DEF", season=NEW):
    upcoming = pd.DataFrame(
        {"season": [season], "player": [player], "position": [position]}, index=[7]
    )
    columns = ["season", "player", "position", "minutes", "defensive_points"]
    result = defensive_rate(pd.DataFrame(list(past), columns=columns), upcoming)
    assert result.index.tolist() == [7]
    return round(result.iloc[0], 4)


def test_average_over_the_last_10_matches():
    assert rate(*[match(1, 0)] * 5, *[match(1, 2)] * 4, *[match(1, 0)] * 6) == 0.8


def test_matches_under_60_minutes_do_not_count():
    assert rate(*[match(1, 2)] * 10, *[match(1, 0, minutes=30)] * 10) == 2


def test_missing_matches_count_as_the_position_average():
    # Player 1 has 2 points from 1 match. All defenders together: 2 from 4 matches.
    others = [match(2, 0), match(3, 0), match(4, 0)]
    midfielder = match(5, 2, position="MID")
    assert rate(match(1, 2), *others, midfielder) == round((2 + 9 * 0.5) / 10, 4)


def test_nothing_is_known_before_the_rule_began():
    # These players were not recorded in 2024-25. That is not the same as 0 points, but
    # we know nothing, so nothing is added.
    assert rate(*[match(1, 0, season=OLD)] * 10) == 0


def test_old_seasons_do_not_pull_the_average_down():
    assert rate(*[match(1, 0, season=OLD)] * 10, *[match(1, 2)] * 3) == 2


def test_a_position_nobody_played_yet_gets_nothing():
    assert rate(match(1, 2), player=9, position="GK") == 0


def test_last_season_counts_in_the_season_after():
    assert rate(*[match(1, 2)] * 10, season="2026-27") == 2
