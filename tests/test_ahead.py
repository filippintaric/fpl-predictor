import pandas as pd
import pytest

from fpl_predictor.ahead import (
    first_calendar,
    inputs_ahead,
    last_10_ahead,
    matches_ahead,
    predict_ahead,
    with_results,
)

LAST, THIS = "2021-22", "2022-23"
CLUBS = range(1, 21)


def calendar_rows(season, weeks=38, moved=None, skip=0):
    """A season with 10 matches a week: club 1 at home to 2, 3 to 4, and so on.

    `moved` maps a match number to the gameweek it was really played in. `skip` leaves
    out that many matches of week 1, so all later numbers shift.
    """
    rows = []
    slots = [(week, home) for week in range(1, weeks + 1) for home in CLUBS[::2]][skip:]
    for number, (week, home) in enumerate(slots, start=1):
        for club, other in [(home, home + 1), (home + 1, home)]:
            rows.append(
                {"season": season, "gw": (moved or {}).get(number, week),
                 "fixture": number, "club": club, "opponent": other,
                 "home": club == home}
            )  # fmt: skip
    return pd.DataFrame(rows)


def week_of(calendar, number):
    return calendar.loc[calendar["fixture"] == number, "gw"].unique().tolist()


# --- the calendar from before the season ---


def test_match_numbers_give_the_first_calendar():
    calendar = first_calendar(calendar_rows(THIS))
    assert [week_of(calendar, n) for n in (1, 10, 11, 380)] == [[1], [1], [2], [38]]


def test_a_moved_match_stays_in_its_first_week():
    calendar = first_calendar(calendar_rows(THIS, moved={11: 30}))
    assert week_of(calendar, 11) == [2]


def test_the_first_week_of_2020_21_had_two_matches_fewer():
    calendar = first_calendar(calendar_rows("2020-21", weeks=39, skip=2))
    assert [week_of(calendar, n) for n in (8, 9, 18, 19)] == [[1], [2], [2], [3]]
    # The two missing matches got the last numbers, and had no date yet.
    assert week_of(calendar, 379) == week_of(calendar, 380) == []


def test_after_the_covid_break_the_gameweeks_continue_at_39():
    calendar = first_calendar(calendar_rows("2019-20"))
    assert [week_of(calendar, n) for n in (290, 291, 380)] == [[29], [39], [47]]


def test_a_calendar_that_makes_no_sense_is_refused():
    # Swap the numbers of matches 10 and 11: clubs 1 and 2 would play twice in week 1.
    rows = calendar_rows("2018-19")
    rows["fixture"] = rows["fixture"].replace({10: 11, 11: 10})
    with pytest.raises(ValueError, match="2018-19"):
        first_calendar(rows)


# --- the next few gameweeks, as seen from one deadline ---


def seen_from(gw, weeks=3, **changes):
    rows = calendar_rows(THIS, **changes)
    past, upcoming = rows[rows["gw"] < gw], rows[rows["gw"] == gw]
    matches = matches_ahead(past, upcoming, first_calendar(rows), weeks)
    return matches[matches["club"] == 1][["ahead", "match_gw", "fixture"]]


def test_looks_at_the_next_gameweeks():
    assert seen_from(5).values.tolist() == [[0, 5, 41], [1, 6, 51], [2, 7, 61]]


def test_one_week_means_only_the_next_gameweek():
    assert seen_from(5, weeks=1).values.tolist() == [[0, 5, 41]]


def test_the_season_ends():
    assert seen_from(37).values.tolist() == [[0, 37, 361], [1, 38, 371]]


def test_the_next_gameweek_uses_the_real_calendar():
    # Match 51 was moved from gameweek 6 to 5, so club 1 plays twice in gameweek 5.
    assert seen_from(5, moved={51: 5}).values.tolist() == [
        [0, 5, 41], [0, 5, 51], [2, 7, 61],
    ]  # fmt: skip


def test_later_moves_are_not_known_yet():
    # Match 61 will be moved from gameweek 7 to 30, but nobody knows that in gameweek 5.
    assert seen_from(5, moved={61: 30}).values.tolist() == [
        [0, 5, 41], [1, 6, 51], [2, 7, 61],
    ]  # fmt: skip


def test_a_match_already_played_does_not_come_again():
    # Match 61 was moved forward from gameweek 7 to 3.
    assert seen_from(5, moved={61: 3}).values.tolist() == [[0, 5, 41], [1, 6, 51]]


# --- the inputs for those gameweeks ---


