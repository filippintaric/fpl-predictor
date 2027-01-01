# Plan

Where things stand and what's next. Updated at the end of every step.
What and why: [PRD](docs/PRD.md). How: [tech spec](docs/TECH_SPEC.md).
Why: [decision log](docs/DECISIONS.md).

**Last updated:** 1 Jan 2027

## Now

- **Current:** version 1 is finished, without live play.
- **Next:** nothing planned. A small web page with the results is possible.
- **Waiting for Filip:**
  - [ ] Review step 3: `injuries.py`
  - [ ] Review `ahead.py` (milestone 4, step 1)
  - [ ] Review `replay.py` (milestone 4, step 3)

## Milestones

| # | Milestone | Status | Done when |
|---|---|---|---|
| 1 | Trustworthy data and a baseline | Done, 27 Dec 2026 | The results table shows the score to beat, and the README is on GitHub |
| 2 | Minutes and points models | Done, 28 Dec 2026 | RMSE beats the baseline on the tuning seasons |
| 3 | Squad optimiser | Done, 30 Dec 2026 | It picks a legal squad, 11 and captain for any gameweek |
| 4 | Transfers, replay and final test | Done, 31 Dec 2026 | Both final-test seasons are replayed once and reported |
| 5 | Live play | Dropped, 31 Dec 2026 | FPL's terms don't allow automated downloads |
| | **Version 1 finished** | **31 Dec 2026** | |
| 6 | Small web page | Later | The results are online |
| 7 | Chips | Maybe | |

## Milestone 1: trustworthy data and a baseline

Each step ends with Filip's review.

- [x] **Step 1. Setup and live snapshot** (built, waiting for review)
  - [x] `uv` project, tests, `.gitignore`, README with commands
  - [x] `fpl-snapshot` saves the live feed; snapshots so far: 24, 26 and 27 Dec
  - [x] Ran daily at 10:00 and 18:00. Stopped and removed on 31 Dec 2026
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
- [x] **Step 5. Publish the results**
  - [x] Results table in the README, checked from a clean folder
  - [x] Public GitHub repo
  - [x] Agree on milestone 2

## Milestone 2: minutes and points models

Each step ends with Filip's review. Work happens on the branch `minutes-model`.

- [x] **Step 1. Inputs from recent minutes, injuries and price**
  - [x] Filip decides what to predict and which inputs to use
  - [x] Check that past prices were known before the deadline
  - [x] Injury status, price and position as inputs
  - [x] Filip writes `recent_minutes`
- [x] **Step 2. Opponent's league position**
  - [x] Add match results to the clean table
  - [x] Rule for the first weeks: last season's position until 5 matches
  - [x] Filip writes the league table before each deadline (Claude finished the last two lines)
- [x] **Step 3. How to score predicted chances**
  - [x] Filip decides on the measure: log loss
  - [x] A simple prediction to beat, as in milestone 1: log loss 0.619
- [x] **Step 4. Minutes model**
  - [x] A simple model first: logistic regression, log loss 0.526
  - [x] A stronger model, compared with the simple one: gradient boosting, 0.505
  - [x] Try recent minutes over fewer than 10 matches
  - [x] Filip decides which inputs stay: add the last 3 matches, drop the opponent
  - [x] Filip adds the last 3 matches to `recent_minutes`: log loss 0.521
  - [x] Leave out each input in turn: does it help?
- [x] **Step 5. Points model**
  - [x] Filip chooses the inputs
  - [x] Filip writes `points_inputs`
  - [x] Collect the inputs for all seasons, with the chances from the minutes model
  - [x] A simple model first, then a stronger one: linear regression stays
  - [x] Leave out each input in turn
  - [x] Filip decides: drop the own club, multiply four inputs by the chance of playing
  - [x] Filip writes `if_playing` and drops the own club: RMSE 2.099
  - [x] Our own strength rating (Elo) instead of the league position? No: as good, not better
  - [x] Beat RMSE 2.255 on the tuning seasons: 2.099
- [x] **Step 6. Publish the results**
  - [x] README with both models
  - [x] Pull request on GitHub
  - [x] Filip read it and had it merged
