"""Play a past season week by week, with one squad, like a real manager.

Run with: uv run fpl-replay
"""

import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import pandas as pd

from fpl_predictor.ahead import predict_ahead
from fpl_predictor.evaluate import TUNING_SEASONS
from fpl_predictor.history import load_history
from fpl_predictor.injuries import load_injuries
from fpl_predictor.lineup import points_scored, results_by_gameweek
from fpl_predictor.optimiser import BUDGET
from fpl_predictor.transfers import (
    EXTRA_COSTS,
    best_transfers,
    next_free_transfers,
    selling_price,
)

# Chosen on the tuning seasons: look 5 gameweeks ahead and never pay for an extra
# transfer (decisions 34 and 35 in docs/DECISIONS.md).
WEEKS = 5
# So many points that an extra transfer is only made if no legal squad is left without it.
NEVER_PAY = 1000


@dataclass(frozen=True)
class Team:
    """What we have at a deadline. All money is in tenths of a million, like `value`."""

    bought_for: dict[int, int]  # each player we own, and what we paid
    bank: int
    free: int


# Before the first deadline we own nobody, and all 15 transfers are free.
NEW_TEAM = Team(bought_for={}, bank=round(BUDGET * 10), free=15)


def replay_season(
    history: pd.DataFrame,
    predictions: pd.DataFrame,
    season: str,
    weeks: int,
    pay_extra: bool = False,
    last: int | None = None,
) -> pd.DataFrame:
    """Play one season, looking `weeks` gameweeks ahead: one row per gameweek.

    `predictions` comes from `predict_ahead`. With `pay_extra`, the
    model may pay 4 points for an extra transfer. `last` stops after that gameweek.

    Every gameweek we first decide, using only what was known at the deadline. Only
    then do we look at the results.
    """
    this_season = history[history["season"] == season]
    results = results_by_gameweek(this_season).set_index("player")
    team = NEW_TEAM
    played = []
    for gw in sorted(this_season["gw"].unique()):
        if last is not None and gw > last:
            break
        known = known_players(history, season, gw)
        expected = known_predictions(predictions, season, gw, weeks)
        squad = decide(team, known, expected, pay_extra)
        after = team_after(team, known, squad)

        bought = sorted(squad.loc[~squad["owned"], "player"])
        extra = max(len(bought) - team.free, 0)
        points = real_points(squad, results[results["gw"] == gw])
        played.append(
            {
                "season": season,
                "gw": gw,
                "points": points - EXTRA_COSTS * extra,
                "extra": extra,
                "free": team.free,
                "bank": after.bank,
                "bought": bought,
                "sold": sorted(set(team.bought_for) - set(squad["player"])),
                "squad": sorted(squad["player"]),
                "captain": squad.loc[squad["captain"], "player"].iloc[0],
            }
        )
        team = after
    return pd.DataFrame(played)


# --- what we know at the deadline ---


def known_players(history: pd.DataFrame, season: str, gw: int) -> pd.DataFrame:
    """Everyone we've seen this season, with their latest price and club.

    Players without a match this week keep the price and club from their last one.
    """
    so_far = history[(history["season"] == season) & (history["gw"] <= gw)]
    latest = so_far.sort_values("gw", kind="stable").drop_duplicates(
        "player", keep="last"
    )
    columns = ["player", "name", "position", "club", "value"]
    return latest[columns].sort_values("player", ignore_index=True)


def known_predictions(
    predictions: pd.DataFrame, season: str, gw: int, weeks: int
) -> pd.DataFrame:
    """The predictions made at this deadline: one row per player, one column per week."""
    made_now = predictions[
        (predictions["season"] == season)
        & (predictions["gw"] == gw)
        & (predictions["ahead"] < weeks)
    ]
    if made_now.empty:
        raise ValueError(f"No predictions for {season}, gameweek {gw}")
    table = made_now.pivot(index="player", columns="ahead", values="predicted")
    return table.add_prefix("week_").rename_axis(columns=None)


