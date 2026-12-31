"""Change a squad with transfers, as FPL's rules allow."""

from collections.abc import Sequence

import pandas as pd
import pulp

from fpl_predictor.optimiser import (
    BENCH,
    add_lineup_rules,
    add_squad_rules,
    answers,
    predicted_points,
    solve,
    yes_or_no,
)

EXTRA_COSTS = 4  # points for each transfer above the free ones
MOST_FREE = 5


def add_transfer_rules(
    problem: pulp.LpProblem,
    players: pd.DataFrame,
    bank: float,
    free: int,
    extra: pulp.LpVariable,
) -> None:
    """Tell the solver what transfers cost.

    `players` has one row per player, with owned (True if they're in our squad now),
    price, selling_price (0 if we don't own them) and chosen (yes/no: are they in the new
    squad?). So we buy who is chosen but not owned, and sell who is owned but not chosen.

    `bank` is our money, and `free` the number of free transfers. `extra` is a number
    the solver chooses, at least 0. Each one costs EXTRA_COSTS points, so the solver
    keeps it as low as the rules allow.

    The rules:
    - money: the bought players cost at most the bank plus what the sold ones bring in
    - extra is at least the number of bought players minus the free transfers
    """
    new = players[~players['owned']]
    old = players[players['owned']]

    spent = (new['price'] * new['chosen']).sum()
    received = (old['selling_price'] * (1 - old['chosen'])).sum()

    problem += spent <= received + bank
    problem += extra >= new["chosen"].sum() - free


def best_transfers(
    players: pd.DataFrame,
    weeks: Sequence[str],
    bank: float,
    free: int,
    bench: float = BENCH,
    extra_costs: float = EXTRA_COSTS,
) -> pd.DataFrame:
    """The squad after the best transfers for the next few gameweeks.

    `players` has one row per player: player, position, club, price, selling_price, owned
    and the predicted points for each gameweek. `weeks` names those columns, the next
    gameweek first. Every gameweek has its own starting 11 and captain, all from the
    same 15 players. Prices and `bank` need the same unit.
    With higher `extra_costs` than FPL's, the solver is more careful with extra transfers.

    The result has 15 rows, with two more columns for the next gameweek: starts and
    captain. The new players are the ones that aren't owned.
    """
    problem = pulp.LpProblem("transfers", pulp.LpMaximize)
    chosen = yes_or_no(problem, "chosen", len(players))
    extra = problem.add_variable("extra", lowBound=0, cat=pulp.LpInteger)
    table = players.assign(chosen=chosen)
    lineups = {
        week: {
            name: yes_or_no(problem, f"{name}_{week}", len(players))
            for name in ["starts", "captain"]
        }
        for week in weeks
    }
    tables = [table.assign(predicted=table[w], **lineups[w]) for w in weeks]

    problem += (
        sum(predicted_points(one_week, bench) for one_week in tables)
        - extra_costs * extra
    )
    add_squad_rules(problem, table)
    add_transfer_rules(problem, table, bank, free, extra)
    for one_week in tables:
        add_lineup_rules(problem, one_week)
    solve(problem)

    now = lineups[weeks[0]]
    squad = players.assign(
        starts=answers(now["starts"]), captain=answers(now["captain"])
    )
    return squad[answers(chosen)]


def selling_price(bought_for: int, now: int) -> int:
    """What we get for a player, in tenths of a million.

    We keep only half of a rise, rounded down. A fall counts in full.
    """
    return bought_for + (now - bought_for) // 2 if now > bought_for else now


def next_free_transfers(free: int, used: int) -> int:
    """The free transfers for the next gameweek: what's left, plus one, at most five."""
    return min(max(free - used, 0) + 1, MOST_FREE)
