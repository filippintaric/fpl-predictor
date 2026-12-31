# The final test

Two seasons the model has never been scored on: **2024-25** and **2025-26**. The test runs
once, with the settings on this page. Filip approved them on 31 Dec 2026, before the test.

**The promise:** after `uv run fpl-final --open`, no setting changes because of the result. We
publish the result whatever it is. If we improve the model later, that's a new version, and
these two seasons can't test it any more.

## The three targets

In each of the two seasons:

| # | Question | Measure | Compared with |
|---|---|---|---|
| 1 | Are the predictions good? | RMSE for the next gameweek, all players | The average of the last 10 matches |
| 2 | Do they give better squads? | Points in the replay | The same replay with the last-10 predictions |
| 3 | Does it beat ordinary managers? | Points in the replay | FPL's average manager |

What we say about each, agreed beforehand (decision 43):

| Result | We say |
|---|---|
| Better, also in at least 95% of 2,000 re-draws of the gameweeks | "clearly better" |
| Better, but in fewer re-draws | "better, but could be luck" |
| Not better | "not better" |

**The model did well if it's better on all three targets in both seasons.**

## Frozen settings

`tests/test_frozen.py` fails if one of these changes.

| Part | Setting |
|---|---|
| Learning | Once per season, from all earlier seasons. So 2025-26 also learns from 2024-25 |
| Minutes model | Gradient boosting, default settings, `random_state=0` |
| Its inputs | Shares of the last 10 and last 3 matches played and with 60+ minutes, minutes in the last match, price, chance of playing, status, position |
| Points model | Linear regression |
| Its inputs | Three chances of minutes, recent points (last 10), opponent's league position, home, position, price. Four of them also multiplied by the chance of 60+ minutes |
| League position | Last season's until a club has played 5 matches; promoted clubs get 19 |
| Defensive points | Average of the last 10 matches with 60+ minutes since 2025-26, filled up with the position's average, times the chance of 60+ minutes |
| Weeks ahead | 5, with a separate pair of models for each |
| Calendar | Next gameweek: the real one. Later ones: the one from before the season |
| Squad | 15 players for £100.0m, at most 3 per club, bench counts 10% |
| Transfers | One free per gameweek, at most five saved, never paid for |
| Last-10 replay | The same weeks, bench and transfer settings |

**Data:** fixed versions of both sources, in `history.py` and `archive.py`.

## The rehearsal

`uv run fpl-final` runs the same test on the four tuning seasons with known average scores. The
settings were chosen on these seasons, so the real test will probably look a bit worse.

| | 2020-21 | 2021-22 | 2022-23 | 2023-24 |
|---|---|---|---|---|
| RMSE: our model | 2.161 | 2.173 | 2.000 | 1.919 |
| RMSE: last 10 matches | 2.314 | 2.350 | 2.171 | 2.073 |
| Points: our model | 1,961 | 2,214 | 2,141 | 2,420 |
| Points: last 10 matches | 2,002 | 2,062 | 2,099 | 2,121 |
| Points: average manager | 1,914 | 1,923 | 2,026 | 2,003 |
| Better on all three targets | no | yes | yes | yes |

The closed seasons were also run with made-up results, to prove that nothing crashes.

## What makes the comparison unfair

- **Against us:** the average manager can play chips. In 2025-26 everyone also got five free
  transfers in gameweek 16. Our replay has neither.
- **For us:** the average manager includes people who stop playing during the season.
- **Neither:** our transfers use prices at the deadline.

## What we already knew about these seasons

- Data checks ran on all seasons: number of rows, scoring rules, gaps, clubs and calendar.
- From those checks we know how many defensive points there were on average in 2025-26. The
  model doesn't use that number: it starts at 0 and learns from gameweek to gameweek.
- No prediction for these seasons was ever compared with their results, not even a simple one.
