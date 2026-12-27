import pandas as pd
import pytest

from fpl_predictor.history import clean_season, download, find_problems, read_csv

# Two clubs: number 1 is club code 100, number 2 is club code 200.
PLAYERS = pd.DataFrame(
    [
        {"id": 10, "code": 9010, "element_type": 1, "team": 1, "team_code": 100},
        {"id": 11, "code": 9011, "element_type": 3, "team": 1, "team_code": 100},
        {"id": 20, "code": 9020, "element_type": 4, "team": 2, "team_code": 200},
        {"id": 30, "code": 9030, "element_type": 5, "team": 2, "team_code": 200},
    ]
)
STATS = (
    "minutes total_points goals_scored assists clean_sheets goals_conceded own_goals "
    "penalties_saved penalties_missed yellow_cards red_cards saves bonus bps influence "
    "creativity threat ict_index value selected transfers_in transfers_out"
).split()


def row(element, *, home, fixture=1, gw=1, day=1, **changes):
    return {
        **dict.fromkeys(STATS, 0),
        "element": element, "name": f"Player {element}", "fixture": fixture, "GW": gw,
        "kickoff_time": f"2023-08-{day:02d}T14:00:00Z", "was_home": home,
        "opponent_team": 2 if home else 1, "team_h_score": 0.0, "team_a_score": 0.0,
        "xP": 3.5, **changes,
    }  # fmt: skip


def clean(*rows, season="2023-24"):
    return clean_season(season, pd.DataFrame(list(rows)), PLAYERS)


# --- reading ---


@pytest.mark.parametrize("encoding", ["utf-8", "cp1252"])
def test_reads_names_in_both_encodings_the_dataset_uses(tmp_path, encoding):
    path = tmp_path / "m.csv"
    path.write_bytes("name\nAbdoulaye Doucouré\n".encode(encoding))
    assert read_csv(path)["name"].tolist() == ["Abdoulaye Doucouré"]


# --- cleaning ---


def test_removes_the_empty_row_of_a_postponed_match():
    postponed = row(10, home=True, gw=1, team_h_score=None, team_a_score=None)
    replayed = row(10, home=True, gw=3, day=20, minutes=90)
    result = clean(postponed, replayed, row(20, home=False, gw=3, day=20))
    assert result.query("element == 10")["gw"].tolist() == [3]


def test_removes_managers():
    result = clean(row(10, home=True), row(20, home=False), row(30, home=False))
    assert result["element"].tolist() == [10, 20]


def test_removes_exact_duplicates():
    result = clean(row(10, home=True), row(10, home=True), row(20, home=False))
    assert result["element"].tolist() == [10, 20]


def test_uses_the_club_at_the_time_of_the_match():
    # Player 11 is listed at club 1 at the end of the season, but played this
    # match for club 2 (away). The list would leak a later transfer.
    result = clean(row(10, home=True), row(11, home=False)).set_index("element")
    assert result.loc[11, "club"] == 200
    assert result.loc[11, "opponent"] == 100


def test_adds_the_permanent_player_code_and_position():
    result = clean(row(10, home=True), row(20, home=False))
    assert result["player"].tolist() == [9010, 9020]
    assert result["position"].tolist() == ["GK", "FWD"]


def test_gives_the_score_from_each_clubs_own_side():
    score = {"team_h_score": 3.0, "team_a_score": 1.0}
    result = clean(row(10, home=True, **score), row(20, home=False, **score))
    assert result["club_goals"].tolist() == [3, 1]
    assert result["opponent_goals"].tolist() == [1, 3]


def test_drops_the_leaky_xp_column():
    assert "xP" not in clean(row(10, home=True), row(20, home=False))


def test_stats_a_season_did_not_record_are_empty_not_zero():
    result = clean(row(10, home=True), row(20, home=False))
    assert result["starts"].isna().all()


def test_fails_if_a_player_is_missing_from_the_player_list():
    with pytest.raises(ValueError, match="99"):
        clean(row(10, home=True), row(20, home=False), row(99, home=False))


# --- checking the result ---


def test_clean_data_has_no_problems():
    assert find_problems(clean(row(10, home=True), row(20, home=False))) == []


def test_reports_two_different_rows_for_one_player_and_match():
    history = clean(
        row(10, home=True), row(10, home=True, bps=5), row(20, home=False)
    )
    assert find_problems(history) == ["2023-24: 1 repeated player-match rows"]


def test_reports_points_that_do_not_match_the_stats():
    history = clean(row(10, home=True, total_points=7), row(20, home=False))
    assert find_problems(history) == ["2023-24: 1 rows whose points don't fit the stats"]


def test_reports_a_score_that_does_not_match_the_scorers():
    # 2-1: the home side has one goal and one own goal by the away side. The away
    # side's goal has no scorer.
    score = {"team_h_score": 2.0, "team_a_score": 1.0}
    history = clean(
        row(10, home=True, goals_scored=1, total_points=10, **score),
        row(20, home=False, own_goals=1, total_points=-2, **score),
    )
    assert "2023-24: 1 scores that don't fit the scorers" in find_problems(history)


def test_reports_a_match_played_after_the_next_gameweek_started():
    history = clean(
        row(10, home=True, gw=1, day=1),
        row(20, home=False, gw=1, day=1),
        row(10, home=True, gw=1, day=9, fixture=2),
        row(20, home=False, gw=1, day=9, fixture=2),
        row(10, home=True, gw=2, day=8, fixture=3),
        row(20, home=False, gw=2, day=8, fixture=3),
    )
    assert find_problems(history) == ["2023-24: gameweek 2 starts before 1 ends"]


# --- downloading ---


def test_downloads_only_what_is_missing(tmp_path):
    asked = []

    def fetch(url):
        asked.append(url)
        return b"new"

    existing = tmp_path / "2023-24" / "merged_gw.csv"
    existing.parent.mkdir()
    existing.write_bytes(b"old")

    download(tmp_path, fetch, seasons=["2023-24"])

    assert existing.read_bytes() == b"old"
    assert (tmp_path / "2023-24" / "players_raw.csv").read_bytes() == b"new"
    assert len(asked) == 1


def test_an_interrupted_download_leaves_no_file(tmp_path):
    def fetch(url):
        raise OSError("connection lost")

    with pytest.raises(OSError):
        download(tmp_path, fetch, seasons=["2023-24"])
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []
