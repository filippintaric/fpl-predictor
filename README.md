# FPL predictor

[![Tests](https://github.com/filippintaric/fpl-predictor/actions/workflows/tests.yml/badge.svg)](https://github.com/filippintaric/fpl-predictor/actions/workflows/tests.yml)

A model that plays Fantasy Premier League (FPL): it predicts how many points each player
will score, picks a squad, and makes one transfer a week. Tested on two whole seasons it had
never been scored on, it was clearly better than the average manager:

| Season points | 2024-25 | 2025-26 |
|---|---|---|
| **The model** | **2,289** | **2,084** |
| Same optimiser with a simple prediction (average of the last 10 matches) | 2,067 | 1,925 |
| FPL's average manager | 2,008 | 1,895 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/final_test_dark.svg">
  <img src="results/final_test_light.svg" alt="Two line charts of the points ahead of the average manager, week by week. The model ends 281 points ahead in 2024-25 and 189 ahead in 2025-26. The same optimiser with the last 10 matches ends 59 and 30 ahead.">
</picture>

In 2025-26, most of the lead came late: 145 of the 189 points in the last 11 gameweeks.

**FPL in one minute:** you pick 15 real Premier League players for £100m. They earn points for
what they do in real matches, such as goals, assists and clean sheets. Every gameweek you choose
the 11 who count and a captain, whose points count double. You get one free transfer a week.

## Can you trust the result?

- **No information from the future.** Every prediction uses only what was known before that
  gameweek's deadline: results, prices, injuries and the calendar. Tests turn everything later
  into nonsense and check that no decision changes.
- **Tested once.** All choices were made on the seasons 2017-18 to 2023-24. The settings and the
  rules of the test were [pushed to GitHub](https://github.com/filippintaric/fpl-predictor/commit/841ba65)
  before the two test seasons were opened. Nothing was changed afterwards.
- **Not just a lucky week.** If we draw the gameweeks again at random 2,000 times, the model beats
  the average manager in at least 99% of the draws, and the simple prediction in at least 97%.
- **Counted twice.** Separately written code gets the same totals.

**What it doesn't show:** two seasons are still few, and the next one can turn out worse. The
model beats the *average* manager, but the overall winners had about 500 points more. It
doesn't use chips (one-off boosts), while real managers can. More in
[the final test](docs/FINAL_TEST.md).

## How it works

1. **Will they play?** Gradient boosting predicts the chance that a player doesn't play,
   plays 1-59 or plays 60+ minutes. It looks at recent minutes, injury status, position
   and price.
2. **How many points?** A linear regression uses those chances, recent points, price,
   position, home or away, and the opponent's league position. The next five gameweeks each have
   their own pair of models, because injured players come back.
3. **Which squad and transfers?** An optimiser (integer programming) picks the 15 players, the
   starting 11 and the captain with the most predicted points over five gameweeks, within
   FPL's rules for money, clubs, positions and transfers.
4. **What did it really score?** The replay plays the season week by week with one squad,
   including selling prices, saved transfers and automatic substitutions.

To predict a season, the models learn only from earlier seasons.

**Error of the predictions** for the next gameweek (RMSE, lower is better):

| | 2017-18 to 2023-24 | 2024-25 | 2025-26 |
|---|---|---|---|
| **Our model** | **2.098** | **1.902** | **1.906** |
| Average of the last 10 matches | 2.255 | 2.052 | 2.082 |

The first column has the seasons used for making choices, the other two the final test.

## What we learned

- **An input counts only if the player plays.** A weak opponent is worth over a point to a
  regular starter and almost nothing to someone on the bench. Multiplying inputs by the
  chance of playing made the simple model as good as gradient boosting (2.098 and 2.104).
- **An optimiser looks for mistakes.** It picks the players a model rates too high. With the
  last 10 matches it promised 81 points per gameweek and got 59. With our model it promised
  64 and got 64.
- **Paying for extra transfers wasn't worth it.** Looking five gameweeks ahead, the model paid
  98 points a season for transfers that brought about 32.

**What didn't work:**

- **Looking further ahead** scored less than looking one gameweek ahead, until we also stopped
  paying for extra transfers.
- **The own club's league position** added nothing.
- **Our own strength rating (Elo)** was as good as the league position, but not better.
- **The average of the last 5 matches**, the first idea for a baseline, was worse than a plain
  season average.

The rules for what counts as better were set before each comparison. They are in the
[decision log](docs/DECISIONS.md), with the options and numbers of every decision.

## Run it yourself

Needs [uv](https://docs.astral.sh/uv/). It installs the right Python version and the packages.

```bash
uv sync
```

```bash
uv run pytest
```

First build the two tables. Both commands stop with an error if a check fails.

| Command | What it does | Time |
|---|---|---|
| `uv run fpl-history` | Downloads ten seasons (44 MB) and builds one clean table | about a minute |
| `uv run fpl-injuries` | Downloads old injury news (about 60 MB) and keeps what was known before each deadline | a few minutes |

Then score the models:

| Command | What it does | Time |
|---|---|---|
| `uv run fpl-baseline` | Simple predictions | under a minute |
| `uv run fpl-minutes` | The minutes model, against the last 4 matches | about a minute |
| `uv run fpl-points` | The points model, against the last 10 matches | about a minute |
| `uv run fpl-squads` | A new squad for every past gameweek | about two minutes |
| `uv run fpl-replay` | Seven seasons, week by week, with transfers | about four minutes |
| `uv run fpl-final` | The final test, rehearsed on four earlier seasons | about four minutes |
| `uv run fpl-chart` | Draws the chart above from the result | a second |

The real final test has run, and `uv run fpl-final --open` refuses to run again while its
[result](results/final_test.csv) is there.

`data/` is not in git. The commands above download it again.

**Why isn't there a live version?** It was planned, but
[FPL's terms](https://fantasy.premierleague.com/en/help/terms) don't allow automated downloads
from the game. So the project ends with the final test on past seasons.

## Documents

- [Plan.md](Plan.md): what's done and what's next
- [docs/PRD.md](docs/PRD.md): what we're building and why
- [docs/TECH_SPEC.md](docs/TECH_SPEC.md): how it works
- [docs/DECISIONS.md](docs/DECISIONS.md): every decision, with its options and numbers
- [docs/FINAL_TEST.md](docs/FINAL_TEST.md): the final test, its rules and its result

## Data credit

Past seasons come from Vaastav Anand's
[FPL Historical Dataset](https://github.com/vaastav/Fantasy-Premier-League). The data
belongs to FPL and Understat, so this repo doesn't include it.

Missing injury news and the average manager's scores come from
[fplcache](https://github.com/randdalf/fplcache), an archive of FPL's own feed.
