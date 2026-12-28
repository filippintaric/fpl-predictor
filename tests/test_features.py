import pandas as pd
import pytest
from helpers import match, table

from fpl_predictor.baseline import last_n_average, position_average
from fpl_predictor.features import (
    injury_status,
    inputs_by_gameweek,
    minutes_inputs,
    points_inputs,
    recent_minutes,
)

SEASON = "2023-24"


def played(minutes, player=1):
    """One season in which the player had these minutes, oldest match first."""
    return [
        match(SEASON, gw, 0, player=player, minutes=m)
        for gw, m in enumerate(minutes, start=1)
    ]


def upcoming(*players, gw=30):
    rows = table(*[match(SEASON, gw, None, player=p) for p in players])
    return rows.drop(columns=["total_points", "minutes"]).assign(value=55)


# --- averaging any column, not only points ---


def test_position_average_of_another_column():
    past = table(*played([90, 0]), *played([30], player=2))
    assert position_average(past, upcoming(7), column="minutes").tolist() == [40.0]


def test_last_n_average_of_another_column():
    past = table(*played([0, 60, 90]))
    result = last_n_average(past, upcoming(1), n=2, column="minutes")
    assert result.tolist() == [75.0]


# --- recent minutes. Filip's part. ---


def test_recent_minutes_describes_the_last_10_matches():
    # The first match is the 11th last, so it no longer counts.
    past = table(*played([90, 90, 90, 90, 90, 90, 0, 0, 0, 30, 25]))
    row = recent_minutes(past, upcoming(1)).iloc[0]
    assert row["played_share"] == pytest.approx(0.7)
    assert row["played_60_share"] == pytest.approx(0.5)
    assert row["last_minutes"] == 25


def test_recent_minutes_also_describes_the_last_3_matches():
    past = table(*played([0, 0, 0, 0, 0, 0, 0, 90, 30, 0]))
    row = recent_minutes(past, upcoming(1)).iloc[0]
    assert row["played_share_3"] == pytest.approx(2 / 3)
    assert row["played_60_share_3"] == pytest.approx(1 / 3)
    assert row["played_share"] == pytest.approx(0.2)
    assert row["played_60_share"] == pytest.approx(0.1)


def test_exactly_60_minutes_counts_as_60():
    past = table(*played([60, 59] * 5))
    assert recent_minutes(past, upcoming(1))["played_60_share"].tolist() == [0.5]


def test_missing_matches_count_as_the_position_average():
    # Player 1 has one match. 1 of the 4 midfielder rows was played: 0.25.
    past = table(*played([90]), *played([0, 0, 0], player=2))
    row = recent_minutes(past, upcoming(1)).iloc[0]
    assert row["played_share"] == pytest.approx((1 + 9 * 0.25) / 10)
    assert row["last_minutes"] == 90


def test_a_new_player_gets_the_position_average():
    past = table(*played([90, 30, 0, 0], player=2))
    row = recent_minutes(past, upcoming(1)).iloc[0]
    assert row["played_share"] == pytest.approx(0.5)
    assert row["played_60_share"] == pytest.approx(0.25)
    assert row["last_minutes"] == pytest.approx(30)


def test_recent_minutes_keeps_the_row_labels_and_leaves_past_alone():
    past = table(*played([90] * 10), *played([0] * 10, player=2))
    columns_before = list(past.columns)
    rows = upcoming(2, 1)
    rows.index = [50, 40]
    result = recent_minutes(past, rows)
    assert result.index.tolist() == [50, 40]
    assert result.loc[rows["player"] == 1, "played_share"].tolist() == [1.0]
    assert list(past.columns) == columns_before


# --- injury status ---


def injuries(status, chance=None, player=1, gw=30):
    return pd.DataFrame(
        {"season": [SEASON], "gw": [gw], "player": [player], "status": [status],
         "chance": [chance]}
    ).astype({"chance": "float"})  # fmt: skip


@pytest.mark.parametrize(
    ("status", "chance", "expected"),
    [("a", None, 100), ("d", 75, 75), ("i", None, 0), ("s", 0, 0), ("a", 100, 100)],
)
def test_chance_of_playing_is_filled_in_from_the_status(status, chance, expected):
    result = injury_status(upcoming(1), injuries(status, chance))
    assert result["status"].tolist() == [status]
    assert result["chance"].tolist() == [expected]


