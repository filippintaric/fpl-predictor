import pandas as pd
import pytest

from fpl_predictor.optimiser import SQUAD, best_squad
from fpl_predictor.transfers import best_transfers, next_free_transfers, selling_price

CAPTAIN = 100  # already in the squad, and by far the best


def market(*special, price=5.0, sells_for=5.0):
    """15 owned players with 1 predicted point, 32 others with 0.9, and special ones.

    A special player is (position, price, predicted) and not owned. They're numbered
    from 0. `predicted` can be a list, with one number per gameweek ahead.
    """
    owned = [position for position, number in SQUAD.items() for _ in range(number)]
    others = list(SQUAD) * 8
    rows = [
        {"player": number, "position": position, "owned": False, "price": cost,
         "selling_price": 0.0, "predicted": predicted}
        for number, (position, cost, predicted) in enumerate(special)
    ] + [
        {"player": CAPTAIN + number, "position": position, "owned": number < 15,
         "price": price if number < 15 else 5.0,
         "selling_price": sells_for if number < 15 else 0.0,
         "predicted": 1.0 if number < 15 else 0.9}
        for number, position in enumerate([*owned, *others])
    ]  # fmt: skip
    table = pd.DataFrame(rows)
    table["club"] = table["player"]
    table.loc[table["player"] == CAPTAIN, "predicted"] = 20.0
    weeks = max((len(p) for *_, p in special if isinstance(p, list)), default=1)
    predicted = table.pop("predicted")
    for week in range(weeks):
        table[f"week_{week}"] = [
            float(p[week]) if isinstance(p, list) else p for p in predicted
        ]
    return table


def bought(players, bank=0.0, free=1):
    """The numbers of the players we buy."""
    weeks = [column for column in players if column.startswith("week_")]
    squad = best_transfers(players, weeks, bank=bank, free=free)
    assert squad["position"].value_counts().to_dict() == SQUAD
    return sorted(squad.loc[~squad["owned"], "player"])


# --- how many transfers. Filip's part. ---


def test_no_transfer_if_nobody_is_better():
    assert bought(market()) == []


def test_a_free_transfer_is_used_for_a_better_player():
    assert bought(market(("MID", 5.0, 3.0))) == [0]


def test_an_extra_transfer_must_be_worth_4_points():
    # The first one is free. The second gains 3.9 or 4.1 points and costs 4.
    first = ("MID", 5.0, 9.0)
    assert bought(market(first, ("DEF", 5.0, 4.9))) == [0]
    assert bought(market(first, ("DEF", 5.0, 5.1))) == [0, 1]


def test_with_two_free_transfers_the_second_costs_nothing():
    players = market(("MID", 5.0, 3.0), ("DEF", 5.0, 3.0))
    assert len(bought(players, free=1)) == 1
    assert bought(players, free=2) == [0, 1]


def test_every_extra_transfer_costs_4_points():
    # Three players who gain 3 points each. Together that's 9, but two of them cost 8.
    players = market(*[(position, 5.0, 4.0) for position in ["DEF", "MID", "FWD"]])
    assert len(bought(players, free=1)) == 1


def test_free_transfers_may_stay_unused():
    assert bought(market(("MID", 5.0, 3.0)), free=5) == [0]


def test_even_the_highest_cost_is_paid_if_the_rules_leave_no_other_way():
    # Two clubs suddenly have 4 of our players each, so two have to go.
    players = market()
    owned = players.index[players["owned"]]
    players.loc[owned[1:5], "club"] = 50
    players.loc[owned[5:9], "club"] = 51
    squad = best_transfers(players, ["week_0"], bank=0.0, free=1, extra_costs=1000)
    assert (~squad["owned"]).sum() == 2


# --- money. Filip's part. ---


def test_a_sold_player_pays_for_the_new_one():
    assert bought(market(("MID", 5.0, 9.0)), bank=0.0) == [0]
    assert bought(market(("MID", 5.1, 9.0)), bank=0.0) == []


def test_money_in_the_bank_can_be_spent():
    assert bought(market(("MID", 6.5, 9.0)), bank=1.5) == [0]
    assert bought(market(("MID", 6.6, 9.0)), bank=1.5) == []


