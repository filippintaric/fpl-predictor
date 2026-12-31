# Tech spec: FPL predictor

How it works. What and why is in [PRD.md](PRD.md); progress is in
[Plan.md](../Plan.md).

Status: approved by Filip on 26 Dec 2026, updated as we learn more. Anything marked **proposed** is
Claude's suggestion and Filip hasn't decided it yet.

## 1. Overview

```
past seasons ──┐
old injury     ├─> one clean table ─> minutes model ─> points model ─> optimiser ─> squad,
snapshots ─────┤   (player, fixture)                                                 captain,
live feed ─────┘                                                                     transfers
                         └──────────── replay: the same path, week by week ────────────┘
```

The replay and the live tool run the same code. The only difference is the
deadline they're given.

## 2. The rule everything depends on

**To predict a gameweek, use only what was known before its deadline.**

- Results count as known only if the match belongs to an earlier gameweek and was
  played before this deadline.
- An injury snapshot counts only if it was saved before the deadline. For the live
  feed, the time is read after the download finishes, so it's never too early.
- A deadline is a cut-off: a snapshot taken exactly at it belongs to the next gameweek.
- We never split the data at random. That would train on March to predict January.

**How it's enforced:** every prediction method gets two tables from `evaluate.py`: the
past, and the upcoming matches with their results removed. The main test
(`tests/test_no_future.py`) changes every result after a deadline to nonsense and checks
that the predictions up to that gameweek stay identical.

**Banned column:** `xP` in the past data. The dataset's own README warns that it's
collected after the matches and may contain later information.

## 3. Data

| Source | What it gives | Where it's kept |
|---|---|---|
| fplcache, FPL's feed every 6 hours since April 2021 | Injury news for gameweeks without a snapshot, average manager's scores | `data/raw/fplcache/` |
| vaastav, `merged_gw.csv` | One row per player per match, 2016-17 to 2025-26 | `data/raw/vaastav/` |
| vaastav, `players_raw.csv` and its git history | Position, club, permanent player code, past injury status | `data/raw/vaastav/` |
| FPL live feed | Current status, news, prices, rules, deadlines | `data/raw/live/` |
| FPL API, results by gameweek | This season's results after gameweek 10 | To be checked in milestone 5 |

**Licence:** vaastav's code is under the MIT licence, but the licence file says the
data belongs to FPL and Understat. So `data/` stays out of git, and we publish only
code and results. The dataset gets credited in the README. fplcache is free to
use (The Unlicense), but the data in it is also FPL's, so it stays out of git too.

### The clean table

`uv run fpl-history` builds it: **253,509 rows, one per player per match**, also when
the player didn't play. Every season has 380 matches.

| Season | Rows | Players | Didn't play | Two-match weeks (player-weeks) | Starts, expected goals | Gameweeks with injury snapshot |
|---|---|---|---|---|---|---|
| 2016-17 | 23,679 | 683 | 56% | 573 | no | 0 of 38 |
| 2017-18 | 22,467 | 647 | 53% | 670 | no | 1 of 38 |
| 2018-19 | 21,790 | 624 | 52% | 656 | no | 37 of 38 |
| 2019-20 | 22,501 | 666 | 53% | 188 | no | 36 of 38 |
| 2020-21 | 24,365 | 713 | 57% | 1,437 | no | 36 of 38 |
| 2021-22 | 25,447 | 737 | 59% | 2,217 | no | 38 of 38 |
| 2022-23 | 26,505 | 778 | 57% | 1,548 | yes | 35 of 37 |
| 2023-24 | 29,725 | 865 | 62% | 983 | yes | 37 of 38 |
| 2024-25 | 27,283 | 784 | 58% | 364 | yes | 35 of 38 |
| 2025-26 | 29,747 | 841 | 61% | 409 | yes | 11 of 38 |

The snapshot column is explained under "Past injury status" below.

**What was wrong, and what we do about it**