- **Later:** bookmakers' odds, if the owner of the data agrees

## Milestone 3: squad optimiser

Each step ends with Filip's review. Work happens on the branch `squad-optimiser`.
Each gameweek gets a new squad from scratch. Transfers come in milestone 4.

- [x] **Step 1. The squad: 15 players**
  - [x] Check the rules on FPL's official page
  - [x] Check that a legal squad exists in all 265 past gameweeks
  - [x] Install PuLP and the HiGHS solver
  - [x] Tests and an empty function for the rules
  - [x] Filip writes the squad rules: positions, clubs, budget
  - [x] Check the squads of all 265 past gameweeks: legal, and as good as a separate solver finds
- [x] **Step 2. The starting 11 and the captain**
  - [x] Tests, an empty function, and the new goal: the starting 11 plus the captain again
  - [x] Filip writes the rules
  - [x] Check all 265 past squads with separate code: legal, and as good as a separate solver finds
- [x] **Step 3. What a squad really scored** (built, waiting for review)
  - [x] Automatic substitutions and the vice-captain
  - [x] Check with separately written code on all 265 past squads, and with random absences
- [x] **Step 4. How much should the bench count?**
  - [x] Filip decides: 10%, unless another value is clearly better
  - [x] Measure on the tuning seasons: 10% stays, 64.1 real points per gameweek
- [x] **Step 5. Do better predictions give better squads?**
  - [x] Same optimiser with our model and with the last 10 matches: 64.1 against 58.8 real points
- [x] **Step 6. Publish the results**
  - [x] README with the optimiser
  - [x] Pull request on GitHub
  - [x] Filip read it and had it merged

## Milestone 4: transfers, replay and final test

Each step ends with Filip's review. Work happens on the branch `season-replay`.
One squad lasts a whole season, like a real manager's. No chips.

- [x] **Step 1. Predict several gameweeks ahead**
  - [x] Check which calendar was known at the time: match numbers give the first one
  - [x] Filip decides: several gameweeks ahead, but only this week's transfers
  - [x] Predictions for later gameweeks, using only what was known before the deadline
  - [x] Separate models for each distance? Yes, by Filip's rule: 0.014 lower RMSE, better in all seven seasons
- [x] **Step 2. The rules for transfers**
  - [x] Selling prices, with half of any rise, and saved free transfers
  - [x] Tests, an empty function, and the goal over several gameweeks
  - [x] Filip writes the transfer rules for the optimiser
- [x] **Step 3. Replay a season, week by week** (`uv run fpl-replay`)
  - [x] Test that the replay never sees later results, prices or fixtures
- [x] **Step 4. Choose the settings on the tuning seasons**
  - [x] How far ahead, when paying for extra transfers: 1 gameweek. 3 and 5 scored about 30 points less
  - [x] Never paying for extra transfers is better, and then 5 gameweeks ahead is best: 2,184 points
- [x] **Step 5. Get ready for the final test**
  - [x] Defensive points, which are new in 2025-26: estimated apart
  - [x] The average manager's scores: found in an archive, with the missing injury news
  - [x] Write down every setting; nothing changes after this: [FINAL_TEST.md](docs/FINAL_TEST.md)
  - [x] Rehearse on tuning seasons, and on the closed seasons with made-up results
- [x] **Step 6. The final test: open 2024-25 and 2025-26 once.** Clearly better on all three targets in both seasons
- [x] **Step 7. Publish the results**, whatever they are
  - [x] README with the final result and what didn't work
  - [x] Pull request on GitHub
  - [x] Filip read it and had it merged

## Milestone 5: live play (dropped)

