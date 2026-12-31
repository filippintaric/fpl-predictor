"""The settings of the final test, as written in docs/FINAL_TEST.md.

If a test here fails, a setting changed after the freeze on 31 Dec 2026. That's only fine
for a new version of the model, after the final test.
"""

from fpl_predictor import archive, final, history, league, minutes, optimiser, points
from fpl_predictor import replay, transfers


def test_the_two_models_and_their_inputs():
    assert minutes.INPUTS == [
        "played_share", "played_60_share", "played_share_3", "played_60_share_3",
        "last_minutes", "price", "chance", "status", "position",
    ]  # fmt: skip
    assert points.INPUTS == [
        "none", "under_60", "60_plus", "recent_points", "opponent_position", "home",
        "position", "price",
    ]  # fmt: skip
    assert points.IF_PLAYING == [
        "recent_points_if_playing", "price_if_playing", "opponent_position_if_playing",
        "home_if_playing",
    ]  # fmt: skip
    assert repr(minutes.gradient_boosting()[-1]) == (
        "HistGradientBoostingClassifier(random_state=0)"
    )
    assert repr(points.linear_regression()[-1]) == "LinearRegression()"


def test_the_league_table():
    assert (league.ENOUGH_MATCHES, league.PROMOTED) == (5, 19)


def test_the_squad_and_transfers():
    assert (optimiser.BUDGET, optimiser.MOST_PER_CLUB, optimiser.BENCH) == (100.0, 3, 0.1)
    assert (transfers.EXTRA_COSTS, transfers.MOST_FREE) == (4, 5)
    assert (replay.WEEKS, replay.NEVER_PAY) == (5, 1000)


def test_the_test_itself():
    assert final.FINAL_SEASONS == ["2024-25", "2025-26"]
    assert final.CLEARLY == 0.95


def test_the_versions_of_the_data():
    assert history.DATASET_VERSION == "7ca01d3821a68ced454cd1f2195be40ed697629b"
    assert archive.ARCHIVE_VERSION == "5194a2a745fc4508f885ace6d06fdf0395770b35"
