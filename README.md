# FPL predictor

A model that plays Fantasy Premier League (FPL): it predicts how many points each player
will score, and picks the best squad that FPL's rules allow. Work in progress: weekly
transfers and the final test come next.

- [Plan.md](Plan.md): what's done and what's next
- [docs/PRD.md](docs/PRD.md): what we're building and why
- [docs/TECH_SPEC.md](docs/TECH_SPEC.md): how it works
- [docs/DECISIONS.md](docs/DECISIONS.md): every decision, with its options and numbers

## Results so far

**Predicting points.** The error when predicting each player's points for the next
gameweek, using only what was known before the deadline. Seasons 2017-18 to 2023-24,
165,062 predictions. Lower RMSE and MAE are better.

| | RMSE | MAE | Real points of the top 20 |
|---|---|---|---|
| **Our model** | **2.099** | **1.130** | **5.09** |
| Average of the last 10 matches: the score to beat | 2.255 | 1.261 | 4.55 |
| Always 0, for comparison | 2.879 | 1.343 | |

"Top 20" are the 20 players with the highest prediction in each gameweek, and what they
really scored on average. The model beats the last 10 matches in all seven seasons.

**Choosing a squad.** The same optimiser picks a squad with each set of predictions. These
are the real points it scored, substitutions included, in the same 265 gameweeks:

| Predictions from | Real points per gameweek |
|---|---|
| **Our model** | **64.1** |
| Average of the last 10 matches | 58.8 |

Our model's squads score clearly more in six of the seven seasons, and about the same in
2020-21. They also score more in all 2,000 random re-draws of the gameweeks. Each gameweek
gets a new squad from scratch, which real managers normally can't do, so don't compare these
points with theirs.

These seven seasons were also used to choose the inputs, so the numbers may be slightly too
good. The seasons 2024-25 and 2025-26 are kept closed for the final test.

## How it works

1. **Will they play?** Gradient boosting predicts the chance that a player doesn't play,
   plays 1-59 or plays 60+ minutes. It looks at recent minutes, injury status, position
   and price. Log loss 0.505, against 0.619 for the player's last 4 matches.
2. **How many points?** A linear regression uses those chances, recent points, price,
   position, home or away, and the opponent's league position.
3. **Which squad?** An optimiser (integer programming) picks 15 players, the starting 11
   and the captain with the most predicted points, within the £100m budget and FPL's other
   rules. The bench counts only 10%, because it's rarely needed.

To predict a season, both models learn only from earlier seasons.

**What we learned:**

- **An input counts only if the player plays.** A weak opponent is worth over a point to a
  regular starter and almost nothing to someone on the bench. Multiplying inputs by the
  chance of playing made the simple model as good as gradient boosting (2.099 and 2.104).
- **Recent minutes matter most** for predicting minutes. The opponent doesn't matter there.
- **An optimiser looks for mistakes.** It picks the players a model rates too high. With the
  last 10 matches it promised 81 points per gameweek and got 59. With our model it promised
  64 and got 64, substitutions included.
- **Tried, but not used:** the own club's league position added nothing, and our own
  strength rating (Elo) was as good as the league position, but not better.

The rules for what counts as better were set before each comparison. They are in the
[decision log](docs/DECISIONS.md), with all the numbers.

## Setup

Needs [uv](https://docs.astral.sh/uv/). It installs the right Python version and
the packages.

```bash
uv sync
```

```bash
uv run pytest
```

## Build the table of past seasons

```bash
uv run fpl-history
```

Downloads ten seasons (44 MB) the first time, then prints rows per season and checks
the data. It stops with an error if a check fails.

## Build the table of past injuries

```bash
uv run fpl-injuries
```

Downloads old versions of the player list (about 55 MB the first time) and keeps, for
each gameweek, the last one saved before the deadline. It stops with an error if a
snapshot contains later information.

## Score the models

Needs both tables above.

```bash
uv run fpl-points
```

Compares the points model with the last 10 matches, in total and per season. Takes about
a minute.

```bash
uv run fpl-minutes
```

The same for the minutes model, compared with the last 4 matches.

```bash
uv run fpl-squads
```

Picks a squad for every past gameweek with both sets of predictions, and compares their real
points. Takes about two minutes.

```bash
uv run fpl-baseline
```

Scores the simple baselines.

## Save today's live feed

```bash
uv run fpl-snapshot
```

Downloads FPL's public feed (prices, injuries, suspensions, news) and saves it,
unchanged, to `data/raw/live/<UTC time>.json.gz`. The feed only shows the present,
so a missed day can't be recovered.

`data/` is not in git. Everything there can be downloaded again **except
`data/raw/live/`**, which needs its own backup.

## Data credit

Past seasons come from Vaastav Anand's
[FPL Historical Dataset](https://github.com/vaastav/Fantasy-Premier-League). The data
belongs to FPL and Understat, so this repo doesn't include it.

Missing injury news and the average manager's scores come from
[fplcache](https://github.com/randdalf/fplcache), an archive of FPL's own feed.
