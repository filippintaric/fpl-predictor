# PRD: FPL predictor

What we're building and why. How it works is in [TECH_SPEC.md](TECH_SPEC.md);
progress is in [Plan.md](../Plan.md).

Status: approved by Filip on 26 Dec 2026.

## Goal

A model that plays Fantasy Premier League (FPL) well enough to test honestly,
built so that Filip can explain and defend every modelling choice in a data
science interview.

## The game in one minute

- You pick **15 real Premier League players** for at most £100.0m: 2 goalkeepers,
  5 defenders, 5 midfielders and 3 forwards, with at most 3 from one club.
- The season has **38 gameweeks**. Before each gameweek's **deadline** you choose
  the 11 who play and a **captain**, whose points count double.
- Players score for what they do in real matches: minutes, goals, assists, clean
  sheets, saves and, since 2025-26, defensive work. Cards and own goals cost points.
- You get **one free transfer** a week and can save up to five. Each extra
  transfer costs 4 points.
- **Line-ups come out after the deadline**, so you never know for sure who plays.
  This is what makes the prediction hard.
- **Chips** are one-off boosts, such as counting your substitutes' points.

## Who it's for

- **Filip**, who learns the modelling and uses the tool to play.
- **Interviewers**, who read the README and ask about the choices behind it.

## Version 1

Version 1 is finished when all of these are true:

1. It predicts each player's minutes and points for the next gameweek, using only
   information known before the deadline.
2. It picks a legal squad, starting 11 and captain, and suggests weekly transfers.
3. It has replayed the two final-test seasons (2024-25 and 2025-26) week by week.
4. It suggests moves for the live season, which Filip enters by hand.
5. The README shows the results, including what didn't work.

## How we'll know it works

| Question | Measure | Target |
|---|---|---|
| Are the predictions better than a simple average? | RMSE against the last-10-matches baseline, on both final-test seasons | Lower on both |
| Do better predictions give better squads? | Replay points against the same optimiser fed with baseline predictions | More points per gameweek |
| Does it beat ordinary managers? | Replay and live points per gameweek against FPL's average manager | Above average |
| Can we trust the numbers? | Tests for the no-future-information rule | All pass |

- The size of the improvement to aim for is set after the baseline is measured.
- One season is only 38 gameweeks and FPL is partly luck, so results are reported
  with their uncertainty.
- Missing a target is still a result, and the README will say so.

## Not in version 1

- **Chips.** They're the hardest part to plan. They come later, if at all.
- **Logging in to FPL or making moves automatically.** The model suggests, Filip acts.
- **A web page.** It comes after version 1.

## Constraints

- **Time:** mostly this holiday, with the live part starting in January.
- **Data rights:** the FPL data belongs to the Premier League, so the public repo
  holds code and results, never the raw data. See the tech spec for the licence.
- **Privacy:** no FPL login details anywhere in the project.
- **Who writes what:** Filip writes four core parts (the baseline, the time-based
  split, the main features and the optimiser's rules). Claude writes the rest, and
  Filip reviews every step.

## Showing it

1. **After milestone 1:** the GitHub README, with the data findings and the score to beat.
2. **After version 1:** a small web page with the weekly squad and how it has scored.

## Risks

| Risk | What we do about it |
|---|---|
| Future information leaks into training and the results look too good | One shared rule for "known before the deadline", with tests; suspicious columns are banned |
| Past injury data is typically 1.5 to 3 days old, but live data is fresh | Give the model the snapshot's age; measure results with and without injury data |
| Scoring rules changed between seasons | Report the two final-test seasons separately |
| The final-test seasons get looked at too often | They stay closed until milestone 4 and are then run once |
| Live results depend on luck, with about 18 gameweeks left | Judge the model mainly on the replays |
| Live snapshots exist only on one Mac | Keep a second copy of `data/raw/live/` |