| Problem | Where | Fix |
|---|---|---|
| Accented names in an older text encoding (cp1252) | First three seasons | Try UTF-8, then cp1252 |
| A postponed match appears twice, once without a score | 2019-20, 59 rows | Drop rows without a score |
| Managers listed as players | 2024-25, 322 rows | Drop them |
| One player's rows entered twice | 2025-26, 10 rows | Drop exact copies |
| The player list shows the club at the **end** of the season | All seasons, 85 to 458 rows each | Work out the club from the match itself |
| `element` numbers change every season | All seasons | Use the permanent `code`, called `player` in our table |
| Positions missing or spelled two ways (`GK`, `GKP`) | 2016-17 to 2019-20; 2021-22 | Take the position from the player list |

**Odd but correct:** 2019-20 jumps from gameweek 29 to 39 (Covid), and 2022-23 has
no gameweek 7.

**Scoring rules.** Points worked out from the match stats equal FPL's points on every
row of all ten seasons, so we know exactly when the rules changed:

- **2025-26:** 2 points for enough defensive actions (10 for defenders, 12 for
  midfielders and forwards). It adds 0.25 points per appearance on average: 0.42 for
  defenders, 0.22 for midfielders, 0.01 for forwards. Earlier seasons didn't record these
  actions, so we can't add the points to them afterwards.
- **2024-25:** a goalkeeper's goal went from 6 to 10 points. No goalkeeper has scored
  since, so the data can't confirm it. This season's feed does say 10.

**Checked on every run:** no repeated player-match rows, every row has a club, points
fit the stats, scores fit the scorers, and no gameweek starts before the previous one ends. The last one
matters because our rule treats "an earlier gameweek" as "already known".

### Past injury status

`uv run fpl-injuries` builds it from the git history of `players_raw.csv`: 176,531 rows,
one per player per usable gameweek, with status, chance of playing, news and the
snapshot's age.

A gameweek is **usable** if a snapshot was saved after the previous deadline and before
its own. That holds for **254 of 265 gameweeks from 2018-19 to 2024-25**, but only 11 of
38 in 2025-26. The typical age is 34 to 79 hours, depending on the season.

**Gaps filled later (decision 41).** 34 gameweeks without a usable snapshot now have one from
fplcache, saved 0.5 to 6 hours before the deadline: 1 at the end of 2020-21, 2 in 2022-23, 1 in
2023-24, 3 in 2024-25 and 27 in 2025-26. So every gameweek since 2021-22 has injury news. The
other snapshots stayed as they were. The table above shows the time before that.

The results in sections 5 to 7 were measured before the gaps were filled. With them filled, the
comparisons hardly change: points RMSE 2.098 (was 2.099), minutes log loss 0.504 (0.505), squads
64.2 points per gameweek (64.1). The order stays the same.

**How we know nothing later slipped in:**

- The save time is the later of the two times git records.
- The deadline is 90 minutes before the first match in every season. If an older season's
  real deadline was later, we may lose a snapshot, but never use a late one.
- The content agrees: every snapshot after a season's first gameweek counts the minutes
  of all earlier matches and none of the later ones, and no news is newer than the
  deadline. For first gameweeks we have only the save and news times.

Two players' totals differ from their match rows by a constant amount (3 and 17
minutes). That's a correction by FPL, not a leak.

**How much it tells us.** Players who played 60+ minutes in the previous gameweek,
tuning seasons only (one-off measurement, milestone 2 repeats it in code):

| Status | Player-gameweeks | Played | Played 60+ |
|---|---|---|---|
| Available | 42,115 | 91% | 80% |
| Doubtful | 866 | 57% | 47% |
| Suspended | 265 | 3% | 3% |
| Injured | 125 | 2% | 2% |
| Not eligible | 43 | 7% | 7% |

- The status is reliable, but it's rare for these players: about 3% have a warning.
- It explains about 790 of their 4,800 absences. The other 4,000 were listed as
  available. Likely reasons are rest, rotation and late injuries, but we can't tell yet.
- Older snapshots are hardly worse. "Available" regulars played 91% of the time with a
  snapshot under 24 hours old, and 90% with one over 4 days old.
- 1,313 of 171,360 player-gameweeks have no status: the player isn't in that
  snapshot, probably because FPL added them later.

**Not used:** later snapshots that show older news. An injury still listed weeks later
was a long one, so that would leak how long it lasted.

## 4. What we predict

- **One prediction per player per gameweek.** With two matches (a double gameweek)
  the points are added together. With none (a blank gameweek) the answer is 0.
- **Expected points**, meaning the average outcome, because the optimiser adds
  players' points together.

## 5. Models

### Baselines (milestone 1)

Both predict points per match. In a double gameweek the two predictions are added.

1. The player's average this season. Without a match yet, their position's average.
2. The average of their club's last 10 matches. **This is the score to beat.** Filip wrote
   it for 5 matches first; both are reported.
   - A match the player missed counts as 0.
   - Only this season and the last one count.
   - With fewer than 10 matches, each missing one counts as the position's average. A
     new signing with one match and 12 points gets 2 to 2.5, not 12.

**Results** on the tuning seasons, 165,062 predictions. The windows of 3 and 20 and
"always 0" are one-off measurements.

| Method | RMSE, all | MAE, all | RMSE, played | MAE, played |
|---|---|---|---|---|
| Season average | 2.277 | 1.251 | 3.197 | 2.137 |
| Last 3 | 2.398 | 1.248 | 3.415 | 2.341 |
| Last 5 | 2.307 | 1.239 | 3.265 | 2.232 |
| **Last 10** | 2.255 | 1.261 | 3.160 | 2.130 |
| Last 20 | 2.255 | 1.322 | 3.123 | 2.066 |
| Always 0 | 2.879 | 1.343 | 4.341 | 3.054 |

- **Five matches are too few.** Points in a single match are mostly luck, so a short
  average follows lucky and unlucky streaks. Ten or more are steadier.
- **The difference is small but real.** The season average has the lower RMSE in all
  seven seasons and in 70% of gameweeks. The 95% range for the difference in squared
  error (0.07 to 0.20) doesn't include 0.
- **Early in the season it's the other way round.** In gameweeks 1 to 3, the last 5 wins
  (2.505 against 2.718), because it can use last season.
- **MAE picks a different winner.** It ranks the last 5 first for all players, because it
  rewards predictions near 0 for the many who don't play.

### Expected minutes (milestone 2)

For each player and match, the model gives the chance of three outcomes: doesn't play,
plays 1-59 minutes, plays 60 or more. FPL gives 0, 1 or 2 points for exactly these, and
clean sheet points need 60 minutes.

**Why not a number of minutes:** the average is often something that seldom happens. Of
players who averaged 40-50 minutes over their last 10 matches, 44% played 60+ in the next
one, 35% didn't play, and only 20% played 1-59 minutes (tuning seasons).

**Inputs for the first version** (chosen by Filip):

| Input | What it is | Written by |
|---|---|---|
| Recent minutes | Share of the last 10 and of the last 3 matches played, the same with 60+ minutes, minutes in the last match | Filip |
| Opponent's league position (tried, not used for minutes) | From earlier results this season. Until a club has played 5 matches: last season's final position, or 19 if promoted | Filip (table), Claude (the rule) |
| Injury status | Status and chance of playing, or "unknown" without a snapshot | Claude |
| Price and position | As shown in FPL before the deadline | Claude |

- As in the baseline, missing matches count as the position's average.
- Price is safe to use: it equals the price in snapshots saved up to 12 hours before the
  deadline in 99.7% of 9,886 cases.
- League positions come from results only. Points taken away as a punishment are ignored,
  because they say nothing about how well a club plays. In 2023-24 that puts Everton 12th
  instead of 15th.
- The opponent's position hardly shows in minutes: 43-44% of players play, whoever the
  opponent is. It shows clearly in goals: 1.05 per match against the top 4, 1.70 against
  the bottom 4. So it will probably help the points model more.
- The snapshot's age is left out for now, because it hardly mattered (section 3).
- Each input is tested by leaving it out. It stays only if it helps.
- Left for later: days since the last match, and rivals for the same position.

**Learns from** all tuning seasons, also those without injury data.

**Measured with** log loss: minus the logarithm of the chance we gave to what happened.
The Brier score is reported next to it. A chance may never be exactly 0, because the log
loss would be infinite.

**Simple predictions tried** (tuning seasons, 172,800 player-matches). Each counts how often
the three outcomes happened in the player's last matches, plus one imaginary match with
the position's average, so no chance is 0:

| Prediction | Log loss | Brier score |
|---|---|---|
| Position's average only | 0.907 | 0.555 |
| Last 2 matches | 0.631 | 0.333 |
| Last 3 matches | 0.620 | 0.329 |
| **Last 4 matches: the score to beat** | **0.619** | **0.331** |
| Last 5 matches | 0.621 | 0.335 |
| Last 10 matches | 0.637 | 0.352 |
| Last 20 matches | 0.667 | 0.377 |

**First model: logistic regression** (scikit-learn, default settings). To predict a season, it learns from all earlier seasons. 2016-17 is only for
learning.

| | Log loss | Brier score |
|---|---|---|
| Last 4 matches | 0.619 | 0.331 |
| Logistic regression, first set of inputs | 0.526 | 0.292 |
| Logistic regression with the last 3 matches, without the opponent | 0.521 | 0.289 |
| **Now: gradient boosting**, same inputs | **0.505** | **0.281** |

The details below are for the first set of inputs:

- Better in every tuning season, from 0.584 against 0.638 in 2017-18 to 0.456 against
  0.567 in 2023-24.
- Half of the gain comes from players FPL lists as available. Players listed as
  unavailable give 12%: many of them have left the club, so they are easy to predict.
- The chances mostly come true: of players given 70-90% for 60+ minutes (82% on average),
  80% played 60+. Weak spot: above 50% for 1-59 minutes is too sure (3,155 rows, 58% on
  average, 48% true).

**Gradient boosting** (scikit-learn, default settings) replaced it by the rule set
beforehand: 0.016 lower (95% range 0.015 to 0.018) and better in all seven seasons.

- It combines inputs. Of regular starters listed as doubtful with a 25% chance, 10% played
  60+ minutes. It said 11%, logistic regression 29% (210 rows).
- Its chances are closer to what happened. Given 70-90% for 60+ minutes, 81% played 60+
  (82% predicted).
- Three other settings scored 0.503 to 0.505. We kept the defaults: the difference is
  small, and fewer choices means less luck.

**Which inputs help** (logistic regression, tuning seasons). The range is where the
difference lies in 95% of 2,000 random re-draws of the gameweeks:

| Change | Log loss | Difference | 95% range |
|---|---|---|---|
| All inputs | 0.5258 | | |
| Without recent minutes | 0.7291 | +0.2033 | 0.1961 to 0.2108 |
| Without injury status | 0.5568 | +0.0309 | 0.0283 to 0.0335 |
| Without the player's position | 0.5332 | +0.0074 | 0.0068 to 0.0080 |
| Without price | 0.5283 | +0.0025 | 0.0021 to 0.0028 |
| Without the opponent's league position | 0.5258 | 0.0000 | 0.0000 to 0.0000 |
| Shares over the last 3 matches, not 10 | 0.5321 | +0.0062 | 0.0048 to 0.0075 |
| Shares over the last 5 matches, not 10 | 0.5278 | +0.0019 | 0.0010 to 0.0029 |
| Shares over the last 3 **and** the last 10 | 0.5214 | -0.0045 | -0.0051 to -0.0038 |

`uv run fpl-minutes` prints the score to beat. For minutes, recent matches say more than for points, where 10 was the better length.

### Points (milestone 2)

**Linear regression** predicts the points in one match. `uv run fpl-points` prints the
comparison (tuning seasons, 165,062 player-gameweeks):

| | RMSE | MAE | RMSE, those who played | Real points of the 20 highest predictions |
|---|---|---|---|---|
| Last 10 matches | 2.255 | 1.261 | 3.160 | 4.55 |
| Linear regression, first version | 2.112 | 1.188 | 3.017 | 5.04 |
| Gradient boosting, same inputs | 2.104 | 1.126 | 3.019 | 5.03 |
| **Now: linear regression with inputs that count only if the player plays** | **2.099** | 1.130 | **3.012** | **5.09** |
| Gradient boosting, same inputs | 2.104 | **1.124** | 3.018 | 4.99 |

The first three points below are about the first version:

- **It beats the last 10 matches** by the rule set beforehand: lower in all seven seasons
  and in all 2,000 re-draws (0.135 to 0.152 lower in 95% of them).
- **Gradient boosting doesn't replace it.** It's 0.008 better, where the rule asks for
  0.01, and it's worse in 2017-18 and 2020-21. It does have the lower MAE, mostly because
  it's closer to 0 for players who don't play.
- High predictions come true better than before: above 5 points, the last 10 matches said
  6.5 on average and players scored 4.9. Linear regression said 6.1, and they scored 6.3.
- **Honest chances.** The chances of minutes come from a model that hadn't seen the result.
  2016-17 has no earlier season, so its gameweeks are split into five groups, each
  predicted by a model that learned from the others. That season is never scored.

**Which inputs help** (linear regression, tuning seasons, 2,000 re-draws of the
gameweeks). Rule set beforehand: an input stays if the RMSE is worse without it in at
least 95% of the re-draws.

| Change | RMSE | Difference | 95% range |
|---|---|---|---|
| All seven inputs | 2.1119 | | |
| Without the chances of minutes | 2.2096 | +0.0977 | 0.0915 to 0.1045 |
| Without price | 2.1232 | +0.0114 | 0.0088 to 0.0141 |
| Without recent points | 2.1175 | +0.0056 | 0.0043 to 0.0069 |
| Without the opponent's league position | 2.1171 | +0.0052 | 0.0040 to 0.0063 |
| Without home or away | 2.1133 | +0.0014 | 0.0003 to 0.0025 |
| Without the player's position | 2.1127 | +0.0008 | 0.0005 to 0.0011 |
| Without the own club's league position | 2.1119 | 0.0000 | -0.0001 to 0.0001 |

The own club doesn't help with a separate weight for each position either (2.1117).

**An input counts only if the player plays.** A weak opponent is worth nothing to someone
on the bench, but a linear model adds it anyway. So we tried each input multiplied by the
chance of 60+ minutes, next to the input itself (all without the own club):

| Multiplied by the chance of 60+ | RMSE | Better in |
|---|---|---|
| Nothing | 2.1119 | |
| Opponent and home | 2.1050 | 7 of 7 seasons |
| Recent points and price | 2.1055 | 7 of 7 |
| **All four** | **2.0988** | 7 of 7 |
| Gradient boosting, nothing multiplied | 2.1038 | |

**Tried, not used: our own strength rating (Elo).** Ratings as they were before each
gameweek, with the values fixed beforehand (decision 27):

| Strength of the opponent | RMSE | Better than the league position in |
|---|---|---|
| None | 2.1095 | |
| **League position** | **2.0988** | |
| Elo | 2.0982 | 69% of the re-draws, 4 of 7 seasons |
| Both | 2.0986 | 58%, 5 of 7 |

The rule asks for 95%, so the league position stays. Elo does worst in 2017-18, where the
model learns only from 2016-17, when all clubs still started at 1500.

**Estimated, no odds used: how much could bookmakers' odds help?** The stand-in is the
expected goals of both clubs, calculated from our own scores. The hindsight version also
uses the rest of the season, so it knows more about club strength than we could:

| Strength of the opponent | RMSE | Against now |
|---|---|---|
| League position (now) | 2.0988 | |
| Expected goals from the past 38 gameweeks, per position | 2.0979 | -0.0009 |
| Expected goals with hindsight, per position | 2.0942 | -0.0046 |

So we expect a small gain from odds, around 0.005. It's an estimate and not a limit: odds
also know about injuries and line-ups, which the stand-in doesn't.

Predicting goals, assists and clean sheets separately is an option for later.

**Inputs** (chosen by Filip): the three chances from the minutes model, average points in
the last 10 matches, league position of the player's own club and of the opponent, home
or away, position and price. The own club was dropped later, see below.

Players with 60+ minutes, average points per match on the tuning seasons:

| Position | Own club top 4 | Own club bottom 4 | Against top 4 | Against bottom 4 |
|---|---|---|---|---|
| Goalkeeper | 3.95 | 3.41 | 3.03 | 3.99 |
| Defender | 4.09 | 2.61 | 2.17 | 3.89 |
| Midfielder | 4.49 | 3.11 | 3.05 | 4.02 |
| Forward | 5.09 | 3.62 | 3.56 | 4.68 |

Left for later: threat and creativity, and expected goals (only from 2022-23).

## 6. How we measure

**Walk-forward:** train on everything before a gameweek, predict it, move one week
on, repeat. **Filip writes the split.**

| Seasons | Used for |
|---|---|
| 2016-17 to 2023-24 | Training and all tuning |
| 2024-25 | Final test: shows how much injury news helps |
| 2025-26 | Final test: shows results under today's scoring rules |
| 2026-27 | Live play |

The final-test seasons stay closed until milestone 4. That includes baseline scores:
milestone 1 reports the baseline on the tuning seasons only. During the final test
the model may retrain on weeks already played, but its settings can't change.

**Errors:**

- **RMSE is the main one.** It's lowest for a model that predicts the average outcome,
  which is what the optimiser needs.
- **MAE is reported too**, but it rewards predicting the middle outcome. More than half
  the rows are zeros, so a model that says "0" too often looks good.
- Both are shown for all players and for those who played. The second group is only
  known afterwards, so it's for reporting and never an input.

**Replay:** compared by points per gameweek, with an uncertainty range.

## 7. Optimiser (milestone 3)

Integer programming: the solver chooses yes or no for each player so that expected
points are highest and every rule holds. **Filip writes the rules.**

- **Squad:** 15 players, 2/5/5/3 by position, at most 3 per club, at most £100.0m.
- **Starting 11:** 1 goalkeeper, 3-5 defenders, 2-5 midfielders, 1-3 forwards.
- **Captain:** one of the 11, points doubled.
- **Transfers (milestone 4):** one free per week, up to five saved, 4 points for each
  extra. Selling returns only half of any price rise.

Checked on FPL's [official rules page](https://fantasy.premierleague.com/en/help/rules)
on 28 Dec 2026, and the squad numbers also against this season's feed.

**When a starter doesn't play,** meaning no minutes and no card:

- The reserve goalkeeper replaces the goalkeeper.
- Another starter is replaced by the first player on the bench who played and keeps the
  formation legal. So the order of the bench matters.
- If the captain plays no minutes, the vice-captain's points are doubled instead.

Substitutes come in by their prediction, best first, and the vice-captain is the starter
with the second-best prediction.

**In milestone 3** each gameweek gets a new squad from scratch for £100.0m at that week's
prices. That tests the rules and the predictions without transfers.

**The bench counts 10%** in the optimiser's goal (decision 29). Real points per gameweek
over the 265 tuning gameweeks, with substitutions:

| Bench counts | Real points | Against 10% | Scores more than 10% in | Bench players who played |
|---|---|---|---|---|
| 0% | 63.4 | -0.6 | 10% of the re-draws | 16% |
| **10%** | **64.1** | | | **85%** |
| 20% | 63.7 | -0.3 | 17% | 91% |
| 30% | 63.6 | -0.5 | 10% | 94% |

10% has the best average, but the differences are too small to be sure: 95% of the re-draws
put 0% between 1.6 points worse and 0.3 points better.

**Better predictions give better squads** (decision 30). Real points per gameweek, with the
same optimiser:

| Predictions from | 2017-18 | 2018-19 | 2019-20 | 2020-21 | 2021-22 | 2022-23 | 2023-24 | All |
|---|---|---|---|---|---|---|---|---|
| **Our model** | 62.0 | 63.4 | 60.8 | 61.4 | 67.8 | 68.2 | 64.8 | **64.1** |
| Last 10 matches | 59.6 | 55.4 | 53.5 | 61.1 | 61.6 | 60.2 | 60.4 | 58.8 |

Our model's squads score more in all 2,000 re-draws. Separately written code gives a lead
of 5.1 points, and 95% of its re-draws put it between 3.0 and 7.1. In 2020-21 the two are
about equal: the separate code puts the last 10 matches 0.2 points ahead there.