@pytest.mark.parametrize("other", [{"player": 2}, {"gw": 29}])
def test_without_a_snapshot_the_status_is_unknown(other):
    result = injury_status(upcoming(1), injuries("i", 0, **other))
    assert result["status"].tolist() == ["unknown"]
    assert result["chance"].isna().all()


def test_injury_status_keeps_the_row_labels():
    rows = upcoming(2, 1)
    rows.index = [50, 40]
    result = injury_status(rows, injuries("i", 0))
    assert result.index.tolist() == [50, 40]
    assert result.loc[rows["player"] == 1, "status"].tolist() == ["i"]


# --- everything together ---


def test_minutes_inputs_has_one_row_per_match_with_all_inputs():
    past = table(*played([90] * 10))
    result = minutes_inputs(past, upcoming(1), injuries("d", 50))
    assert result.iloc[0].to_dict() == {
        "played_share": 1.0, "played_60_share": 1.0,
        "played_share_3": 1.0, "played_60_share_3": 1.0, "last_minutes": 90,
        "status": "d", "chance": 50, "price": 5.5, "position": "MID",
    }  # fmt: skip


# --- all gameweeks ---


def two_players(season, minutes):
    rows = [
        {**match(season, gw, 0, player=player, minutes=m), "fixture": gw, "value": 50}
        for gw, m in enumerate(minutes, start=1)
        for player in (1, 2)
    ]  # fmt: skip
    return table(*rows)


def test_inputs_by_gameweek_has_every_match_with_its_minutes():
    history = pd.concat(
        [two_players("2022-23", [90] * 10), two_players(SEASON, [0, 30, 60])],
        ignore_index=True,
    )
    result = inputs_by_gameweek(
        history, [SEASON], lambda *tables: minutes_inputs(*tables, injuries("d", 50, gw=3))
    )
    player = result[result["player"] == 1]
    assert player["gw"].tolist() == [1, 2, 3]
    assert player["minutes"].tolist() == [0, 30, 60]
    assert player["last_minutes"].tolist() == [90, 0, 30]
    assert player["status"].tolist() == ["unknown", "unknown", "d"]


def test_inputs_by_gameweek_skips_a_gameweek_without_any_past():
    result = inputs_by_gameweek(
        two_players(SEASON, [90, 90]), [SEASON], recent_minutes
    )
    assert result["gw"].unique().tolist() == [2]


def test_later_results_change_no_earlier_input():
    history = two_players(SEASON, [90, 0, 30, 60, 90, 90, 0, 90])
    later = history["gw"] >= 7
    nonsense = history.assign(minutes=history["minutes"].mask(later, 1))
    before = [
        inputs_by_gameweek(rows, [SEASON], recent_minutes)
        .query("gw <= 7")
        .drop(columns="minutes")
        for rows in (history, nonsense)
    ]
    assert len(before[0]) == 12
    pd.testing.assert_frame_equal(*before)


# --- inputs of the points model. Filip's part. ---


def eleven_wins():
    """Player 1 (club 1) beat player 2 (club 2) eleven times. Only 10 still count."""
    wins = [
        {**match(SEASON, gw, points, player=1), "fixture": gw, "club": 1,
         "opponent": 2, "club_goals": 1, "opponent_goals": 0}
        for gw, points in enumerate([50, *[2, 4] * 5], start=1)
    ]  # fmt: skip
    losses = [
        {**row, "player": 2, "club": 2, "opponent": 1, "club_goals": 0,
         "opponent_goals": 1, "total_points": 1}
        for row in wins
    ]  # fmt: skip
    return table(*wins, *losses)


def test_points_inputs_describes_the_player_and_both_clubs():
    rows = upcoming(1).assign(club=1, opponent=2, home=False)
    result = points_inputs(eleven_wins(), rows)
    assert result.iloc[0].to_dict() == {
        "recent_points": 3.0, "club_position": 1, "opponent_position": 2,
        "home": False, "position": "MID", "price": 5.5,
    }  # fmt: skip


def test_points_inputs_keeps_the_row_labels():
    rows = upcoming(2, 1).assign(club=[2, 1], opponent=[1, 2], home=[True, False])
    rows.index = [50, 40]
    result = points_inputs(eleven_wins(), rows)
    assert result.index.tolist() == [50, 40]
    assert result["recent_points"].tolist() == [1.0, 3.0]
    assert result["home"].tolist() == [True, False]
