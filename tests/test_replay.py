import pandas as pd
import pytest

from fpl_predictor.optimiser import SQUAD
from fpl_predictor.replay import known_players, replay_season

SEASON = "2023-24"
# One player more per position than a squad needs. The spare has the highest number.
POSITIONS = [p for p, number in SQUAD.items() for _ in range(number + 1)]
KEEPERS, DEFENDERS, MIDFIELDERS, FORWARDS = (
    [n for n, position in enumerate(POSITIONS) if position == wanted]
    for wanted in SQUAD
)
SPARES = [KEEPERS[-1], DEFENDERS[-1], MIDFIELDERS[-1], FORWARDS[-1]]
FIRST_SQUAD = [n for n in range(len(POSITIONS)) if n not in SPARES]
STAR = MIDFIELDERS[0]  # always the captain
WEAK = MIDFIELDERS[1]  # the one we sell in many tests
SPARE = MIDFIELDERS[-1]


def season(gameweeks=(1, 2, 3), changes=None):
    """Everyone plays every match, scores 2 points and costs 5.0.

    `changes` maps (gameweek, player) to other values for that row.
    """
    rows = pd.DataFrame(
        {"season": SEASON, "gw": gw, "player": n, "name": f"player {n}",
         "position": position, "club": n, "value": 50, "minutes": 90,
         "total_points": 2, "yellow_cards": 0, "red_cards": 0}
        for gw in gameweeks
        for n, position in enumerate(POSITIONS)
    )  # fmt: skip
    for (gw, player), values in (changes or {}).items():
        row = (rows["gw"] == gw) & (rows["player"] == player)
        for column, value in values.items():
            rows.loc[row, column] = value
    return rows


def predictions(gameweeks=(1, 2, 3), weeks=1, changes=None):
    """The star gets 9 predicted points, a spare 1 and everyone else 2.

    `changes` maps (gameweek of the deadline, weeks ahead, player) to other points.
    """
    return pd.DataFrame(
        {"season": SEASON, "gw": gw, "ahead": ahead, "player": n,
         "predicted": float((changes or {}).get(
             (gw, ahead, n), 9 if n == STAR else 1 if n in SPARES else 2))}
        for gw in gameweeks
        for ahead in range(weeks)
        for n in range(len(POSITIONS))
    )  # fmt: skip


def replayed(history=None, predicted=None, weeks=1, **settings):
    history = season() if history is None else history
    predicted = predictions() if predicted is None else predicted
    played = replay_season(history, predicted, SEASON, weeks, **settings)
    return played.set_index("gw")


# In gameweek 2 the weak player is expected to score nothing.
WEAK_NOW = {(2, 0, WEAK): 0, (3, 0, WEAK): 0}


# --- one squad for the whole season ---


def test_the_first_squad_is_free_and_within_the_budget():
    first = replayed().loc[1]
    assert first["squad"] == FIRST_SQUAD
    assert first["bank"] == 1000 - 15 * 50
    assert first["extra"] == 0
    assert first["points"] == 11 * 2 + 2  # the captain counts twice


def test_the_squad_stays_when_nobody_is_better():
    weeks = replayed()
    assert weeks["squad"].tolist() == [FIRST_SQUAD] * 3
    assert weeks["bought"].tolist()[1:] == [[], []]


def test_unused_free_transfers_are_saved():
    assert replayed()["free"].tolist()[1:] == [1, 2]


def test_a_transfer_replaces_a_player_from_then_on():
    weeks = replayed(predicted=predictions(changes=WEAK_NOW))
    assert (weeks.loc[2, "sold"], weeks.loc[2, "bought"]) == ([WEAK], [SPARE])
    assert SPARE in weeks.loc[3, "squad"] and WEAK not in weeks.loc[3, "squad"]
    assert weeks.loc[3, "free"] == 1


