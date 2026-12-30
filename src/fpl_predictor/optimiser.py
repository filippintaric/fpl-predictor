"""Choose the best squad that FPL's rules allow."""

import pandas as pd
import pulp

SQUAD = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}
MOST_PER_CLUB = 3
BUDGET = 100.0  # million pounds

STARTERS = 11
LINEUP = {"GK": (1, 1), "DEF": (3, 5), "MID": (2, 5), "FWD": (1, 3)}  # fewest, most
BENCH = 0.1  # how much a bench player's points count: they rarely come in


def add_squad_rules(problem: pulp.LpProblem, players: pd.DataFrame) -> None:
    """Tell the solver which squads are legal.

    `players` has one row per player, with position, club, price (in million pounds) and
    chosen: the solver's yes or no, which counts as 1 or 0. Add a rule like this:

        problem += players["chosen"].sum() == 15

    The rules:
    - as many players per position as in SQUAD, which also makes it 15 in total
    - at most MOST_PER_CLUB players from any club
    - all prices together at most BUDGET
    """
    for position, number in SQUAD.items():
        in_position = players[players['position'] == position]
        problem += in_position['chosen'].sum() == number

    for club in players['club'].unique():
        in_club = players[players['club'] == club]
        problem += in_club['chosen'].sum() <= MOST_PER_CLUB

    problem += (players['price'] * players['chosen']).sum() <= BUDGET


def add_lineup_rules(problem: pulp.LpProblem, players: pd.DataFrame) -> None:
    """Tell the solver which starting 11 and captain are legal.

    `players` is the same table as above, with two more yes/no columns: starts and
    captain. The rules:
    - STARTERS players start
    - per position, at least the first and at most the second number in LINEUP
    - one captain
    - for every player: they can only start if they're chosen
    - for every player: they can only be captain if they start
    """
    problem += players['starts'].sum() == STARTERS
    problem += players['captain'].sum() == 1

    for position, (fewest, most) in LINEUP.items():
        in_position = players[players['position'] == position]
        problem += in_position["starts"].sum() >= fewest
        problem += in_position["starts"].sum() <= most

    for _, player in players.iterrows():
        problem += player['starts'] <= player['chosen']
        problem += player['captain'] <= player['starts']


def best_squad(players: pd.DataFrame, bench: float = BENCH) -> pd.DataFrame:
    """The legal squad with the most predicted points.

    Starters count once, the captain twice and the bench only a little (`bench`).

    `players` has one row per player: player, position, club, price and predicted. The
    result has the 15 chosen rows, with two more columns: starts and captain.
    """
    problem = pulp.LpProblem("squad", pulp.LpMaximize)

    def yes_or_no(question: str) -> list[pulp.LpVariable]:
        """One open question per player, for the solver to answer."""
        return [
            problem.add_variable(f"{question}_{row}", cat=pulp.LpBinary)
            for row in range(len(players))
        ]

    questions = {name: yes_or_no(name) for name in ["chosen", "starts", "captain"]}
    table = players.assign(**questions)

    on_the_bench = table["chosen"] - table["starts"]
    times = table["starts"] + table["captain"] + bench * on_the_bench
    problem += (table["predicted"] * times).sum()
    add_squad_rules(problem, table)
    add_lineup_rules(problem, table)

    result = problem.solve(pulp.HiGHS(msg=False))
    if result.status != pulp.LpSolveStatus.Optimal:
        raise ValueError(f"No legal squad found (solver says: {result.status.name})")

    answers = {
        name: [answer.value() > 0.5 for answer in asked]
        for name, asked in questions.items()
    }
    squad = players.assign(starts=answers["starts"], captain=answers["captain"])
    return squad[answers["chosen"]]
