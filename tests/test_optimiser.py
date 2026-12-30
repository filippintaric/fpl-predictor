import pandas as pd
import pulp
import pytest

from fpl_predictor.optimiser import add_lineup_rules, best_squad

POSITIONS = ["GK", "DEF", "MID", "FWD"]


def market(*special, price=5.0, predicted=1.0):
    """Players to choose from: 8 ordinary ones per position, plus the special ones.

    The ordinary players all have the same price and prediction, and each has their own
    club. A special player is (position, club, price, predicted points).
    """
    ordinary = [(position, None, price, predicted) for position in POSITIONS * 8]
    rows = [
        {"player": number, "position": position, "club": club or 1000 + number,
         "price": cost, "predicted": predicted}
        for number, (position, club, cost, predicted) in enumerate([*special, *ordinary])
    ]  # fmt: skip
    return pd.DataFrame(rows)


# --- the squad rules. Filip's part. ---


def test_squad_has_15_players_with_the_right_number_per_position():
    # Midfielders are the best and goalkeepers the worst, but the numbers are fixed.
    players = market(*[("MID", None, 5.0, 9.0)] * 8, *[("GK", None, 5.0, -1.0)] * 3)
    squad = best_squad(players)
    assert squad["position"].value_counts().to_dict() == {
        "GK": 2, "DEF": 5, "MID": 5, "FWD": 3,
    }  # fmt: skip


def test_at_most_three_players_from_one_club():
    stars = [("DEF", 7, 5.0, 9.0)] * 3 + [("MID", 7, 5.0, 9.0)] * 3
    squad = best_squad(market(*stars))
    assert (squad["club"] == 7).sum() == 3


def test_the_club_limit_holds_for_every_club():
    stars = [("DEF", 7, 5.0, 9.0)] * 4 + [("MID", 8, 5.0, 9.0)] * 4
    squad = best_squad(market(*stars))
    assert (squad["club"] == 7).sum() == 3
    assert (squad["club"] == 8).sum() == 3


def test_a_squad_may_cost_exactly_100():
    # 14 ordinary players for 5.0 leave exactly 30.0 for the star.
    squad = best_squad(market(("FWD", None, 30.0, 9.0)))
    assert squad["price"].sum() == 100.0


def test_a_squad_may_not_cost_more_than_100():
    squad = best_squad(market(("FWD", None, 30.1, 9.0)))
    assert 30.1 not in squad["price"].tolist()


def test_a_squad_may_cost_less_than_100():
    assert best_squad(market(price=4.0))["price"].sum() == 60.0


# --- the starting 11 and the captain. Filip's part. ---


def starters_per_position(squad):
    return squad[squad["starts"]]["position"].value_counts().to_dict()


def test_eleven_players_start():
    assert best_squad(market())["starts"].sum() == 11


def test_eleven_start_with_a_captain_even_if_all_predictions_are_negative():
    squad = best_squad(market(predicted=-1.0))
    assert squad["starts"].sum() == 11
    assert squad["captain"].sum() == 1


def test_only_one_goalkeeper_starts():
    squad = best_squad(market(*[("GK", None, 5.0, 9.0)] * 2))
    assert starters_per_position(squad)["GK"] == 1


def test_at_least_three_defenders_start():
    # The five midfielders and three forwards are all better than any defender.
    stars = [("MID", None, 5.0, 9.0)] * 5 + [("FWD", None, 5.0, 9.0)] * 3
    assert starters_per_position(best_squad(market(*stars)))["DEF"] == 3


def test_at_least_one_forward_starts():
    # A goalkeeper, five defenders and five midfielders are better than any forward.
    stars = [(position, None, 5.0, 9.0) for position in ["GK"] + ["DEF", "MID"] * 5]
    assert starters_per_position(best_squad(market(*stars)))["FWD"] == 1


def test_only_players_in_the_squad_start():
    # The star is far too expensive. If he could start anyway, the squad would only
    # have 10 starters.
    squad = best_squad(market(("FWD", None, 90.0, 9.0)))
    assert 0 not in squad["player"].tolist()
    assert squad["starts"].sum() == 11


