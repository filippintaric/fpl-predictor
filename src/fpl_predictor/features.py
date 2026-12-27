"""What the models get to see about each player before a deadline.

As in baseline.py, `past` holds every row known before the deadline and `upcoming` the
rows to predict, without their results. Every function returns one row per row of
`upcoming`, with the same labels.
"""

import pandas as pd

from fpl_predictor.baseline import last_n_average
from fpl_predictor.league import opponent_position

FULLY_AVAILABLE = "a"  # FPL's code. Others: d doubtful, i injured, s suspended,
# u unavailable, n not eligible for this match
UNKNOWN = "unknown"  # our own: no usable snapshot


def recent_minutes(past: pd.DataFrame, upcoming: pd.DataFrame) -> pd.DataFrame:
    """How much the player has played lately. Three columns:

    played_share     share of the last 10 matches in which they played at all
    played_60_share  share of the last 10 matches with 60 minutes or more
    last_minutes     minutes in the last match

    Missing matches count as the position's average, as in `last_n_average`.
    """
    past = past.assign(played = past['minutes']>0, played_60 = past['minutes']>=60)
    last_minutes = last_n_average(past, upcoming, 1, 'minutes')

    played_share = last_n_average(past, upcoming, 10, 'played')
    played_60_share = last_n_average(past, upcoming, 10, 'played_60')

    return pd.DataFrame({
        'played_share': played_share,
        'played_60_share': played_60_share,
        'last_minutes': last_minutes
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
        opponent_position=opponent_position(past, upcoming),
        price=upcoming["value"] / 10,
        position=upcoming["position"],
    )