# --- deciding ---


def decide(
    team: Team, known: pd.DataFrame, expected: pd.DataFrame, pay_extra: bool
) -> pd.DataFrame:
    """The squad after this week's transfers, with its starting 11 and captain."""
    # Whoever has no match in a gameweek scores nothing then.
    players = known.join(expected, on="player").fillna(dict.fromkeys(expected, 0.0))
    players["owned"] = players["player"].isin(team.bought_for)
    players["price"] = players["value"]
    players["selling_price"] = [
        selling_price(team.bought_for[player], value) if owned else 0
        for player, value, owned in zip(
            players["player"], players["value"], players["owned"], strict=True
        )
    ]
    return best_transfers(
        players,
        list(expected),
        bank=team.bank,
        free=team.free,
        extra_costs=EXTRA_COSTS if pay_extra else NEVER_PAY,
    )


def team_after(team: Team, known: pd.DataFrame, squad: pd.DataFrame) -> Team:
    """The team for the next deadline: pay, get paid, and save free transfers."""
    price = dict(zip(known["player"], known["value"], strict=True))
    in_squad = squad["player"].tolist()
    bought = {player: price[player] for player in in_squad} | {
        player: paid for player, paid in team.bought_for.items() if player in in_squad
    }
    new = [player for player in in_squad if player not in team.bought_for]
    sold = [player for player in team.bought_for if player not in in_squad]
    received = sum(selling_price(team.bought_for[p], price[p]) for p in sold)
    return Team(
        bought_for=bought,
        bank=int(team.bank + received - sum(price[player] for player in new)),
        free=next_free_transfers(team.free, used=len(new)),
    )


# --- after the gameweek ---


def real_points(squad: pd.DataFrame, results: pd.DataFrame) -> int:
    """What the squad really scored. `results` has one row per player, for one week."""
    table = squad.rename(columns={"week_0": "predicted"}).join(
        results[["minutes", "total_points", "played"]], on="player"
    )
    # Whoever had no match didn't play.
    nothing = {"minutes": 0, "total_points": 0, "played": False}
    table = table.fillna(nothing).astype({"played": bool})
    return points_scored(table)


def replay_seasons(
    history: pd.DataFrame, predictions: pd.DataFrame, seasons: Sequence[str], weeks: int
) -> pd.DataFrame:
    """Play several seasons at the same time, each with a new squad."""
    with ProcessPoolExecutor(max_workers=4) as pool:
        played = [
            pool.submit(
                replay_season,
                history[history["season"] == season],
                predictions[predictions["season"] == season],
                season,
                weeks,
            )
            for season in seasons
        ]
        return pd.concat([season.result() for season in played], ignore_index=True)


def main() -> None:
    try:
        history = load_history()
        injuries = load_injuries(history)
    except OSError as error:
        sys.exit(f"No data yet ({error}). Run: uv run fpl-history and fpl-injuries")

    history = history[history["season"] <= TUNING_SEASONS[-1]]
    print("Predicting and playing seven seasons. This takes a few minutes.")
    predictions = predict_ahead(history, injuries, TUNING_SEASONS, WEEKS)
    played = replay_seasons(history, predictions, TUNING_SEASONS, WEEKS)
    played["transfers"] = played["bought"].str.len().where(played["gw"] > 1, 0)

    print(f"Tuning seasons {TUNING_SEASONS[0]} to {TUNING_SEASONS[-1]}")
    print(f"One squad per season, looking {WEEKS} gameweeks ahead, no paid transfers\n")
    totals = played.groupby("season").agg(
        points=("points", "sum"),
        per_gameweek=("points", "mean"),
        transfers=("transfers", "sum"),
        extra=("extra", "sum"),
    )
    print(totals.round(1).to_string())
    print(f"\nAverage: {totals['points'].mean():.0f} points per season")