The two versions can choose different squads when several are equally good. The solver also
stops once it's within 0.01% of the best score.

The optimiser picks the players a model rates too high, so it shows how honest the
predictions are. For the starting 11 and the captain, the last 10 matches promised 81.1
points per gameweek and got 58.8. Our model promised 64.1 and got 64.1. What they
got includes substitutions; without them, our model got 62.4.

**Library:** PuLP, because its rules read almost like the sentences above, with the HiGHS
solver. The solver's yes or no for each player is a column of the pandas table, so a rule
is a filter and a sum.

### Season replay (milestone 4)

**What the data shows,** in the tuning seasons:

- Clubs have no match in 3.8% of the club-gameweeks, and two or more in 4.1%.
- Prices change rarely: 91% of the time they stay the same from one gameweek to the next.
- 115 times, a player moved between two Premier League clubs during a season. The limit of
  3 per club has to use the current club.

**The calendar can leak the future.** The data only has the final calendar, with matches
moved to the gameweek where they were really played. In January, nobody knew all of that.
But the match numbers follow the calendar from before the season: in six of the seven tuning
seasons, each block of ten numbers has all 20 clubs exactly once. About 4% of the matches in
those seasons were moved. In 2020-21 the numbers are
shifted by two matches after gameweek 1; with that shift, the calendar fits there too.

So the next gameweek uses the real calendar, which is known at the deadline. Later
gameweeks use the first calendar. That's a little less than a real manager knew.

**Predictions for later gameweeks.** Everything about the player stays as it is at the
deadline: club, price, form and injuries. Only the opponent and home or away change. Each
distance has its own pair of models (decision 33), which learned what usually happens that
many gameweeks after a deadline. RMSE for deadlines with five gameweeks left, for players
with a match in the next one:

| Gameweeks ahead | Next | 2nd | 3rd | 4th | 5th |
|---|---|---|---|---|---|
| **Separate models** | **2.10** | **2.15** | **2.20** | **2.23** | **2.24** |
| One model for all | 2.10 | 2.16 | 2.21 | 2.24 | 2.26 |
| Average of the last 10 matches | 2.27 | 2.27 | 2.30 | 2.33 | 2.34 |
| Always 0 | 2.87 | 2.80 | 2.82 | 2.83 | 2.83 |

For all players and the 2nd to 5th gameweek together, separate models are 0.014 better, and
better in all seven seasons. They know that players come back. Average points of players who
are out at the deadline:

| | Real, 2nd | Real, 5th | One model, 5th | Separate, 5th |
|---|---|---|---|---|
| Injured | 0.28 | 0.69 | 0.18 | 0.77 |
| Suspended | 1.53 | 1.94 | 0.39 | 2.01 |

**Transfers.** One squad of 15 for the next few gameweeks, with its own starting 11 and
captain for each of them. The goal is their predicted points together, minus 4 for each
extra transfer. Instead of the £100.0m limit, the bought players may cost at most the bank
plus the selling prices of the sold ones. Today's rules count for all seasons: one free
transfer a week, at most five saved.

**The replay** (`uv run fpl-replay`) has two separate parts. The first decides, and only gets what was known at the
deadline. The second counts the real points. First result, looking one gameweek ahead and
making every transfer that is expected to pay off that week:

| Season | Points | Without any transfers | Transfers | Of them, extra |
|---|---|---|---|---|
| 2017-18 | 2,056 | 1,566 | 48 | 11 |
| 2018-19 | 2,157 | 1,889 | 50 | 13 |
| 2019-20 | 2,102 | 1,832 | 41 | 4 |
| 2020-21 | 2,151 | 1,775 | 57 | 20 |
| 2021-22 | 2,184 | 1,771 | 67 | 30 |
| 2022-23 | 2,141 | 1,828 | 54 | 18 |
| 2023-24 | 2,250 | 1,867 | 46 | 9 |
| **Average** | **2,149** | **1,790** | **52** | **15** |

