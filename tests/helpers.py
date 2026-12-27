"""Small made-up tables for the tests."""

import pandas as pd


def match(season, gw, points, *, player=1, position="MID", minutes=90, day=None):
    """One player-match row. Matches are a week apart unless `day` says otherwise."""
    start = pd.Timestamp(f"{season[:4]}-08-01T14:00", tz="UTC")
    return {
        "season": season, "gw": gw, "player": player, "position": position,
        "kickoff": start + pd.Timedelta(days=gw * 7 if day is None else day),
        "minutes": minutes, "total_points": points,
    }  # fmt: skip


def table(*rows):
    """The rows as a history table, oldest match first."""
    return pd.DataFrame(list(rows)).sort_values("kickoff", ignore_index=True)