def test_we_get_the_selling_price_not_the_price():
    # Our players cost 6.0 by now, but we only get 5.5 for them.
    players = market(("MID", 5.6, 3.0), price=6.0, sells_for=5.5)
    assert bought(players) == []
    players = market(("MID", 5.5, 3.0), price=6.0, sells_for=5.5)
    assert bought(players) == [0]


def test_a_squad_may_become_worth_more_than_100():
    # Our 15 players cost 8.0 each by now: 120.0 together.
    players = market(("MID", 7.0, 9.0), price=8.0, sells_for=7.0)
    assert bought(players) == [0]


def test_a_cheap_player_can_pay_for_an_expensive_one():
    # The star costs 2.0 more than we get for one player. The cheap one frees 2.0.
    players = market(("MID", 7.0, 9.0), ("DEF", 3.0, 0.8))
    assert bought(players, free=1) == [0, 1]  # gains 8 points for 4


# --- looking ahead ---


def test_later_gameweeks_count_too():
    # A is better this week, B over three weeks: 5 against 7 points.
    a, b = ("MID", 5.0, [3, 1, 1]), ("MID", 5.0, [2, 2.5, 2.5])
    assert bought(market(a, b)) == [1]


def test_only_the_next_gameweek_decides_without_looking_ahead():
    players = market(("MID", 5.0, [3, 1, 1]), ("MID", 5.0, [2, 2.5, 2.5]))
    squad = best_transfers(players, ["week_0"], bank=0.0, free=1)
    assert squad.loc[~squad["owned"], "player"].tolist() == [0]


def test_each_gameweek_has_its_own_starting_11():
    # The new goalkeeper is better in the second week only. He can start then, while our
    # own goalkeeper starts now.
    players = market(("GK", 5.0, [0, 60]))
    squad = best_transfers(players, ["week_0", "week_1"], bank=0.0, free=1)
    now = squad.set_index("player")
    assert now.loc[CAPTAIN, "starts"] and now.loc[CAPTAIN, "captain"]
    assert not now.loc[0, "starts"]


def test_a_first_squad_is_the_same_as_the_best_squad():
    # Nobody is owned yet, and all 15 transfers are free.
    players = market(("MID", 12.0, 9.0), ("FWD", 30.0, 12.0), ("DEF", 9.0, 5.0))
    players["owned"] = False
    first = best_transfers(players, ["week_0"], bank=100.0, free=15)
    best = best_squad(players.rename(columns={"week_0": "predicted"}))

    def points(squad, column):
        return (squad[column] * (squad["starts"] * 1 + squad["captain"])).sum()

    assert points(first, "week_0") == points(best, "predicted")


def test_says_when_the_squad_cannot_be_kept_legal():
    players = market()
    players["club"] = 7  # everyone plays for the same club
    with pytest.raises(ValueError, match="No legal squad"):
        best_transfers(players, ["week_0"], bank=0.0, free=1)


# --- selling prices and free transfers ---


def test_selling_price_keeps_half_of_a_rise_rounded_down():
    # FPL's own example: bought for 7.5, now 7.8, sold for 7.6. In tenths, like `value`.
    assert selling_price(bought_for=75, now=78) == 76
    assert selling_price(bought_for=75, now=76) == 75
    assert selling_price(bought_for=75, now=79) == 77


def test_selling_price_after_a_fall_is_the_price_now():
    assert selling_price(bought_for=75, now=72) == 72
    assert selling_price(bought_for=75, now=75) == 75


def test_one_more_free_transfer_every_week():
    assert next_free_transfers(free=1, used=1) == 1
    assert next_free_transfers(free=1, used=0) == 2
    assert next_free_transfers(free=3, used=1) == 3


def test_at_most_five_free_transfers():
    assert next_free_transfers(free=5, used=0) == 5
    assert next_free_transfers(free=4, used=0) == 5


def test_extra_transfers_do_not_leave_a_debt():
    assert next_free_transfers(free=1, used=4) == 1