def test_an_extra_transfer_costs_4_points():
    # Two players are worth replacing, but only one transfer is free.
    gain = {(2, 0, SPARE): 9, (2, 0, FORWARDS[-1]): 9}
    week = replayed(predicted=predictions(changes=gain), pay_extra=True).loc[2]
    assert len(week["bought"]) == 2 and week["extra"] == 1
    assert week["points"] == 11 * 2 + 2 - 4


def test_normally_we_never_pay_for_an_extra_transfer():
    # The same two players, but the second one has to wait for a week.
    gain = {(gw, 0, n): 9 for gw in (2, 3) for n in (SPARE, FORWARDS[-1])}
    weeks = replayed(predicted=predictions(changes=gain))
    assert weeks["bought"].str.len().tolist()[1:] == [1, 1]
    assert weeks["extra"].tolist() == [0, 0, 0]
    assert {SPARE, FORWARDS[-1]} <= set(weeks.loc[3, "squad"])


def test_gameweek_numbers_may_jump():
    gameweeks = (29, 39, 40)  # the Covid break in 2019-20
    weeks = replayed(season(gameweeks), predictions(gameweeks))
    assert weeks.index.tolist() == [29, 39, 40]
    assert weeks["free"].tolist()[1:] == [1, 2]


# --- money ---


def test_we_keep_half_of_a_price_rise():
    # Bought for 5.0, now 5.3: we get 5.1 and pay 5.0 for the new player.
    history = season(changes={(2, WEAK): {"value": 53}})
    weeks = replayed(history, predictions(changes=WEAK_NOW))
    assert weeks.loc[2, "bank"] - weeks.loc[1, "bank"] == 51 - 50


def test_half_of_a_rise_may_not_be_enough_for_a_transfer():
    # The spare costs 5.3 too. We'd get only 5.1, and have nothing in the bank.
    history = season(changes={(2, n): {"value": 53} for n in (WEAK, SPARE)})
    history.loc[(history["gw"] == 1) & (history["player"] == STAR), "value"] = 300
    weeks = replayed(history, predictions(changes=WEAK_NOW))
    assert weeks.loc[1, "bank"] == 0
    assert weeks.loc[2, "bought"] == []


def test_the_price_we_paid_is_remembered_for_weeks():
    # 5.0, then 5.2, then 5.4. We get 5.2, not the 5.3 that counts from last week.
    history = season(changes={(2, WEAK): {"value": 52}, (3, WEAK): {"value": 54}})
    weeks = replayed(history, predictions(changes={(3, 0, WEAK): 0}))
    assert weeks.loc[3, "bank"] - weeks.loc[2, "bank"] == 52 - 50


def test_a_player_bought_again_starts_at_the_new_price():
    # Sold in 2, bought back for 5.6 in 3, and sold for 5.8 in 4: a rise of 0.4.
    prices = {(gw, WEAK): {"value": v} for gw, v in {2: 50, 3: 56, 4: 60}.items()}
    forecast = {(2, 0, WEAK): 0, (3, 0, WEAK): 8, (4, 0, WEAK): 0}
    gameweeks = (1, 2, 3, 4)
    weeks = replayed(season(gameweeks, prices), predictions(gameweeks, 1, forecast))
    assert [WEAK in squad for squad in weeks["squad"]] == [True, False, True, False]
    assert weeks.loc[4, "bank"] - weeks.loc[3, "bank"] == 58 - 50


# --- the real points ---


def test_points_come_from_the_results_and_not_the_predictions():
    history = season(changes={(2, STAR): {"total_points": 12}})
    assert replayed(history)["points"].tolist() == [24, 10 * 2 + 2 * 12, 24]


def test_two_matches_in_a_gameweek_both_count():
    history = season()
    second = history[(history["gw"] == 2) & (history["player"] == STAR)]
    history = pd.concat([history, second], ignore_index=True)
    assert replayed(history)["points"].tolist() == [24, 24 + 2 * 2, 24]


def test_a_substitute_comes_in_for_a_missing_starter():
    everyone = replayed()["points"]
    first = replayed().loc[2]
    history = season(
        changes={(2, first["captain"]): {"minutes": 0, "total_points": 0}}
    )
    # A substitute scores 2, and the vice-captain counts twice.
    assert replayed(history).loc[2, "points"] == everyone[2]


