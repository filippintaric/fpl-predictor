"""Work out what a squad really scored, with FPL's automatic substitutions."""

from collections import Counter

import pandas as pd

from fpl_predictor.optimiser import LINEUP


def results_by_gameweek(history: pd.DataFrame) -> pd.DataFrame:
    """What every player really did: one row per player per gameweek.

    `played` follows FPL's rule: minutes on the pitch, or a card.
    """
    results = history.groupby(["season", "gw", "player"], as_index=False)[
        ["minutes", "total_points", "yellow_cards", "red_cards"]
    ].sum()
    card = results["yellow_cards"] + results["red_cards"] > 0
    results["played"] = (results["minutes"] > 0) | card
    return results.drop(columns=["yellow_cards", "red_cards"])


def times_counted(squad: pd.DataFrame) -> pd.Series:
    """How many times each player's points count: 0, 1, or 2 for the captain.

    `squad` has 15 rows, as `best_squad` returns them, plus minutes and played. The
    substitutes come in by their prediction, best first. The vice-captain is the
    starter with the best prediction after the captain.
    """
    players = squad.reset_index(drop=True).sort_values(
        "predicted", ascending=False, kind="stable"
    )
    starters = players[players["starts"]]
    bench = players[~players["starts"]]

    team = starters.index.tolist()
    missing = starters.index[~starters["played"]].tolist()
    for substitute in bench.index[bench["played"]]:
        for starter in missing:
            changed = [substitute if row == starter else row for row in team]
            if _is_legal(players.loc[changed, "position"]):
                team = changed
                missing.remove(starter)
                break

    times = pd.Series(0, index=range(len(squad)))
    times[team] = 1
    times[missing] = 0  # nobody could replace them

    captain = starters.index[starters["captain"]][0]
    vice_captain = starters.index[~starters["captain"]][0]
    for leader in [captain, vice_captain]:
        if players.loc[leader, "minutes"] > 0:
            times[leader] = 2
            break
    return times.set_axis(squad.index)


def points_scored(squad: pd.DataFrame) -> int:
    """The points FPL would have given this squad. Also needs total_points."""
    return int((times_counted(squad) * squad["total_points"]).sum())


def _is_legal(positions: pd.Series) -> bool:
    """Whether these 11 positions are an allowed formation."""
    number = Counter(positions)
    return all(
        fewest <= number[position] <= most
        for position, (fewest, most) in LINEUP.items()
    )
