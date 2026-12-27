"""Save one timestamped copy of FPL's live feed.

The feed shows only the present: who is injured or suspended right now. FPL
publishes no history of it, so a day we don't save is gone for good.

Run with: uv run fpl-snapshot
"""

import gzip
import json
import os
import sys
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

FEED_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT_FOLDER = PROJECT_ROOT / "data" / "raw" / "live"


def fetch_feed() -> bytes:
    """Download the feed. Raises an OSError if the site or network is down."""
    with urllib.request.urlopen(FEED_URL, timeout=30) as response:
        return response.read()


def parse_feed(raw: bytes) -> dict:
    """Turn the response into a dict, or raise ValueError if it isn't the feed."""
    try:
        feed = json.loads(raw)
    except ValueError as error:
        raise ValueError(f"response is not JSON: {raw[:80]!r}") from error

    for section in ("events", "elements"):  # FPL's names for gameweeks and players
        if not isinstance(feed, dict) or not feed.get(section):
            raise ValueError(f"feed has no {section!r}")
    return feed


def next_deadline(feed: dict, now: datetime) -> tuple[int, datetime] | None:
    """The first gameweek whose deadline is still ahead, or None after the season."""
    for event in feed["events"]:
        deadline = datetime.fromisoformat(event["deadline_time"])
        if deadline > now:
            return event["id"], deadline
    return None


def save_snapshot(raw: bytes, taken_at: datetime, folder: Path) -> Path:
    """Write the untouched response, compressed. Never replaces an existing file."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{taken_at.astimezone(UTC):%Y-%m-%dT%H%M%SZ}.json.gz"

    # Write under a temporary name first, so a crash can't leave half a snapshot
    # that looks complete. os.link then fails if the final name is already taken.
    temporary = path.with_suffix(".tmp")
    try:
        temporary.write_bytes(gzip.compress(raw))
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def take_snapshot(
    folder: Path, fetch: Callable[[], bytes], clock: Callable[[], datetime]
) -> tuple[Path, dict]:
    """Download, check, then save."""
    raw = fetch()
    taken_at = clock()  # after the download, so the label is never too early
    feed = parse_feed(raw)
    return save_snapshot(raw, taken_at, folder), feed


def main() -> None:
    try:
        path, feed = take_snapshot(
            SNAPSHOT_FOLDER, fetch=fetch_feed, clock=lambda: datetime.now(UTC)
        )
    except (OSError, ValueError) as error:
        sys.exit(f"No snapshot saved: {error}")

    print(f"Saved {len(feed['elements'])} players to {path}")
    upcoming = next_deadline(feed, datetime.now(UTC))
    if upcoming:
        gameweek, deadline = upcoming
        print(f"Next deadline: gameweek {gameweek}, {deadline:%Y-%m-%d %H:%M} UTC")
