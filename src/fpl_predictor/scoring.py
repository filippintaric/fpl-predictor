"""FPL's scoring rules, including how they changed between seasons.

Used to check the past data: points worked out from the match stats must equal
the points FPL gave. A difference means a rule changed or the data is wrong.
"""

import pandas as pd

GOAL_POINTS = {"GK": 6, "DEF": 6, "MID": 5, "FWD": 4}
CLEAN_SHEET_POINTS = {"GK": 4, "DEF": 4, "MID": 1, "FWD": 0}

# Rule changes. Seasons are text like "2024-25", so they compare in time order.
GOALKEEPER_GOAL_IS_TEN_FROM = "2024-25"
DEFENSIVE_POINTS_FROM = "2025-26"
DEFENSIVE_ACTIONS_NEEDED = {"DEF": 10, "MID": 12, "FWD": 12}  # goalkeepers: never


def defensive_points(matches: pd.DataFrame) -> pd.Series:
    """2 points for enough tackles, blocks and so on. New in 2025-26."""
    actions = pd.to_numeric(matches["defensive_contribution"]).fillna(0)
    enough = actions >= matches["position"].map(DEFENSIVE_ACTIONS_NEEDED)
    return (enough & (matches["season"] >= DEFENSIVE_POINTS_FROM)) * 2


def points_from_stats(matches: pd.DataFrame) -> pd.Series:
    """Points for each player-match row, by the rules of that row's season."""
    m = matches
    position = m["position"]
    keeper_or_defender = position.isin(["GK", "DEF"])

    goal_points = position.map(GOAL_POINTS).mask(
        (position == "GK") & (m["season"] >= GOALKEEPER_GOAL_IS_TEN_FROM), 10
    )

    return (
        (m["minutes"] > 0).astype(int)
        + (m["minutes"] >= 60).astype(int)
        + m["goals_scored"] * goal_points
        + m["assists"] * 3
        + m["clean_sheets"] * position.map(CLEAN_SHEET_POINTS)
        + (m["saves"] // 3) * (position == "GK")
        - (m["goals_conceded"] // 2) * keeper_or_defender
        + m["penalties_saved"] * 5
        - m["penalties_missed"] * 2
        - m["yellow_cards"]
        - m["red_cards"] * 3
        - m["own_goals"] * 2
        + m["bonus"]
        + defensive_points(m)
    ).astype(int)
