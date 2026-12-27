"""The no-future-information rule for the time-based split. Filip's part."""

from helpers import match, table

from fpl_predictor.evaluate import walk_forward


def weeks_of(rows):
    return list(dict.fromkeys(zip(rows["season"], rows["gw"])))


HISTORY = table(
    *[match("2021-22", gw, points=gw) for gw in (1, 2, 3)],
    *[match("2022-23", gw, points=gw) for gw in (1, 2, 3)],
    *[match("2023-24", gw, points=gw) for gw in (1, 2, 3)],
)


def test_gives_every_gameweek_once_in_time_order():
    steps = walk_forward(HISTORY, ["2022-23", "2023-24"])
    assert [weeks_of(upcoming) for _, upcoming in steps] == [
        [("2022-23", 1)], [("2022-23", 2)], [("2022-23", 3)],
        [("2023-24", 1)], [("2023-24", 2)], [("2023-24", 3)],
    ]  # fmt: skip


def test_past_is_everything_before_the_gameweek_and_nothing_after():
    past, upcoming = list(walk_forward(HISTORY, ["2022-23"]))[1]
    assert weeks_of(upcoming) == [("2022-23", 2)]
    assert weeks_of(past) == [
        ("2021-22", 1), ("2021-22", 2), ("2021-22", 3), ("2022-23", 1),
    ]  # fmt: skip


def test_first_match_of_a_double_gameweek_is_not_in_the_past():
    # Both matches come after the same deadline, so neither result is known.
    history = table(
        match("2023-24", 1, points=2, day=7),
        match("2023-24", 2, points=15, day=14),
        match("2023-24", 2, points=3, day=17),
    )
    past, upcoming = list(walk_forward(history, ["2023-24"]))[1]
    assert past["total_points"].tolist() == [2]
    assert upcoming["total_points"].tolist() == [15, 3]


def test_handles_the_covid_jump_in_gameweek_numbers():
    history = table(*[match("2019-20", gw, points=1) for gw in (28, 29, 39, 40)])
    steps = list(walk_forward(history, ["2019-20"]))
    assert [weeks_of(upcoming)[0][1] for _, upcoming in steps] == [28, 29, 39, 40]
    assert weeks_of(steps[2][0]) == [("2019-20", 28), ("2019-20", 29)]