- [x] Read the [game's terms](https://fantasy.premierleague.com/en/help/terms) and the
      [website's terms](https://www.premierleague.com/en/terms-and-conditions)
- [x] Filip decides: finish version 1 without live play ([decision 44](docs/DECISIONS.md#44-do-we-play-the-current-season))
- [x] Stop the automatic downloads and remove the script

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
| 27 Dec 2026 | First commit. Score to beat: last 10 matches, RMSE 2.255 |
| 27 Dec 2026 | Milestone 1 published on GitHub |
| 27 Dec 2026 | Milestone 2 started: predict three outcomes, first inputs chosen |
| 27 Dec 2026 | Filip wrote `recent_minutes`; 107 tests pass, and the baseline scores didn't change |
| 27 Dec 2026 | Match scores added; all 3,800 fit the scorers. Tests ready for `league_table` |
| 27 Dec 2026 | `league_table` works; 119 tests pass |
| 27 Dec 2026 | Log loss chosen for predicted chances. Best simple predictions: last 3 to 5 matches, about 0.62 |
| 27 Dec 2026 | Minutes model must beat the last 4 matches: log loss 0.619 |
| 27 Dec 2026 | Logistic regression beats it in all seven tuning seasons: 0.526 |
| 28 Dec 2026 | Recent minutes matter most for minutes, the opponent not at all. Scheduled snapshots confirmed |
| 28 Dec 2026 | Filip added the last 3 matches: log loss 0.521 |
| 28 Dec 2026 | Gradient boosting replaces logistic regression by Filip's rule: log loss 0.505 |
| 28 Dec 2026 | Seven inputs chosen for the points model; Filip wrote `points_inputs` |
| 28 Dec 2026 | Linear regression beats the baseline in all seven tuning seasons: RMSE 2.112 against 2.255 |
| 28 Dec 2026 | The own club's league position adds nothing. Multiplying inputs by the chance of 60+ minutes helps: 2.099 |
| 28 Dec 2026 | Filip wrote `if_playing`. The points model now scores 2.099 and beats gradient boosting |
| 28 Dec 2026 | Tried our own strength rating (Elo): as good as the league position, not better, so not used |
| 28 Dec 2026 | Milestone 2 published. Milestone 3 started: squad rules confirmed on FPL's official page |
| 30 Dec 2026 | Solver installed. Tests ready for Filip's `add_squad_rules` |
| 30 Dec 2026 | Filip wrote `add_squad_rules`: legal and best squads in all 265 past gameweeks; 175 tests pass |
| 30 Dec 2026 | Filip wrote `add_lineup_rules`: a legal 11 and captain in all 265 past gameweeks; 186 tests pass |
| 30 Dec 2026 | A squad's real points can be calculated, with automatic substitutions; 205 tests pass |
| 30 Dec 2026 | The bench counts 10% in the optimiser's goal: 64.1 real points per gameweek, against 63.4 with 0% |
| 30 Dec 2026 | Our model's squads score 64.1 real points per gameweek, against 58.8 with the last 10 matches |
| 30 Dec 2026 | Milestone 3 published. Milestone 4 started: transfers and the replay |
| 30 Dec 2026 | Predictions up to five gameweeks ahead: RMSE 2.10 for the next one, 2.26 for the fifth |
| 30 Dec 2026 | Each distance gets its own models: 2.24 for the fifth gameweek. They know that injured players come back |
| 31 Dec 2026 | Filip wrote the transfer rules. The first replay: 2,149 points per season on average, looking one gameweek ahead |
| 31 Dec 2026 | Looking 3 or 5 gameweeks ahead scored less (2,114 and 2,119), so 1 stays |
| 31 Dec 2026 | Never paying for extra transfers wins by Filip's rule, looking 5 gameweeks ahead: 2,184. Decision log moved to its own file |
| 31 Dec 2026 | Archive found: injury news for all of 2025-26, and average managers. Settings frozen. Rehearsal: better on all three targets in 3 of 4 tuning seasons |
| 31 Dec 2026 | **Final test:** 2,289 and 2,084 points, against 2,008 and 1,895 for the average manager. Clearly better on all three targets in both seasons |
| 31 Dec 2026 | Milestone 4 published |
| 31 Dec 2026 | Read FPL's terms: automated downloads aren't allowed, so live play waits for a decision |
| 31 Dec 2026 | Stopped the downloads and finished version 1 without live play |
| 1 Jan 2027 | Chart in the README, and the tests run on GitHub after every change |
