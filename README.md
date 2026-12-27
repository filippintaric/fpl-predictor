# FPL predictor

A model that plays Fantasy Premier League (FPL): it predicts player points and
suggests a squad. Work in progress: so far it collects live data, builds
clean tables of past seasons and injuries, and scores simple baselines.

- [Plan.md](Plan.md): what's done and what's next
- [docs/PRD.md](docs/PRD.md): what we're building and why
- [docs/TECH_SPEC.md](docs/TECH_SPEC.md): how it works, and the decision log

## Results so far

The error when predicting each player's points for the next gameweek, using only what
was known before the deadline. Seasons 2017-18 to 2023-24, 165,062 predictions. Lower is
better.

| Baseline | RMSE, all | MAE, all | RMSE, played | MAE, played |
|---|---|---|---|---|
| **Average of the last 10 matches: the score to beat** | **2.255** | 1.261 | **3.160** | **2.130** |
| Player's average this season | 2.277 | 1.251 | 3.197 | 2.137 |
| Average of the last 5 matches | 2.307 | **1.239** | 3.265 | 2.232 |
| Always 0, for comparison | 2.879 | 1.343 | 4.341 | 3.054 |

"Played" covers only the 72,583 cases where the player got on the pitch. More than half
don't, so even "always 0" gets a decent MAE. That's why RMSE is the main measure. The
seasons 2024-25 and 2025-26 are kept closed for the final test.

## Setup

Needs [uv](https://docs.astral.sh/uv/). It installs the right Python version and
the packages.

```bash
uv sync
```

```bash
uv run pytest
```

## Score the baselines

```bash
uv run fpl-baseline
```

Needs the table of past seasons (next section). Takes about 30 seconds.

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
