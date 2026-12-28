import pandas as pd
import pytest

from fpl_predictor.league import league_position, league_table

LAST, THIS = "2022-23", "2023-24"
A, B, C, D = 1, 2, 3, 4  # clubs


def game(home, away, score, *, season=THIS, gw=1):
    """A match as it is in the clean table: one row per player, here 2 per club."""
    home_goals, away_goals = score
    shared = {"season": season, "gw": gw, "fixture": gw * 1000 + home * 10 + away}
    home_row = {**shared, "club": home, "opponent": away, "home": True,
                "club_goals": home_goals, "opponent_goals": away_goals}  # fmt: skip
    away_row = {**shared, "club": away, "opponent": home, "home": False,
                "club_goals": away_goals, "opponent_goals": home_goals}  # fmt: skip
    return [home_row, home_row, away_row, away_row]


def rows(*games):
    return pd.DataFrame([row for game_rows in games for row in game_rows])


# --- the league table. Filip's part. ---


def test_league_table_of_a_small_league():
    # A beats B 2-0, B beats C 3-1, A and C draw 1-1.
    table = league_table(
        rows(game(A, B, (2, 0)), game(B, C, (3, 1), gw=2), game(C, A, (1, 1), gw=3))
    )
    assert table["matches"].to_dict() == {A: 2, B: 2, C: 2}
    assert table["points"].to_dict() == {A: 4, B: 3, C: 1}
    assert table["goal_difference"].to_dict() == {A: 2, B: 0, C: -2}
    assert table["goals"].to_dict() == {A: 3, B: 3, C: 2}
    assert table["position"].to_dict() == {A: 1, B: 2, C: 3}


def test_two_matches_with_the_same_score_both_count():
    table = league_table(rows(game(A, B, (1, 0)), game(A, B, (1, 0), gw=2)))
    assert table.loc[A, ["matches", "points", "goals"]].tolist() == [2, 6, 2]


def test_both_matches_of_a_double_gameweek_count():
    table = league_table(rows(game(A, B, (1, 0), gw=1), game(C, A, (0, 2), gw=1)))
    assert table.loc[A, ["matches", "points", "goals"]].tolist() == [2, 6, 3]


def test_goal_difference_decides_between_equal_points():
    # B and A both won. B by more, although A scored more goals.
    table = league_table(rows(game(A, C, (4, 3)), game(B, D, (2, 0))))
    assert table["position"].to_dict() == {B: 1, A: 2, C: 3, D: 4}


def test_goals_scored_decide_when_the_goal_difference_is_equal_too():
    table = league_table(rows(game(A, C, (1, 0)), game(B, D, (3, 2))))
    assert table["position"].to_dict() == {B: 1, A: 2, D: 3, C: 4}


# --- which table counts ---


def upcoming(*opponents, labels=None):
    return pd.DataFrame({"season": THIS, "opponent": opponents}, index=labels)


# Last season: A first, B second, C third.
LAST_SEASON = [
    game(A, B, (1, 0), season=LAST),
    game(B, C, (1, 0), season=LAST, gw=2),
    game(A, C, (1, 0), season=LAST, gw=3),
]


def this_season(matches):
    """C wins all of these against B."""
    return [game(C, B, (1, 0), gw=gw) for gw in range(1, matches + 1)]


def test_in_gameweek_1_last_seasons_final_position_counts():
    result = league_position(rows(*LAST_SEASON), upcoming(C, A, B), "opponent")
    assert result.tolist() == [3, 1, 2]


@pytest.mark.parametrize(("matches", "expected"), [(4, 3), (5, 1)])
def test_this_seasons_table_counts_after_5_matches(matches, expected):
    past = rows(*LAST_SEASON, *this_season(matches))
    assert league_position(past, upcoming(C), "opponent").tolist() == [expected]


def test_a_promoted_club_starts_at_19():
    # D was in the league two seasons ago, but not last season.
    older = game(D, A, (5, 0), season="2021-22")
    result = league_position(rows(older, *LAST_SEASON), upcoming(D), "opponent")
    assert result.tolist() == [19]


def test_league_position_keeps_the_row_labels():
    labelled = upcoming(B, A, labels=[50, 40])
    result = league_position(rows(*LAST_SEASON), labelled, "opponent")
    assert result.to_dict() == {50: 2, 40: 1}


def test_the_position_of_the_players_own_club():
    match_of_b_against_a = upcoming(A).assign(club=B)
    result = league_position(rows(*LAST_SEASON), match_of_b_against_a, "club")
    assert result.tolist() == [2]
