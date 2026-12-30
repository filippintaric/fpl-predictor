import pandas as pd

from fpl_predictor.lineup import points_scored, results_by_gameweek, times_counted

# A 3-4-3 with everyone's prediction, best first. The bench has one player per position.
STARTERS = [
    ("keeper", "GK", 5), ("def1", "DEF", 5), ("def2", "DEF", 4), ("def3", "DEF", 3),
    ("mid1", "MID", 9), ("mid2", "MID", 5), ("mid3", "MID", 4), ("mid4", "MID", 3),
    ("fwd1", "FWD", 8), ("fwd2", "FWD", 4), ("fwd3", "FWD", 3),
]  # fmt: skip
BENCH = [
    ("bench_keeper", "GK", 2.5), ("bench_mid", "MID", 2), ("bench_def1", "DEF", 1),
    ("bench_def2", "DEF", 0),
]  # fmt: skip


def squad(*absent, starters=STARTERS, bench=BENCH, **changes):
    """A squad where everyone but `absent` played 90 minutes. mid1 is the captain."""
    rows = [
        {"name": name, "position": position, "predicted": float(predicted),
         "starts": number < 11, "captain": name == "mid1", "total_points": 2,
         "minutes": 0 if name in absent else 90, "played": name not in absent}
        for number, (name, position, predicted) in enumerate([*starters, *bench])
    ]  # fmt: skip
    table = pd.DataFrame(rows).set_index("name")
    for name, values in changes.items():
        table.loc[name, list(values)] = list(values.values())
    return table


def counted(table):
    """The names that count, without those that don't."""
    times = times_counted(table)
    return times[times > 0].to_dict()


NORMAL = {name: 1 for name, *_ in STARTERS} | {"mid1": 2}


def swapped(out, in_):
    return {name: n for name, n in NORMAL.items() if name != out} | {in_: 1}


# --- who counts ---


def test_the_starters_count_and_the_captain_counts_twice():
    assert counted(squad()) == NORMAL


def test_the_best_substitute_replaces_a_missing_starter():
    assert counted(squad("mid4")) == swapped("mid4", "bench_mid")


def test_a_substitute_may_change_the_formation():
    # 3-4-3 becomes 3-5-2.
    assert counted(squad("fwd3")) == swapped("fwd3", "bench_mid")


def test_a_substitute_may_not_break_the_formation():
    # With only 3 defenders, a defender must be replaced by a defender.
    assert counted(squad("def3")) == swapped("def3", "bench_def1")


def test_a_substitute_who_did_not_play_is_skipped():
    assert counted(squad("mid4", "bench_mid")) == swapped("mid4", "bench_def1")


def test_a_missing_starter_without_a_substitute_scores_nothing():
    table = squad("mid4", "bench_mid", "bench_def1", "bench_def2")
    assert counted(table) == {k: v for k, v in NORMAL.items() if k != "mid4"}


def test_each_substitute_comes_in_once():
    times = counted(squad("mid3", "mid4"))
    assert "mid3" not in times and "mid4" not in times
    assert times["bench_mid"] == 1 and times["bench_def1"] == 1


def test_three_missing_starters_get_three_substitutes():
    times = counted(squad("mid3", "mid4", "fwd3"))
    assert {"bench_mid", "bench_def1", "bench_def2"} <= set(times)
    assert sum(times.values()) == 12  # 11 players, and the captain once more


def test_a_skipped_substitute_can_still_replace_someone_else():
    # The midfielder can't replace the defender, but can replace the forward.
    times = counted(squad("def3", "fwd3"))
    assert times["bench_mid"] == 1 and times["bench_def1"] == 1


def test_only_the_reserve_goalkeeper_replaces_the_goalkeeper():
    assert counted(squad("keeper")) == swapped("keeper", "bench_keeper")
    nobody = counted(squad("keeper", "bench_keeper"))
    assert nobody == {k: v for k, v in NORMAL.items() if k != "keeper"}


def test_the_reserve_goalkeeper_never_replaces_anyone_else():
    table = squad("mid4", "bench_mid", "bench_def1", "bench_def2")
    assert "bench_keeper" not in counted(table)


def test_the_vice_captain_counts_twice_if_the_captain_plays_no_minutes():
    times = counted(squad("mid1"))
    assert times == swapped("mid1", "bench_mid") | {"fwd1": 2}


def test_nobody_counts_twice_if_captain_and_vice_captain_are_missing():
    assert 2 not in counted(squad("mid1", "fwd1")).values()


def test_a_starter_with_a_card_but_no_minutes_is_not_replaced():
    assert counted(squad(mid4={"minutes": 0, "played": True})) == NORMAL


def test_a_captain_with_a_card_but_no_minutes_stays_but_loses_the_double():
    times = counted(squad(mid1={"minutes": 0, "played": True}))
    assert times == NORMAL | {"mid1": 1, "fwd1": 2}


# --- the points ---


def test_points_scored_adds_up_everyone_who_counts():
    # 10 starters with 2 points, and the captain with 7 points twice.
    assert points_scored(squad(mid1={"total_points": 7})) == 34


def test_points_scored_includes_substitutes_but_not_the_rest_of_the_bench():
    table = squad(
        "mid4",
        mid4={"total_points": 0},
        bench_mid={"total_points": 5},
        bench_def1={"total_points": 50},
    )
    assert points_scored(table) == 9 * 2 + 2 * 2 + 5


# --- what every player really did ---


def played_match(gw, minutes, points, *, player=1, yellow=0, red=0):
    return {"season": "2022-23", "gw": gw, "player": player, "minutes": minutes,
            "total_points": points, "yellow_cards": yellow, "red_cards": red}  # fmt: skip


def test_two_matches_in_a_gameweek_count_together():
    results = results_by_gameweek(
        pd.DataFrame([played_match(1, 90, 6), played_match(1, 0, 0)])
    )
    assert results[["minutes", "total_points", "played"]].values.tolist() == [
        [90, 6, True]
    ]


def test_a_card_counts_as_playing():
    history = pd.DataFrame(
        [
            played_match(1, 0, 0, player=1),
            played_match(1, 0, -1, player=2, yellow=1),
            played_match(1, 0, -3, player=3, red=1),
        ]
    )
    played = results_by_gameweek(history).set_index("player")["played"]
    assert played.to_dict() == {1: False, 2: True, 3: True}