def test_there_is_one_captain():
    assert best_squad(market())["captain"].sum() == 1


def test_only_a_player_in_the_squad_is_captain():
    squad = best_squad(market(("FWD", None, 90.0, 9.0), ("MID", None, 5.0, 4.0)))
    assert squad[squad["captain"]]["player"].tolist() == [1]


def test_only_a_starter_is_captain():
    # Ask the solver directly for a captain on the bench. The rules must forbid it.
    problem = pulp.LpProblem("captain", pulp.LpMaximize)
    players = market()
    for column in ["chosen", "starts", "captain"]:
        players[column] = [
            problem.add_variable(f"{column}_{row}", cat=pulp.LpBinary)
            for row in range(len(players))
        ]
    add_lineup_rules(problem, players)
    problem += players["captain"].iloc[0] - players["starts"].iloc[0]
    problem.solve(pulp.HiGHS(msg=False))
    assert problem.objective.value() == 0


# --- choosing the best squad ---


def test_the_captains_points_count_twice():
    # Money for one star with 10 points, or for two with 6 points each.
    # With a captain: 10 + 10 + 1 = 21, against 6 + 6 + 6 = 18.
    one, two = ("MID", None, 30.0, 10.0), ("MID", None, 17.5, 6.0)
    squad = best_squad(market(one, two, two))
    assert squad[squad["captain"]]["player"].tolist() == [0]


def test_the_starting_11_matters_more_than_the_bench():
    # Money for a great second goalkeeper, or for a slightly better midfielder.
    first, second = ("GK", None, 5.0, 9.0), ("GK", None, 30.0, 8.0)
    squad = best_squad(market(first, second, ("MID", None, 30.0, 3.0)))
    assert {0, 2} <= set(squad["player"])


def test_the_bench_counts_a_little():
    # Money for a second goalkeeper with 34 more points, or a midfielder with 2 more.
    # On the bench, those 34 points count as 3.4.
    first, second = ("GK", None, 5.0, 40.0), ("GK", None, 30.0, 35.0)
    players = market(first, second, ("MID", None, 30.0, 3.0))
    assert 1 in best_squad(players)["player"].tolist()
    assert 1 not in best_squad(players, bench=0)["player"].tolist()


def test_how_much_the_bench_counts_can_change():
    # Money for a second goalkeeper with 7 more points, or a midfielder with 2 more.
    first, second = ("GK", None, 5.0, 9.0), ("GK", None, 30.0, 8.0)
    players = market(first, second, ("MID", None, 30.0, 3.0))
    assert 1 not in best_squad(players, bench=0.2)["player"].tolist()  # 1.4 against 2
    assert 1 in best_squad(players, bench=0.4)["player"].tolist()  # 2.8 against 2


def test_best_squad_takes_the_highest_predictions_it_may():
    stars = market(("GK", None, 5.0, 4.0), ("DEF", None, 5.0, 6.0))
    assert {0, 1} <= set(best_squad(stars)["player"])


def test_best_squad_spends_where_it_gains_most():
    # There's money for one star only: 14 x 5.0 + 30.0 = 100.0.
    stars = market(("FWD", None, 30.0, 8.0), ("MID", None, 30.0, 9.0))
    squad = best_squad(stars)["player"].tolist()
    assert 1 in squad and 0 not in squad


def test_best_squad_says_when_no_legal_squad_exists():
    with pytest.raises(ValueError, match="No legal squad"):
        best_squad(market(price=7.0))  # 15 x 7.0 = 105.0


def test_best_squad_returns_the_players_as_they_were():
    players = market()
    before = players.copy()
    squad = best_squad(players)
    pd.testing.assert_frame_equal(players, before)
    assert squad.columns.tolist() == [*players.columns, "starts", "captain"]
    pd.testing.assert_frame_equal(squad[players.columns], players.loc[squad.index])


def test_best_squad_works_when_row_labels_repeat():
    players = market(("FWD", None, 5.0, 9.0))
    players.index = [0] * len(players)
    squad = best_squad(players)
    assert len(squad) == 15 and 0 in squad["player"].tolist()
