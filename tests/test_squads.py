import pandas as pd

from fpl_predictor.squads import real_points, share_better

SEASON = "2022-23"
STAR = 0


def history(*gameweeks, star_price=50, star_points=10):
    """32 players, 8 per position, who all played and scored 2. Only the star differs."""
    rows = [
        {"season": SEASON, "gw": gw, "player": player, "name": f"player {player}",
         "position": ["GK", "DEF", "MID", "FWD"][player % 4], "club": player,
         "value": star_price if player == STAR else 50, "minutes": 90,
         "total_points": star_points if player == STAR else 2,
         "yellow_cards": 0, "red_cards": 0}
        for gw in gameweeks
        for player in range(32)
    ]  # fmt: skip
    return pd.DataFrame(rows)


def predictions(gw, star=9.0):
    return pd.DataFrame(
        {"season": SEASON, "gw": gw, "player": range(32),
         "predicted": [star] + [1.0] * 31}
    )  # fmt: skip


# --- real points per gameweek ---


def test_real_points_come_from_the_squad_the_predictions_choose():
    # With the star as captain: 10 x 2 + 10 x 2. Without: 12 x 2.
    assert real_points(predictions(1), history(1)).tolist() == [40]
    assert real_points(predictions(1, star=-9.0), history(1)).tolist() == [24]


def test_each_gameweek_gets_its_own_squad():
    both = pd.concat([predictions(1), predictions(2, star=-9.0)])
    points = real_points(both, history(1, 2))
    assert points.to_dict() == {(SEASON, 1): 40, (SEASON, 2): 24}


def test_prices_are_in_tenths_of_a_million():
    # 14 x 5.0 + 30.0 = 100.0 is allowed, 30.1 isn't.
    assert real_points(predictions(1), history(1, star_price=300)).tolist() == [40]
    assert real_points(predictions(1), history(1, star_price=301)).tolist() == [24]


def test_two_matches_in_a_gameweek_both_count():
    matches = history(1)
    twice = pd.concat([matches, matches[matches["player"] == STAR]])
    assert real_points(predictions(1), twice).tolist() == [60]


# --- how sure are we? ---


def weeks(*points):
    return pd.Series(points, index=pd.RangeIndex(1, len(points) + 1, name="gw"))


def test_share_better_when_one_side_always_wins():
    assert share_better(weeks(5, 6, 7), weeks(4, 5, 6)) == 1.0
    assert share_better(weeks(4, 5, 6), weeks(5, 6, 7)) == 0.0


def test_equal_points_are_not_better():
    assert share_better(weeks(5, 6, 7), weeks(5, 6, 7)) == 0.0


def test_share_better_is_in_between_when_both_win_sometimes():
    # Two of three weeks are won by 3 points, one is lost by 3. A re-draw is won with at
    # least two winning weeks: 20 of 27.
    share = share_better(weeks(5, 5, 5), weeks(2, 2, 8))
    assert abs(share - 20 / 27) < 0.05


def test_share_better_gives_the_same_answer_every_time():
    ours, theirs = weeks(5, 5, 5), weeks(2, 2, 8)
    assert share_better(ours, theirs) == share_better(ours, theirs)


def test_share_better_compares_the_same_gameweeks():
    ours = weeks(10, 20, 30)
    assert share_better(ours, (ours - 1).sort_values(ascending=False)) == 1.0
