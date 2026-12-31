"""What the models get to see about each player before a deadline.

As in baseline.py, `past` holds every row known before the deadline and `upcoming` the
rows to predict, without their results. Every function returns one row per row of
`upcoming`, with the same labels.
"""

from collections.abc import Callable, Sequence

import pandas as pd

from fpl_predictor.baseline import last_n_average
from fpl_predictor.evaluate import (
    KNOWN_BEFORE_DEADLINE,
    walk_forward,
    with_last_season,
)
from fpl_predictor.league import league_position
from fpl_predictor.scoring import DEFENSIVE_POINTS_FROM

FULLY_AVAILABLE = "a"  # FPL's code. Others: d doubtful, i injured, s suspended,
# u unavailable, n not eligible for this match
UNKNOWN = "unknown"  # our own: no usable snapshot


def recent_minutes(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
    """How much the player has played lately. Five columns:

    played_share       share of the last 10 matches in which they played at all
    played_60_share    share of the last 10 matches with 60 minutes or more
    played_share_3     the same for the last 3 matches
    played_60_share_3  the same for the last 3 matches
    last_minutes       minutes in the last match

    Missing matches count as the position's average, as in `last_n_average`.
    """
    past = past.assign(played = past['minutes']>0, played_60 = past['minutes']>=60)
    last_minutes = last_n_average(past, upcoming, 1, 'minutes')

    played_share = last_n_average(past, upcoming, 10, 'played')
    played_60_share = last_n_average(past, upcoming, 10, 'played_60')
    played_share_3 = last_n_average(past, upcoming, 3, 'played')
    played_60_share_3 = last_n_average(past, upcoming, 3, 'played_60')

    return pd.DataFrame({
        'played_share': played_share,
        'played_60_share': played_60_share,
        'last_minutes': last_minutes,
        'played_share_3': played_share_3,
        'played_60_share_3': played_60_share_3
    })


def injury_status(upcoming: pd.DataFrame, injuries: pd.DataFrame) -> pd.DataFrame:
    """FPL's status and chance of playing (0 to 100), from before the deadline.

    FPL leaves the chance empty for players without news. Then it's 100 for available
    players and 0 for the others. Without a snapshot, the status is "unknown" and the chance empty.
    """
    keys = ["season", "gw", "player"]
    known = upcoming[keys].merge(
        injuries[[*keys, "status", "chance"]], on=keys, how="left", validate="m:1"
    )
    from_status = (known["status"] == FULLY_AVAILABLE) * 100.0
    chance = known["chance"].fillna(from_status).where(known["status"].notna())
    return pd.DataFrame(
        {"status": known["status"].fillna(UNKNOWN), "chance": chance}
    ).set_index(upcoming.index)


def minutes_inputs(
    past: pd.DataFrame, upcoming: pd.DataFrame, injuries: pd.DataFrame
) -> pd.DataFrame:
    """All inputs of the minutes model."""
    return pd.concat(
        [recent_minutes(past, upcoming), injury_status(upcoming, injuries)], axis=1
    ).assign(
        price=upcoming["value"] / 10,
        position=upcoming["position"],
    )


def points_inputs(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
    """What the points model sees, next to the chances from the minutes model:

    recent_points      average points of the player's last 10 matches
    opponent_position  league position of the opponent
    home               True at home, False away
    position           GK, DEF, MID or FWD
    price              in millions, as shown in FPL (`value` is in tenths)
    """
    recent_points = last_n_average(past, upcoming, 10)
    opponent_position = league_position(past, upcoming, 'opponent')

    return pd.DataFrame({
        'recent_points': recent_points,
        'opponent_position': opponent_position,
        'home': upcoming['home'],
        'position': upcoming['position'],
        'price': upcoming['value']/10
    })


def defensive_rate(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.Series:
    """The player's defensive points per match with 60+ minutes, over the last 10.

    Only matches since the rule began count. Missing ones count as the position's
    average so far, as in `last_n_average`. Without any matches yet, it's 0.
    """
    counted = past[
        (past["season"] >= DEFENSIVE_POINTS_FROM) & (past["minutes"] >= 60)
    ]
    return last_n_average(counted, upcoming, 10, "defensive_points").fillna(0.0)


def inputs_by_gameweek(
    history: pd.DataFrame,
    seasons: Sequence[str],
    make_inputs: Callable[[pd.DataFrame, pd.DataFrame], pd.DataFrame],
) -> pd.DataFrame:
    """The inputs as they were before each deadline, one row per player per match.

    `make_inputs` gets (past, upcoming), like `recent_minutes`. `minutes` and
    `total_points` are what happened afterwards: for learning and scoring, not inputs.
    """
    labels = ["season", "gw", "player", "fixture", "minutes", "total_points"]
    weeks = []
    for season in seasons:
        for past, upcoming in walk_forward(with_last_season(history, season), [season]):
            if past.empty:  # the very first gameweek
                continue
            known = [c for c in KNOWN_BEFORE_DEADLINE if c in upcoming]
            weeks.append(upcoming[labels].join(make_inputs(past, upcoming[known])))
    return pd.concat(weeks, ignore_index=True)
