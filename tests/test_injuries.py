import pandas as pd

from fpl_predictor.injuries import (
    deadlines,
    find_leaks,
    match_snapshots,
    read_snapshot,
    saved_times,
)


def utc(text):
    return pd.Timestamp(text, tz="UTC")


def commit(sha, committed, written=None):
    return {
        "sha": sha,
        "commit": {
            "committer": {"date": committed},
            "author": {"date": written or committed},
        },
    }


def weeks(*deadline_texts):
    return pd.DataFrame(
        {
            "season": "2023-24",
            "gw": range(1, len(deadline_texts) + 1),
            "deadline": [utc(text) for text in deadline_texts],
        }
    )


def matched(deadline_texts, *commits):
    result = match_snapshots(weeks(*deadline_texts), saved_times(list(commits)))
    return dict(zip(result["gw"], result["sha"]))


# --- deadlines ---


def test_deadline_is_90_minutes_before_the_first_match_of_the_gameweek():
    history = pd.DataFrame(
        {
            "season": "2023-24",
            "gw": [1, 1, 2],
            "kickoff": [
                utc("2023-08-12 14:00"),
                utc("2023-08-11 19:00"),
                utc("2023-08-18 18:45"),
            ],
        }
    )
    assert deadlines(history)["deadline"].tolist() == [
        utc("2023-08-11 17:30"),
        utc("2023-08-18 17:15"),
    ]


# --- when a snapshot was saved ---


def test_uses_the_later_of_the_two_times_git_records():
    saved = saved_times([commit("a", "2023-08-10T09:00:00Z", "2023-08-12T09:00:00Z")])
    assert saved["saved_at"].tolist() == [utc("2023-08-12 09:00")]


# --- which snapshot belongs to which gameweek ---

TWO_WEEKS = ("2023-08-11 17:30", "2023-08-18 17:15")


def test_takes_the_last_snapshot_before_the_deadline():
    early = commit("early", "2023-08-14T09:00:00Z")
    late = commit("late", "2023-08-17T09:00:00Z")
    assert matched(TWO_WEEKS, late, early) == {2: "late"}


def test_never_uses_a_snapshot_from_after_the_deadline():
    after = commit("after", "2023-08-18T17:16:00Z")
    assert matched(TWO_WEEKS, after) == {}


def test_a_snapshot_saved_exactly_at_the_deadline_is_too_late():
    exactly = commit("exactly", "2023-08-18T17:15:00Z")
    assert matched(TWO_WEEKS, exactly) == {}


def test_does_not_reuse_a_snapshot_from_before_the_previous_deadline():
    # Its "chance of playing next round" was about gameweek 1, not 2.
    old = commit("old", "2023-08-10T09:00:00Z")
    assert matched(TWO_WEEKS, old) == {1: "old"}


def test_reports_the_age_of_the_snapshot_in_hours():
    result = match_snapshots(
        weeks(*TWO_WEEKS), saved_times([commit("a", "2023-08-17T17:15:00Z")])
    )
    assert result["age_hours"].tolist() == [24.0]


# --- reading one snapshot ---

WEEK = {
    "season": "2023-24", "gw": 2, "deadline": utc("2023-08-18 17:15"),
    "saved_at": utc("2023-08-17 17:15"), "age_hours": 24.0, "sha": "a",
}  # fmt: skip
RAW = pd.DataFrame(
    {
        "code": [9010],
        "status": ["d"],
        "chance_of_playing_next_round": [75],
        "news": ["Knock - 75% chance of playing"],
        "news_added": ["2023-08-16T10:00:00Z"],
        "minutes": [90],
        "total_points": [6],
    }
)


def test_reads_status_and_chance_with_the_gameweek_it_was_known_for():
    row = read_snapshot(RAW, WEEK).iloc[0]
    assert (row["gw"], row["player"], row["status"]) == (2, 9010, "d")
    assert row["chance"] == 75
    assert row["age_hours"] == 24.0


def test_a_player_without_news_has_an_empty_chance():
    raw = RAW.assign(status="a", chance_of_playing_next_round="None")
    assert pd.isna(read_snapshot(raw, WEEK).iloc[0]["chance"])


# --- does the content itself contain later matches? ---

HISTORY = pd.DataFrame(
    {
        "season": "2023-24",
        "gw": [1, 2],
        "player": 9010,
        "minutes": [90, 45],
    }
)


def test_no_leak_when_the_snapshot_only_counts_earlier_matches():
    assert find_leaks(read_snapshot(RAW, WEEK), HISTORY) == []


def snapshot_and_history_of(players):
    """Many players, each with 90 minutes in gameweek 1 and 45 in gameweek 2."""
    codes = range(9000, 9000 + players)
    raw = pd.concat([RAW.assign(code=code) for code in codes], ignore_index=True)
    history = pd.concat([HISTORY.assign(player=code) for code in codes])
    return raw, history


def test_finds_a_snapshot_that_already_counts_the_gameweek_being_predicted():
    raw, history = snapshot_and_history_of(players=22)  # one match: 11 a side
    leaked = read_snapshot(raw.assign(minutes=135), WEEK)
    assert find_leaks(leaked, history) == [
        "2023-24 gameweek 2: snapshot counts minutes from after the deadline "
        "(22 players)"
    ]


def test_a_few_players_with_a_corrected_total_are_not_a_leak():
    raw, history = snapshot_and_history_of(players=22)
    raw.loc[0, "minutes"] = 93
    assert find_leaks(read_snapshot(raw, WEEK), history) == []


def test_finds_news_that_is_newer_than_the_deadline():
    raw = RAW.assign(news_added="2023-08-19T10:00:00Z")
    assert find_leaks(read_snapshot(raw, WEEK), HISTORY) == [
        "2023-24 gameweek 2: news from after the deadline (1 players)"
    ]