def history(moved=None):
    """Two seasons with one midfielder per club: player 101 plays for club 1."""
    rows = pd.concat([calendar_rows(LAST), calendar_rows(THIS, moved=moved)])
    start = pd.Timestamp("2021-08-01T14:00", tz="UTC")
    days = (rows["season"] == THIS) * 365 + rows["gw"] * 7
    rows = rows.assign(
        player=rows["club"] + 100, element=rows["club"], position="MID",
        name="player", kickoff=start + pd.to_timedelta(days, unit="D"), value=50,
        minutes=90, total_points=rows["club"] % 5, club_goals=rows["club"] % 3,
        opponent_goals=rows["opponent"] % 3, defensive_points=0,
    )  # fmt: skip
    return rows.sort_values(["season", "gw", "fixture"], ignore_index=True)


NO_SNAPSHOTS = pd.DataFrame(
    {"season": pd.Series(dtype=str), "gw": pd.Series(dtype=int),
     "player": pd.Series(dtype=int), "status": pd.Series(dtype=str),
     "chance": pd.Series(dtype=float)}
)  # fmt: skip


def inputs_at(rows, gw, injuries=NO_SNAPSHOTS, calendar=None):
    calendar = first_calendar(rows) if calendar is None else calendar
    this = rows["season"] == THIS
    past = rows[(rows["season"] < THIS) | (this & (rows["gw"] < gw))]
    upcoming = rows[this & (rows["gw"] == gw)].drop(columns=["minutes", "total_points"])
    return inputs_ahead(past, upcoming, injuries, calendar, weeks=3)


def test_every_player_gets_a_row_per_match():
    inputs = inputs_at(history(), gw=8)
    assert inputs.groupby("ahead")["player"].nunique().tolist() == [20, 20, 20]
    assert not inputs.duplicated(["player", "fixture"]).any()


def test_a_player_without_a_match_now_still_has_later_ones():
    # Match 71 is club 1 against club 2 in gameweek 8. It was moved to gameweek 30.
    inputs = inputs_at(history(moved={71: 30}), gw=8)
    assert inputs.loc[inputs["player"] == 101, "ahead"].tolist() == [1, 2]


def test_a_player_without_a_match_now_has_an_injury_status():
    snapshot = pd.DataFrame(
        {"season": THIS, "gw": [8], "player": 101, "status": "i", "chance": 0.0}
    )
    inputs = inputs_at(history(moved={71: 30}), gw=8, injuries=snapshot)
    assert inputs.loc[inputs["player"] == 101, "status"].tolist() == ["i", "i"]


def test_players_who_left_the_league_are_gone():
    rows = history()
    left = rows[(rows["season"] == LAST) & (rows["player"] == 101)].assign(player=999)
    inputs = inputs_at(pd.concat([left, rows], ignore_index=True), gw=8)
    assert 999 not in inputs["player"].tolist()


def test_price_and_club_are_the_ones_at_the_deadline():
    rows = history(moved={71: 30})
    of_101 = (rows["player"] == 101) & (rows["season"] == THIS)
    rows.loc[of_101 & (rows["gw"] == 7), "value"] = 60  # the last one we know
    rows.loc[of_101 & (rows["gw"] > 8), "value"] = 90
    inputs = inputs_at(rows, gw=8)
    assert inputs.loc[inputs["player"] == 101, "price"].tolist() == [6.0, 6.0]


def test_the_injury_status_is_the_one_at_this_deadline():
    snapshots = pd.DataFrame(
        {"season": THIS, "gw": [8, 9], "player": 101, "status": ["i", "a"],
         "chance": [0.0, 100.0]}
    )  # fmt: skip
    inputs = inputs_at(history(), gw=8, injuries=snapshots)
    assert inputs.loc[inputs["player"] == 101, "chance"].tolist() == [0.0, 0.0, 0.0]


def test_nothing_after_the_deadline_changes_the_inputs():
    rows = history()
    later = (rows["season"] == THIS) & (rows["gw"] > 8)
    results = (rows["season"] == THIS) & (rows["gw"] >= 8)
    nonsense = rows.assign(
        gw=rows["gw"].mask(later & (rows["fixture"] % 3 == 0), 38),
        value=rows["value"].mask(later, 140),
        position=rows["position"].mask(later, "GK"),
        club_goals=rows["club_goals"].mask(results, 9),
        total_points=rows["total_points"].mask(results, 99),
        minutes=rows["minutes"].mask(results, 0),
    )
    pd.testing.assert_frame_equal(inputs_at(rows, 8), inputs_at(nonsense, 8))


# --- learning: what happened after each deadline ---


def test_learning_rows_get_the_result_of_their_own_match():
    rows = history()
    club_1 = (rows["club"] == 1) & (rows["season"] == THIS)
    rows.loc[club_1 & (rows["gw"] == 9), "total_points"] = 12
    learning = with_results(inputs_at(rows, gw=8), rows)
    of_101 = learning[learning["player"] == 101].set_index("ahead")["total_points"]
    assert of_101.to_dict() == {0: 1, 1: 12, 2: 1}


def test_we_do_not_learn_from_matches_that_were_moved():
    # Match 81 was planned for gameweek 9 and played in 30. That says nothing about how
    # a player does one week after a deadline.
    rows = history(moved={81: 30})
    learning = with_results(inputs_at(rows, gw=8), rows)
    assert learning.loc[learning["player"] == 101, "ahead"].tolist() == [0, 2]


# --- the predictions ---


def injured_every_fourth_week():
    """A quarter of the players is injured each week, and always back the week after."""
    rows = history()
    out = rows["gw"] % 4 == rows["club"] % 4
    rows["minutes"] = (90 - (rows["club"] > 16) * 60).mask(out, 0)  # some play only 30
    rows["total_points"] = (~out) * 5
    snapshots = rows[["season", "gw", "player"]].assign(
        status=out.map({True: "i", False: "a"}), chance=(~out) * 100.0
    )
    return rows, snapshots


def predictions_for_this_season(rows, snapshots):
    return predict_ahead(rows, snapshots, [THIS], weeks=2)


def test_each_distance_learns_what_happens_that_far_ahead():
    rows, snapshots = injured_every_fourth_week()
    predicted = predictions_for_this_season(rows, snapshots)
    # Player 101 is injured in gameweek 21, and plays again in gameweek 22.
    row = predicted[(predicted["player"] == 101) & (predicted["gw"] == 21)]
    now, next_week = row.sort_values("ahead")["predicted"]
    assert now < 1 and next_week > 4


def test_predictions_never_learn_from_the_season_they_predict():
    rows, snapshots = injured_every_fourth_week()
    this = rows["season"] == THIS
    changed = rows.assign(total_points=rows["total_points"].mask(this, 50))
    first_week = [
        table[table["gw"] == 1].reset_index(drop=True)
        for table in (
            predictions_for_this_season(rows, snapshots),
            predictions_for_this_season(changed, snapshots),
        )
    ]
    pd.testing.assert_frame_equal(*first_week)


# --- defensive points, which are new in 2025-26 ---


def renamed(rows, last, this):
    return rows.assign(season=rows["season"].replace({LAST: last, THIS: this}))


def test_defensive_points_are_added_on_top():
    rows, snapshots = injured_every_fourth_week()
    rows = renamed(rows, "2024-25", "2025-26")
    snapshots = renamed(snapshots, "2024-25", "2025-26")
    # Player 101 also gets 2 defensive points in every match of 60+ minutes.
    defends = (rows["player"] == 101) & (rows["season"] == "2025-26")
    extra = (defends & (rows["minutes"] >= 60)) * 2
    with_extra = rows.assign(
        defensive_points=extra, total_points=rows["total_points"] + extra
    )

    def predicted(table):
        result = predict_ahead(table, snapshots, ["2025-26"], weeks=1)
        return result[result["player"] == 101].set_index("gw")["predicted"]

    more = predicted(with_extra) - predicted(rows)
    assert more[1] == 0  # nothing known yet
    # In gameweek 20 the player is fit. In 21 they are injured and won't play.
    assert 1.8 < more[20] <= 2
    assert abs(more[21]) < 0.1


# --- the score to beat, for the same gameweeks ---


def test_last_10_ahead_gives_the_average_for_every_match():
    rows = history()
    rows.loc[(rows["player"] == 101) & (rows["gw"] <= 7), "total_points"] = 6
    predicted = last_10_ahead(rows, [THIS], weeks=3)
    row = predicted[(predicted["gw"] == 8) & (predicted["player"] == 101)]
    assert row["ahead"].tolist() == [0, 1, 2]
    assert row["predicted"].nunique() == 1 and row["predicted"].iloc[0] > 4


def test_last_10_ahead_counts_two_matches_twice():
    rows = history(moved={71: 9})  # clubs 1 and 2 play matches 71 and 81 in gameweek 9
    predicted = last_10_ahead(rows, [THIS], weeks=1).set_index(["gw", "player"])
    single, double = predicted["predicted"][10, 101], predicted["predicted"][9, 101]
    assert double > 1.9 * single
