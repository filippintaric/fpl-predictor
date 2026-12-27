# Plan

Where things stand and what's next. Updated at the end of every step.
What and why: [PRD](docs/PRD.md). How: [tech spec](docs/TECH_SPEC.md).

**Last updated:** 27 Dec 2026

## Now

- **Current:** milestone 1, step 5 (publish the results).
- **Next:** agree on milestone 2 (minutes and points models).
- **Waiting for Filip:**
  - [ ] Review step 3: `injuries.py`
  - [ ] Decide which simple method the model must beat (tech spec, section 11)
  - [ ] Review the snapshot script (step 1)
  - [ ] Approve the public GitHub repo

## Milestones

| # | Milestone | Status | Done when |
|---|---|---|---|
| 1 | Trustworthy data and a baseline | In progress, 4 of 5 steps built | The results table shows the score to beat, and the README is on GitHub |
| 2 | Minutes and points models | Not started | RMSE beats the baseline on the tuning seasons |
| 3 | Squad optimiser | Not started | It picks a legal squad, 11 and captain for any gameweek |
| 4 | Transfers, replay and final test | Not started | Both final-test seasons are replayed once and reported |
| 5 | Live play | Not started | It suggests moves before each deadline and logs them |
| | **Version 1 finished** | | |
| 6 | Small web page | Later | The weekly squad and its score are online |
| 7 | Chips | Maybe | |

**Target:** first live squad for gameweek 21 (deadline 16 Jan 2027, 12:00 Zagreb
time), which leaves 18 gameweeks of live results. If we're late, we start at a later
gameweek and don't skip the final test.

## Milestone 1: trustworthy data and a baseline

Each step ends with Filip's review.

- [x] **Step 1. Setup and live snapshot** (built, waiting for review)
  - [x] `uv` project, tests, `.gitignore`, README with commands
  - [x] `fpl-snapshot` saves the live feed; snapshots so far: 24, 26 and 27 Dec
  - [x] Runs daily at 10:00 and 18:00 (log: `~/Library/Logs/fpl-snapshot.log`)
- [x] **Step 2. Past seasons**
  - [x] Download `merged_gw.csv` and `players_raw.csv` for 2016-17 to 2025-26
  - [x] Build one clean table and fix the known problems (tech spec, section 3)
  - [x] Check gaps, duplicates, double gameweeks and scoring-rule changes
  - [x] Report rows per season and findings
- [x] **Step 3. Past injury status** (built, waiting for review)
  - [x] Quick check: 254 of 265 gameweeks usable from 2018-19 to 2024-25
  - [x] Confirm with tested code, and check what's inside the old snapshots
  - [x] Measure how much the status tells us
- [x] **Step 4. Baselines and evaluation**
  - [x] Filip decides the open questions on "last 5 games"
  - [x] Evaluation loop, errors, season-average baseline
  - [x] Filip writes the last-5-games baseline and the walk-forward split
  - [x] Tests for the no-future-information rule
  - [x] MAE and RMSE for all players and for those who played
- [ ] **Step 5. Publish the results**
  - [x] Results table in the README, checked from a clean folder
  - [ ] Public GitHub repo (needs Filip's yes)
  - [ ] Agree on milestone 2

## Milestones 2 to 5, in outline

Each gets detailed steps when it starts.

- **2. Models:** features (Filip), minutes model with and without injury data, points
  model, comparison with the baseline.
- **3. Optimiser:** squad rules (Filip), starting 11, captain, checks on past gameweeks.
- **4. Replay:** transfers, week-by-week replay, then open the final-test seasons once.
- **5. Live:** this season's results from the FPL API, reading the FPL terms, one
  command for suggestions, a log of every prediction, a private league with friends.

## Log

| Date | What happened |
|---|---|
| 24 Dec 2026 | Project set up; first live snapshot saved (686 players); 13 tests pass |
| 24 Dec 2026 | Quick check: past injury status is usable for seven seasons |
| 24 Dec 2026 | PRD, tech spec and plan drafted; scope for version 1 decided |
| 26 Dec 2026 | Documents approved. Second snapshot saved, but 3 hours after the gameweek 17 deadline, so it counts for gameweek 18 |
| 26 Dec 2026 | Ten seasons loaded and checked: 253,509 clean rows; 55 tests pass |
| 27 Dec 2026 | Past injury status confirmed for 254 of 265 gameweeks (2018-19 to 2024-25), no later information found; 68 tests pass |
| 27 Dec 2026 | Snapshot job scheduled; "last 5 games" defined; tests ready for Filip's two functions |
| 27 Dec 2026 | Filip wrote both functions; 89 tests pass. RMSE: season average 2.277, last 5 matches 2.307 |
