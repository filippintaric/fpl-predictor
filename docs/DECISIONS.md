# Decision log

Every decision in this project: the question, the options, the numbers and what came out.
Major decisions have their own entry, smaller ones are in the table at the end. The numbers
are permanent, so other documents can say "decision 27".

**How we decide**

1. Write down the options and the rule **before** seeing any results.
2. Measure on the seven tuning seasons, 2017-18 to 2023-24. The two final-test seasons,
   2024-25 and 2025-26, stay closed.
3. The simpler version stays unless another one is clearly better.
4. Record the result, also when it's not what we hoped for.

**Three terms**

- **RMSE** and **log loss** measure how wrong predictions are. Lower is better.
- **Re-draws:** we draw the gameweeks again at random 2,000 times and compare again. If one
  version wins in 95% of the re-draws, its lead hardly depends on a few lucky weeks.

## Overview

| # | Question | Decision | Key number |
|---|---|---|---|
| [1](#1-what-does-version-1-include) | What does version 1 include? | Replay, no chips. Live play dropped later (44) | |
| [2](#2-which-seasons-are-the-final-test) | Which seasons are the final test? | 2024-25 and 2025-26, reported apart | opened once |
| [3](#3-who-writes-what) | Who writes what? | Filip writes the core parts | |
| [6](#6-may-we-use-the-xp-column) | May we use the `xP` column? | No | |
| [7](#7-which-club-did-a-player-play-for) | Which club did a player play for? | Work it out from the match | 85 to 458 wrong rows avoided per season |
| [36](#36-how-do-we-measure-errors-in-points) | How do we measure errors in points? | RMSE first, MAE next to it | |
| [14](#14-which-simple-prediction-must-we-beat) | Which simple prediction must we beat? | Last 10 matches | RMSE 2.255 |
| [15](#15-what-does-the-minutes-model-predict) | What does the minutes model predict? | The chance of 3 outcomes | |
| [19](#19-how-do-we-score-chances) | How do we score chances? | Log loss | |
| [20](#20-what-must-the-minutes-model-beat) | What must the minutes model beat? | Last 4 matches | log loss 0.619 |
| [22](#22-which-inputs-does-the-minutes-model-keep) | Which inputs does it keep? | Add the last 3 matches, drop the opponent | 0.526 to 0.521 |
| [23](#23-which-model-predicts-minutes) | Which model predicts minutes? | Gradient boosting | 0.521 to 0.505 |
| [25](#25-which-model-predicts-points) | Which model predicts points? | Linear regression | 2.255 to 2.112 |
| [26](#26-how-do-inputs-count-for-players-who-may-not-play) | How do inputs count for players who may not play? | Multiply by the chance of 60+ minutes | 2.112 to 2.099 |
| [27](#27-league-position-or-our-own-strength-rating) | League position or our own rating? | League position | 2.0988 against 2.0982 |
| [37](#37-do-we-use-bookmakers-odds) | Do we use bookmakers' odds? | Not without permission | about 0.005, estimated |
| [29](#29-how-much-does-the-bench-count) | How much does the bench count? | 10% | 64.1 points per gameweek |
| [30](#30-do-better-predictions-give-better-squads) | Do better predictions give better squads? | Yes | 64.1 against 58.8 |
| [31](#31-how-do-we-plan-transfers) | How do we plan transfers? | Look ahead, decide only this week | |
| [32](#32-which-calendar-may-the-replay-know) | Which calendar may the replay know? | The one from before the season | about 4% of matches moved |
| [33](#33-one-model-or-one-for-each-distance) | One model or one for each distance? | One for each | 0.014 lower |
| [34](#34-how-many-gameweeks-do-we-look-ahead) | How many gameweeks do we look ahead? | First 1, then 5 with decision 35 | 2,149 against 2,114 and 2,119 |
| [35](#35-do-we-pay-for-extra-transfers) | Do we pay for extra transfers? | Never, and look 5 ahead | 2,149 to 2,184 |
| [41](#41-how-do-we-fill-the-gaps-in-the-injury-news) | How do we fill the gaps in the injury news? | With an archive of FPL's own feed | 2025-26: from 11 to 38 of 38 gameweeks |
| [42](#42-how-do-we-handle-the-new-defensive-points) | How do we handle the new defensive points? | Estimate them apart | can't be tuned |
| [43](#43-when-do-we-say-the-model-did-well) | When do we say the model did well? | Three targets, in both seasons | 95% means "clearly" |
| [44](#44-do-we-play-the-current-season) | Do we play the current season? | No | FPL's terms, 28(d) and 29 |

## The project

### 1. What does version 1 include?

- **Options:** everything; replay only; predictions only; replay and live play without chips.
- **Decision:** replay and live play, no chips.
- **Why:** chips are one-off boosts and the hardest part to plan. Live play gives a record
  that nobody can tune afterwards.
- **Changed on 31 Dec:** live play was dropped, see [decision 44](#44-do-we-play-the-current-season).
- *Filip, 24 Dec*

### 2. Which seasons are the final test?

- **Options:** only 2025-26; both 2024-25 and 2025-26.
- **Decision:** both, reported apart, and opened only once, at the end.
- **Why:** each shows something else. 2024-25 has injury data for 35 of 38 gameweeks, but older
  scoring rules. 2025-26 has today's rules, but injury data for only 11 of 38. (Decision 41
  filled those gaps later.)
- *Filip, 24 Dec*

### 3. Who writes what?

- **Options:** Claude writes all; Filip writes most; Filip writes the core parts.
- **Decision:** Filip writes the baseline, the split by time, the main features and the
  optimiser's rules. Claude writes the rest, and Filip reviews it.
- **Why:** these are the parts interviewers ask about.
- *Filip, 24 Dec*

## The data

### 6. May we use the `xP` column?

- **Options:** use it from 2020-21; ban it.
- **Decision:** ban it.
- **Why:** it's FPL's own expected points, so it's tempting. But the dataset's README warns that
  it's collected after the matches and may contain later information.
- *Filip, 26 Dec*

### 7. Which club did a player play for?

- **Options:** take the club from the season's player list; work it out from each match.
- **Decision:** work it out from the match.
- **Why:** the list shows the club at the **end** of the season. It's wrong for 85 to 458 rows
  per season, and it gives away later transfers.
- *Claude, 26 Dec*

## The score to beat

### 36. How do we measure errors in points?

- **Options:** RMSE; MAE.
- **Decision:** RMSE is the main measure. MAE is reported next to it.
- **Why:** RMSE is lowest for a model that predicts the average outcome, and that's what the
  optimiser adds up. MAE rewards saying "0" too often, because more than half of the players
  don't play.
- *Claude, approved by Filip with the documents, 26 Dec*

### 14. Which simple prediction must we beat?

| Prediction | RMSE |
|---|---|
| Last 3 matches | 2.398 |
| Last 5 matches | 2.307 |
| Season average | 2.277 |
| **Last 10 matches** | **2.255** |
| Last 20 matches | 2.255 |

- **Decision:** the last 10 matches.
- **Why:** beating a weak baseline proves little. Points in one match are mostly luck, so five
  matches follow lucky streaks.
- **Surprise:** the last 5, our first idea, was worse than a plain season average.
- *Filip, 27 Dec*

## Predicting minutes

### 15. What does the minutes model predict?

- **Options:** a number of minutes; only 60+ or not; the chance of three outcomes (doesn't
  play, 1-59 minutes, 60 or more).
- **Decision:** the three chances.
- **Why:** FPL gives 0, 1 or 2 points for exactly these. An average number of minutes seldom
  happens: of players who averaged 40-50, only 20% played 1-59 minutes in the next match.
- *Filip, 27 Dec*

### 19. How do we score chances?

- **Options:** log loss; Brier score; how often the likeliest outcome was right.
- **Decision:** log loss, with the Brier score next to it.
- **Why:** it punishes being sure and wrong the most, and the models are trained on it.
- *Filip, 27 Dec*

### 20. What must the minutes model beat?

| Prediction | Log loss |
|---|---|
| Position's average only | 0.907 |
| Last 3 matches | 0.620 |
| **Last 4 matches, plus one average match** | **0.619** |
| Last 5 matches | 0.621 |
| Last 10 matches | 0.637 |

- **Decision:** the last 4 matches, plus one imaginary match with the position's average.
- **Why the average match:** without it, a chance could be 0, and then one surprise makes the
  log loss infinite. Filip suggested giving every outcome at least 1% instead. We tested it:
  0.713. With at least 8% it was 0.620.
- *Filip, 27 Dec*

### 22. Which inputs does the minutes model keep?

An input stays only if it helps. Log loss, starting from 0.526:

| Change | Difference |
|---|---|
| Without recent minutes | +0.203 |
| Without injury status | +0.031 |
| Without the opponent's league position | 0.000 |
| With the last 3 matches next to the last 10 | -0.005 |

- **Decision:** add the last 3 matches, drop the opponent.
- **Why:** the last 3 helped in all seven seasons. The opponent changed nothing: players play
  about as often against strong clubs as against weak ones.
- *Filip, 28 Dec*

### 23. Which model predicts minutes?

- **Rule, set beforehand:** gradient boosting replaces logistic regression only if its log loss
  is at least 0.005 lower and it's better in all seven seasons.
- **Result:** 0.505 against 0.521, so 0.016 lower, and better in all seven.
- **Decision:** gradient boosting.
- **Why it's better:** it combines inputs. Of regular starters listed as doubtful with a 25%
  chance, 10% played 60+ minutes. It said 11%, logistic regression 29%.
- *Filip, 28 Dec*

## Predicting points

### 25. Which model predicts points?

- **Rule, set beforehand:** a model beats the last 10 matches if its RMSE is lower in all seven
  seasons and in at least 95% of the re-draws. Gradient boosting replaces the simple model only
  if it's at least 0.01 lower, also in all seven.

| Model | RMSE | Real points of the 20 highest predictions |
|---|---|---|
| Last 10 matches | 2.255 | 4.55 |
| **Linear regression** | **2.112** | **5.04** |
| Gradient boosting | 2.104 | 5.03 |

- **Decision:** linear regression.
- **Why:** gradient boosting was only 0.008 better, and worse in two seasons. A linear model is
  much easier to explain.
- *Filip, 28 Dec*

### 26. How do inputs count for players who may not play?

- **Problem:** a weak opponent is worth nothing to someone on the bench, but a linear model
  adds it anyway.
- **Decision:** multiply opponent, home, recent points and price by the chance of 60+ minutes,
  next to the inputs themselves. Drop the position of the player's own club.

| Version | RMSE |
|---|---|
| Seven inputs as they are | 2.112 |
| Without the own club's position | 2.112 |
| Gradient boosting | 2.104 |
| **Linear regression with the four products** | **2.099** |

- **Surprise:** we expected the own club to help, but the other inputs already say the same.
  And with the right inputs, the simple model beat the stronger one.
- *Filip, 28 Dec*

### 27. League position or our own strength rating?

- **Rule, set beforehand:** our own rating (Elo) replaces the opponent's league position if the
  RMSE is lower in at least 95% of the re-draws. All its settings were fixed beforehand.
- **Result:** 2.0982 against 2.0988, better in only 69% of the re-draws and 4 of 7 seasons.
- **Decision:** the league position stays.
- **Why:** as good, but not better, and harder to explain.
- *Filip, 28 Dec*

### 37. Do we use bookmakers' odds?

- **Options:** use them now; ask the data's owner first; never use them.
- **Decision:** ask first. Until then, no odds, not even as a test.
- **Why:** the site's terms are unclear about training models. The gain is probably small: a
  stand-in from our own data points to an RMSE about 0.005 lower.
- **Still open:** permission from the data's owner.
- *Claude, agreed with Filip, 28 Dec*

## Choosing the squad

### 29. How much does the bench count?

- **Rule, set beforehand:** 10%, unless 0%, 20% or 30% scores more real points in at least 95%
  of the re-draws.

| Bench counts | Real points per gameweek | Better than 10% in |
|---|---|---|
| 0% | 63.4 | 10% of the re-draws |
| **10%** | **64.1** | |
| 20% | 63.7 | 17% |
| 30% | 63.6 | 10% |

- **Decision:** 10%.
- **Why:** a bench place was needed in about 12% of the past gameweeks. The differences are too
  small to be sure, so the starting value needed a reason of its own.
- *Filip, 30 Dec*

### 30. Do better predictions give better squads?

- **Rule, set beforehand:** yes, if our model's squads score more real points than the last 10
  matches in at least 95% of the re-draws, with the same optimiser and bench.
- **Result:** 64.1 against 58.8 points per gameweek, and better in all 2,000 re-draws.
- **Also learned:** the last 10 matches promised 81.1 and got 58.8. Our model promised 64.1 and
  got 64.1. An optimiser picks the players that are rated too high, so honest predictions
  matter.
- *Filip, 30 Dec*

## Transfers and the season replay

### 31. How do we plan transfers?

- **Options:** look only at the next gameweek; plan all future transfers in detail; look several
  gameweeks ahead, but decide only this week's transfers.
- **Decision:** the last one. Every week we decide again.
- **Why:** a transfer pays off over time, but later predictions are too uncertain for a detailed
  plan. Decisions 34 and 35 tested how far to look.
- *Filip, 30 Dec*

### 32. Which calendar may the replay know?

- **Options:** the final calendar in the data; the calendar from before the season.
- **Decision:** the next gameweek uses the real calendar, later ones the first calendar.
- **Why:** about 4% of matches were moved during a season. The final calendar shows that before
  anyone knew. The match numbers still follow the first calendar, so we can rebuild it.
- *Claude, approved by Filip, 30 Dec*

### 33. One model or one for each distance?

- **Rule, set beforehand:** separate models replace the single one if their RMSE for the 2nd to
  5th gameweek is at least 0.01 lower, and lower in all seven seasons.
- **Result:** 0.014 lower, and lower in all seven.
- **Decision:** a separate pair of models for each distance.
- **Why it's better:** players come back. Suspended players really scored 1.94 points in the 5th
  gameweek. The single model said 0.39, the separate ones 2.01.
- *Filip, 30 Dec*

### 34. How many gameweeks do we look ahead?

- **Rule, set beforehand:** 1, unless 3 or 5 scores more points per season on average and in at
  least 5 of the 7 seasons.

| Gameweeks ahead | 1 | 3 | 5 |
|---|---|---|---|
| **Points per season** | **2,149** | 2,114 | 2,119 |
| Better than 1 in | | 2 of 7 | 1 of 7 |
| Extra transfers per season | 15 | 21 | 24 |

- **Decision:** 1. Decision 35 changed this on the same day.
- **Surprise:** we expected looking ahead to help. But it paid for more extra transfers, 4 points
  each, and promised more than it got: 5.3 points per transfer over five gameweeks, and 4.7 in
  reality.
- *Filip, 31 Dec*

### 35. Do we pay for extra transfers?

- **Rule, set beforehand:** never paying replaces decision 34 if, with 1, 3 or 5 gameweeks ahead,
  it scores more than 2,149 on average and more in at least 5 of the 7 seasons. If several do,
  the highest average wins. These are the last versions we try.

| Season | Pays, 1 ahead (before) | Never, 1 ahead | Never, 3 ahead | Never, 5 ahead |
|---|---|---|---|---|
| 2017-18 | 2,056 | 2,142 | 2,189 | **2,207** |
| 2018-19 | 2,157 | 2,190 | 2,077 | **2,206** |
| 2019-20 | 2,102 | 2,031 | **2,167** | **2,167** |
| 2020-21 | 2,151 | **2,158** | 2,036 | 1,961 |
| 2021-22 | 2,184 | **2,355** | 2,214 | 2,193 |
| 2022-23 | 2,141 | 1,994 | **2,207** | 2,163 |
| 2023-24 | 2,250 | 2,260 | 2,274 | **2,390** |
| **Average** | 2,149 | 2,161 | 2,166 | **2,184** |
| Better in | | 5 of 7 | 5 of 7 | 6 of 7 |

- **Decision:** never pay, and look 5 gameweeks ahead.
- **Why it's better:** looking 5 ahead, the model paid for 24 extra transfers a season. Together
  they brought about 32 points and cost 98.
- **How sure are we:** not very. It's better in 84% of the re-draws, and the best of six versions
  is always partly lucky. 2020-21 was 190 points worse. The final test went well, but it
  tests the whole model and not this setting alone.
- *Filip, 31 Dec*

## The final test

All settings and the rules of the test are in [FINAL_TEST.md](FINAL_TEST.md).

### 41. How do we fill the gaps in the injury news?

- **Problem:** we had injury news for only 11 of 38 gameweeks in 2025-26. A test like that says
  little about live play, where the news is always fresh.
- **Options:** leave the gaps; use an archive of FPL's own feed, saved every 6 hours since April
  2021 ([fplcache](https://github.com/randdalf/fplcache), free to use).
- **Decision:** fill only the missing gameweeks, with the last file before each deadline.
- **Result:** all 34 gaps since the end of 2020-21 are filled, with news at most 6 hours old. The
  same checks as before found no later information.
- *Filip, 31 Dec*

### 42. How do we handle the new defensive points?

- **Problem:** since 2025-26, a player gets 2 points for enough tackles, blocks and so on. Older
  seasons never recorded this, so the model can't learn it from them.
- **Options:** do nothing; the same bonus for everyone in a position; a separate estimate per
  player.
- **Decision:** the models predict all other points. We add the player's defensive points per
  match with 60+ minutes, from their last 10 since the rule began, times the chance of 60+
  minutes. Missing matches count as the position's average so far.
- **Why:** some players collect these points nearly every week, others never. It uses the same
  "last 10" as decision 14, because there is no older season to tune anything on.
- **Weak spot:** in gameweek 1 of 2025-26 it adds nothing, because nothing is known yet.
- *Filip, 31 Dec*

### 43. When do we say the model did well?

- **Options:** only wins in at least 95% of the re-draws count; averages only; three targets, with
  the 95% deciding how sure we sound.
- **Decision:** three targets in each season: a lower RMSE than the last 10 matches, more points
  than a replay with the last 10, and more points than the average manager. In at least 95% of
  the re-draws we say "clearly better", otherwise "better, but could be luck".
- **Why:** one season has only 38 gameweeks, so even a good model can miss 95%. But we should say
  how sure we are.
- **Result:** "clearly better" on all three targets in both seasons
  ([numbers](FINAL_TEST.md#the-result)).
- *Filip, 31 Dec*

### 44. Do we play the current season?

- **Options:** ask the Premier League for permission; finish without live play; use this
  season's data from public archives.
- **Decision:** finish without live play.
- **Why:** FPL's [game terms](https://fantasy.premierleague.com/en/help/terms) don't allow
  automated systems to extract information from the game (28d), and using its data needs written
  consent (29). The archives hold the same data, so they wouldn't solve that.
- **Our mistake:** we saved the live feed from 24 to 31 December, automatically from the 27th,
  before reading the terms. The downloads have stopped, and the script is removed.
- **What we lose:** a record made before the matches, which nobody can tune afterwards. The final
  test comes closest, with its settings published first.
- **Still true:** the past seasons also hold FPL's data. The repo has only code and results.
- *Filip, 31 Dec*

## Smaller decisions

| # | Decision | Instead of | Why | Who, when |
|---|---|---|---|---|
| 4 | README on GitHub after milestone 1, web page after version 1 | README only; private | Something to show early | Filip, 24 Dec |
| 5 | Save FPL's live feed unchanged and compressed | Save chosen fields | Fields we don't need today may matter later; 186 KB a day | Claude, 24 Dec |
| 8 | Fix the dataset to one version | Always the newest | Same data every time, so results can be reproduced | Claude, 26 Dec |
| 9 | Use an injury snapshot only if it's newer than the previous deadline | Reuse older ones | "Chance of playing next round" would be about the wrong gameweek | Claude, 26 Dec |
| 10 | "Last matches" means the club's matches; missed ones count as 0 | The last ones the player played in | Missing matches is part of what we predict | Filip, 27 Dec |
| 11 | Too few matches: fill up with the position's average | Average what exists; always the position's average | One good match shouldn't give a huge prediction | Filip, 27 Dec |
| 12 | Last season counts, older ones don't | Start fresh; any season | Useful in August, while very old matches say little | Filip, 27 Dec |
| 13 | Save the live feed automatically at 10:00 and 18:00 | By hand | Missed days can't be recovered. Stopped on 31 Dec (44) | Filip, 27 Dec |
| 16 | First inputs for minutes: recent minutes, injury status, price, opponent's league position | Days of rest, rivals for the position (later) | Football knowledge first, then measure each one (decision 22) | Filip, 27 Dec |
| 17 | Learn from all seasons, with "unknown" injury status | Only from 2018-19 | The model must handle a missing status anyway: 27 of 38 gameweeks in 2025-26 | Filip, 27 Dec |
| 18 | Until a club has played 5 matches, last season's final position counts; promoted clubs get 19 | This season's table only | A table after one or two matches is mostly luck. The 5 is a guess that was never tested | Filip, 27 Dec |
| 21 | Models learn once per season, from all earlier seasons | Again every gameweek | Much faster, and they can't see the season they predict | Claude, approved by Filip, 27 Dec |
| 24 | Seven inputs for points: chances of minutes, recent points, own club's and opponent's league position, home, position, price | Also threat, creativity or expected goals | Football knowledge first, then measure each one (decision 26) | Filip, 28 Dec |
| 28 | HiGHS as the solver behind PuLP | CBC, the usual choice | PuLP 4 comes without a solver. HiGHS is 2 MB, CBC 77 MB | Filip, 30 Dec |
| 38 | Today's transfer rules count for all past seasons: one free a week, at most five saved | Each season's own rules | We want to know how the model does under the rules it will play with | Claude, 30 Dec |
| 39 | Publish code and results, never the raw data | Publish everything | The data belongs to FPL and Understat | Approved by Filip, 26 Dec |
| 40 | The model suggests moves, and Filip enters them by hand | Log in and act automatically | No login details in the project; FPL's terms haven't been checked for this. Dropped with live play (44) | Approved by Filip, 26 Dec |

## What's still open

| Question | Recommendation | Decide in |
|---|---|---|
| Do bookmakers' odds help? | Ask the owner of football-data.co.uk first. Only odds from before our deadline | Later, only with permission |
