import gzip
import json
from datetime import UTC, datetime

import pytest

from fpl_predictor.snapshot import (
    next_deadline,
    parse_feed,
    save_snapshot,
    take_snapshot,
)

FEED = {
    "events": [
        {"id": 16, "deadline_time": "2026-12-19T11:00:00Z"},
        {"id": 17, "deadline_time": "2026-12-26T11:00:00Z"},
        {"id": 18, "deadline_time": "2026-12-30T18:00:00Z"},
    ],
    "elements": [{"id": 1, "status": "a"}, {"id": 2, "status": "i"}],
}
RAW = json.dumps(FEED).encode()
NOON = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)


# --- refusing a bad response ---


def test_accepts_a_feed_with_players_and_gameweeks():
    assert parse_feed(RAW) == FEED


def test_rejects_the_maintenance_page():
    with pytest.raises(ValueError, match="not JSON"):
        parse_feed(b"<html>The game is being updated.</html>")


@pytest.mark.parametrize("missing", ["events", "elements"])
def test_rejects_a_feed_with_an_empty_section(missing):
    raw = json.dumps({**FEED, missing: []}).encode()
    with pytest.raises(ValueError, match=missing):
        parse_feed(raw)


def test_rejects_json_that_is_not_a_feed():
    with pytest.raises(ValueError, match="events"):
        parse_feed(b'"The game is being updated."')


# --- finding the deadline a snapshot belongs to ---


def test_next_deadline_is_the_first_one_still_ahead():
    assert next_deadline(FEED, NOON) == (17, datetime(2026, 12, 26, 11, tzinfo=UTC))


def test_a_snapshot_taken_exactly_at_a_deadline_belongs_to_the_next_gameweek():
    gameweek, _ = next_deadline(FEED, datetime(2026, 12, 26, 11, tzinfo=UTC))
    assert gameweek == 18


def test_no_next_deadline_after_the_season():
    assert next_deadline(FEED, datetime(2027, 6, 1, tzinfo=UTC)) is None


# --- saving ---


def test_saves_the_exact_bytes_under_a_utc_timestamp(tmp_path):
    path = save_snapshot(RAW, NOON, tmp_path / "live")
    assert path.name == "2026-12-24T120000Z.json.gz"
    assert gzip.decompress(path.read_bytes()) == RAW


def test_never_overwrites_an_earlier_snapshot(tmp_path):
    path = save_snapshot(RAW, NOON, tmp_path)
    with pytest.raises(FileExistsError):
        save_snapshot(b"something else", NOON, tmp_path)
    assert gzip.decompress(path.read_bytes()) == RAW


def test_leaves_no_temporary_files_behind(tmp_path):
    path = save_snapshot(RAW, NOON, tmp_path)
    assert list(tmp_path.iterdir()) == [path]


# --- the whole run ---


def test_timestamp_is_read_after_the_download_finishes(tmp_path):
    # A slow download that starts before a deadline and ends after it must not
    # be labelled as information from before the deadline.
    now = [datetime(2026, 12, 26, 10, 59, 59, tzinfo=UTC)]

    def slow_fetch():
        now[0] = datetime(2026, 12, 26, 11, 0, 5, tzinfo=UTC)
        return RAW

    path, _ = take_snapshot(tmp_path, fetch=slow_fetch, clock=lambda: now[0])
    assert path.name == "2026-12-26T110005Z.json.gz"


def test_a_bad_response_saves_nothing(tmp_path):
    with pytest.raises(ValueError):
        take_snapshot(tmp_path, fetch=lambda: b"oops", clock=lambda: NOON)
    assert list(tmp_path.iterdir()) == []