# --- players without a match ---


def without(history, player, gameweeks):
    gone = (history["player"] == player) & history["gw"].isin(gameweeks)
    return history[~gone]


def test_an_owned_player_without_a_match_stays_and_scores_nothing():
    # All spares are too expensive, so we have to keep the player.
    changes = {(gw, n): {"value": 900} for gw in (2, 3) for n in SPARES}
    history = without(season(changes=changes), STAR, [2])
    predicted = without(predictions(), STAR, [2])
    weeks = replayed(history, predicted)
    assert STAR in weeks.loc[2, "squad"]
    assert weeks["points"].tolist() == [24, 24, 24]  # a substitute helps out


def test_a_player_who_left_is_sold_for_the_last_known_price():
    history = without(season(changes={(1, WEAK): {"value": 48}}), WEAK, [2, 3])
    weeks = replayed(history, without(predictions(), WEAK, [2, 3]))
    assert weeks.loc[2, "sold"] == [WEAK]
    assert weeks.loc[2, "bank"] - weeks.loc[1, "bank"] == 48 - 50


# --- looking ahead ---


def test_later_gameweeks_count_when_we_look_ahead():
    later = {(2, 1, SPARE): 8}
    predicted = predictions(weeks=2, changes=later)
    assert SPARE not in replayed(predicted=predicted, weeks=1).loc[2, "squad"]
    assert SPARE in replayed(predicted=predicted, weeks=2).loc[2, "squad"]


def test_only_predictions_from_this_deadline_count():
    # In gameweek 1 we expected a lot from the spare in gameweek 2, but not any more.
    old = {(1, 1, SPARE): 50}
    weeks = replayed(predicted=predictions(weeks=2, changes=old), weeks=1)
    assert SPARE not in weeks.loc[2, "squad"]


# --- nothing from the future ---

DECISIONS = ["squad", "captain", "bought", "sold", "extra", "free", "bank"]


def test_later_prices_clubs_and_results_do_not_change_a_decision():
    gameweeks = (1, 2, 3, 4)
    predicted = predictions(gameweeks, changes=WEAK_NOW)
    history = season(gameweeks)
    changed = history.copy()
    later = changed["gw"] > 2
    changed.loc[later, "value"] = 400
    changed.loc[later, "club"] = 7
    changed.loc[changed["gw"] >= 2, ["minutes", "total_points"]] = [0, 30]
    before = replayed(history, predicted).loc[:2, DECISIONS]
    # The new prices and clubs allow no legal squad later, so stop after gameweek 2.
    after = replay_season(changed, predicted, SEASON, 1, last=2).set_index("gw")
    pd.testing.assert_frame_equal(before, after[DECISIONS])


def test_later_predictions_do_not_change_a_decision():
    late = {(3, 0, n): 50 - n for n in range(len(POSITIONS))}
    before = replayed().loc[:2]
    after = replayed(predicted=predictions(changes=late)).loc[:2]
    pd.testing.assert_frame_equal(before, after)


def test_known_players_have_their_latest_price_and_club():
    changes = {(2, 5): {"value": 61, "club": 90}, (3, 5): {"value": 70, "club": 91}}
    history = season(changes=changes)
    row = known_players(history, SEASON, 2).set_index("player").loc[5]
    assert (row["value"], row["club"]) == (61, 90)


def test_known_players_say_nothing_about_results():
    known = known_players(season(), SEASON, 2)
    assert set(known) == {"player", "name", "position", "club", "value"}


def test_other_seasons_do_not_matter():
    other = season().assign(season="2022-23", value=900, club=1)
    history = pd.concat([season(), other], ignore_index=True)
    pd.testing.assert_frame_equal(replayed(history), replayed())


def test_says_when_predictions_are_missing():
    with pytest.raises(ValueError, match="No predictions"):
        replayed(predicted=predictions(gameweeks=(1, 3)))