Checked with separate code that counts money, free transfers and FPL's limits again for all
265 gameweeks. Nonsense results, prices and injuries after a deadline didn't change any
decision before it.

**How far ahead (decision 34).** Looking further didn't help, so at first 1 gameweek stayed:

| Gameweeks ahead | 1 | 3 | 5 |
|---|---|---|---|
| **Points per season** | **2,149** | 2,114 | 2,119 |
| Better than 1 in | | 2 of 7 seasons | 1 of 7 seasons |
| Points before paying for extra transfers | 2,209 | 2,197 | 2,216 |
| Extra transfers per season | 15 | 21 | 24 |
| Gain per transfer, promised | 3.8 | 4.9 | 5.3 |
| Gain per transfer, real | 3.8 | 4.0 | 4.7 |

The gain is the bought player's points minus the sold player's, over the gameweeks looked at.
Looking further, the model promises more than it gets, and pays 4 points for extra transfers
that a free one could make a week later. Before those costs, all three are about equal. The
differences are small: in 2,000 re-draws of the gameweeks, 1 beats 3 in 86% and 5 in 81%.

**Now: never pay for an extra transfer, and look 5 gameweeks ahead (decision 35).** Points
per season:

| Gameweeks ahead | 1 | 3 | 5 |
|---|---|---|---|
| Pays for extra transfers | 2,149 | 2,114 | 2,119 |
| **Never pays** | 2,161 | 2,166 | **2,184** |
| Never paying beats 2,149 in | 5 of 7 seasons | 5 of 7 | 6 of 7 |

These numbers are from before decision 41. With the filled injury gaps, the chosen setting scores
2,188.

It's better than 2,149 in 84% of the re-draws, so it's likely but not certain. The model uses
its free transfer every week: it doesn't see any value in saving one.

What the replay leaves out:

- Chips, and the two times FPL gave everyone unlimited transfers: after the Covid break in
  2019-20 and at the World Cup in 2022-23.
- Players can only be bought once their club has played or has a match this gameweek. This
  matters in gameweek 1 of 2020-21, when four clubs had no match.
- In 2025-26, everyone got five free transfers in gameweek 16.
- Prices are the ones at the deadline. A real manager can also buy earlier in the week.

**The final test** (`uv run fpl-final`): its rules and all frozen settings are in
[FINAL_TEST.md](FINAL_TEST.md).

## 8. Live tool (milestone 5)

- One command prints the suggested squad, captain and transfers, and saves the
  prediction with a timestamp before the deadline, so the live record can't be
  changed afterwards.
- Filip creates the FPL account and enters the moves. The tool never logs in.
- The team starts mid-season, so it's compared by points per gameweek from its first
  week, not by overall rank.

## 9. Code layout

```
src/fpl_predictor/
  snapshot.py    save the live feed                       done
  history.py     download and clean past seasons          done
  scoring.py     FPL's scoring rules, to check the data    done
  injuries.py    past injury status before each deadline  done
  baseline.py    the two simple predictions (Filip)       done
  evaluate.py    walk-forward split (Filip) and errors    done
  features.py    model inputs (Filip)                     milestone 2
  league.py      league table before a deadline (Filip)   milestone 2
  minutes.py     chance of 0, 1-59 or 60+ minutes         milestone 2
  points.py      points per match                         milestone 2
  ahead.py       points for the next few gameweeks        milestone 4
  transfers.py   transfer rules (Filip)                   milestone 4
  replay.py      a whole season, week by week             milestone 4
  archive.py     FPL's old feeds: injuries, averages      milestone 4
  final.py       the final test                           milestone 4
  optimiser.py   squad rules (Filip)                      milestone 3
  lineup.py      what a squad really scored               milestone 3
  squads.py      compare squads from two predictions      milestone 3
  replay.py      play a past season week by week          milestone 4
tests/           one file per module
data/            not in git
```

**Tools:** Python 3.12 with `uv`, `pytest`, and pandas for tables. scikit-learn and
PuLP were added when their milestone started. No containers.

## 10. Decisions

All decisions, with their options and numbers, and the open questions are in
[DECISIONS.md](DECISIONS.md).
