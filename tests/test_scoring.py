import pandas as pd
import pytest

from fpl_predictor.scoring import defensive_points, points_from_stats

NOTHING = {
    "season": "2023-24", "position": "MID", "minutes": 0, "goals_scored": 0,
    "assists": 0, "clean_sheets": 0, "goals_conceded": 0, "own_goals": 0,
    "penalties_saved": 0, "penalties_missed": 0, "yellow_cards": 0,
    "red_cards": 0, "saves": 0, "bonus": 0, "defensive_contribution": None,
}


def points(**stats):
    return points_from_stats(pd.DataFrame([{**NOTHING, **stats}])).iloc[0]


@pytest.mark.parametrize(
    ("stats", "expected"),
    [
        ({"minutes": 0}, 0),
        ({"minutes": 59}, 1),
        ({"minutes": 60}, 2),
        ({"position": "DEF", "goals_scored": 1}, 6),
        ({"position": "MID", "goals_scored": 1}, 5),
        ({"position": "FWD", "goals_scored": 1}, 4),
        ({"assists": 2}, 6),
        ({"position": "DEF", "clean_sheets": 1}, 4),
        ({"position": "MID", "clean_sheets": 1}, 1),
        ({"position": "FWD", "clean_sheets": 1}, 0),
        ({"position": "GK", "saves": 5}, 1),
        ({"position": "GK", "goals_conceded": 3}, -1),
        ({"position": "MID", "goals_conceded": 3}, 0),
        ({"position": "GK", "penalties_saved": 1}, 5),
        ({"penalties_missed": 1, "own_goals": 1}, -4),
        ({"yellow_cards": 1}, -1),
        ({"red_cards": 1}, -3),
        ({"bonus": 3}, 3),
    ],
)
def test_points_for_each_action(stats, expected):
    assert points(**stats) == expected


@pytest.mark.parametrize(
    ("season", "position", "actions", "expected"),
    [
        ("2025-26", "DEF", 9, 0),
        ("2025-26", "DEF", 10, 2),
        ("2025-26", "MID", 11, 0),
        ("2025-26", "MID", 12, 2),
        ("2025-26", "GK", 20, 0),
        ("2024-25", "DEF", 20, 0),  # the rule didn't exist yet
    ],
)
def test_defensive_points_start_in_2025_26(season, position, actions, expected):
    stats = {"season": season, "position": position, "defensive_contribution": actions}
    assert points(**stats) == expected


@pytest.mark.parametrize(("season", "expected"), [("2023-24", 6), ("2024-25", 10)])
def test_goalkeeper_goals_became_worth_ten(season, expected):
    assert points(season=season, position="GK", goals_scored=1) == expected


def test_defensive_points_alone():
    rows = pd.DataFrame(
        [
            {**NOTHING, "season": season, "position": position, "minutes": 90,
             "defensive_contribution": actions}
            for season, position, actions in [
                ("2025-26", "DEF", 10), ("2025-26", "DEF", 9), ("2025-26", "GK", 20),
                ("2024-25", "DEF", None),
            ]
        ]
    )  # fmt: skip
    assert defensive_points(rows).tolist() == [2, 0, 0, 0]
