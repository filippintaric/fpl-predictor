"""Predict the next few gameweeks, using only what is known before one deadline."""

from collections.abc import Sequence

import pandas as pd
from sklearn.base import clone

from fpl_predictor import minutes, points
from fpl_predictor.baseline import last_10_average
from fpl_predictor.evaluate import (
    KNOWN_BEFORE_DEADLINE,
    walk_forward,
    with_last_season,
)
from fpl_predictor.features import defensive_rate, minutes_inputs, points_inputs

MATCHES_PER_WEEK = 10
# Matches that had no date yet in gameweek 1, so all later match numbers are lower.
MISSING_IN_WEEK_1 = {"2020-21": 2}


def first_calendar(history: pd.DataFrame) -> pd.DataFrame:
    """The calendar from before each season: one row per club per match.

    The data only has the final calendar, which already shows matches that were moved
    much later. But the match numbers still follow the first one, ten per gameweek.
    """
    calendar = history.drop_duplicates(["season", "fixture", "club"])[
        ["season", "fixture", "club", "opponent", "home"]
    ].copy()
    shift = calendar["season"].map(MISSING_IN_WEEK_1).fillna(0).astype(int)
    week = (calendar["fixture"] - 1 + shift) // MATCHES_PER_WEEK + 1
    # FPL's own numbers jump from 29 to 39 at the Covid break.
    after_covid = (calendar["season"] == "2019-20") & (week > 29)
    calendar["gw"] = week.where(~after_covid, week + 9)
    calendar = calendar[week <= 38]  # the matches without a date in 2020-21

    twice = calendar.duplicated(["season", "gw", "club"])
    if twice.any():
        seasons = sorted(calendar.loc[twice, "season"].unique())
        raise ValueError(f"Match numbers don't follow the first calendar: {seasons}")
    return calendar


def matches_ahead(
    past: pd.DataFrame, upcoming: pd.DataFrame, calendar: pd.DataFrame, weeks: int
) -> pd.DataFrame:
    """Each club's matches in the next `weeks` gameweeks, as known at the deadline.

    `ahead` is 0 for the next gameweek, 1 for the one after it, and so on. The next
    gameweek comes from the real calendar and the later ones from the first calendar.
    """
    season, gw = upcoming["season"].iloc[0], upcoming["gw"].iloc[0]
    columns = ["fixture", "club", "opponent", "home"]

    now = upcoming.drop_duplicates(["fixture", "club"])[columns]
    seen = pd.concat([past.loc[past["season"] == season, "fixture"], now["fixture"]])
    later = calendar[(calendar["season"] == season) & (calendar["gw"] > gw)]
    later_weeks = sorted(later["gw"].unique())[: weeks - 1]
    later = later[~later["fixture"].isin(seen)]
    parts = [now.assign(ahead=0, match_gw=gw)] + [
        later.loc[later["gw"] == week, columns].assign(ahead=ahead, match_gw=week)
        for ahead, week in enumerate(later_weeks, start=1)
    ]
    return pd.concat(parts, ignore_index=True)


def players_ahead(
    past: pd.DataFrame, upcoming: pd.DataFrame, calendar: pd.DataFrame, weeks: int
) -> pd.DataFrame:
    """Every player with every match in the next few gameweeks: one row per match.

    The player's club and price are as they are now. `gw` is the gameweek of the
    deadline, `match_gw` of the match.
    """
    season, gw = upcoming["season"].iloc[0], upcoming["gw"].iloc[0]
    player = ["season", "gw", "player", "position", "club", "value"]
    # The last row we know. For players without a match now, it's an earlier one.
    players = pd.concat([past.loc[past["season"] == season, player], upcoming[player]])
    players = players.drop_duplicates("player", keep="last").assign(gw=gw)

    matches = matches_ahead(past, upcoming, calendar, weeks)
    return players.merge(matches, on="club").reset_index(drop=True)


def inputs_ahead(
    past: pd.DataFrame,
    upcoming: pd.DataFrame,
    injuries: pd.DataFrame,
    calendar: pd.DataFrame,
    weeks: int,
) -> pd.DataFrame:
    """The inputs of both models for the next few gameweeks: one row per player match.

    Everything about the player is as it is now, also form and injuries. Only the
    matches differ. `defensive_rate` is not an input: it's added to the prediction.
    """
    rows = players_ahead(past, upcoming, calendar, weeks)
    for_minutes = minutes_inputs(past, rows, injuries)
    for_points = points_inputs(past, rows)
    only_here = for_points.columns.difference(for_minutes.columns)
    labels = rows[["season", "gw", "player", "club", "fixture", "ahead", "match_gw"]]
    return (
        labels.join(for_minutes)
        .join(for_points[only_here])
        .assign(defensive_rate=defensive_rate(past, rows))
    )


def with_results(rows: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """The rows whose match was really played in its gameweek, with what happened.

    For learning only. Matches that were moved, and players who had left the club by
    then, say nothing about how players do that many weeks after a deadline.
    """
    results = history[
        ["season", "fixture", "player", "gw", "minutes", "total_points"]
    ].rename(columns={"gw": "match_gw"})
    keys = ["season", "fixture", "player", "match_gw"]
    # In the order of `history`, like the inputs in points.py. So for the next gameweek,
    # the models learn exactly the same.
    return results.merge(rows, on=keys, validate="1:m")


def predict_ahead(
    history: pd.DataFrame,
    injuries: pd.DataFrame,
    seasons: Sequence[str],
    weeks: int,
) -> pd.DataFrame:
    """Predicted points for the next `weeks` gameweeks, from every deadline.

    Each distance has its own two models. The ones for the third gameweek learned what
    usually happens in the third gameweek after a deadline, so they know that injured
    players come back. All models learn from earlier seasons only.

    Older seasons have no defensive points, so the models predict all other points. The
    defensive ones are estimated apart and added at the end.

    One row per deadline (`gw`), player and later gameweek (`match_gw`). Players without
    a match in a gameweek have no row for it.
    """
    history = history.assign(
        total_points=history["total_points"] - history["defensive_points"]
    )
    calendar = first_calendar(history)
    rows = pd.concat(
        [
            inputs_ahead(
                past,
                upcoming[[c for c in KNOWN_BEFORE_DEADLINE if c in upcoming]],
                injuries,
                calendar,
                weeks,
            )
            for season in sorted(history["season"].unique())
            if season <= max(seasons)
            for past, upcoming in walk_forward(
                with_last_season(history, season), [season]
            )
            if not past.empty  # the very first gameweek
        ],
        ignore_index=True,
    )
    predicted = [
        _predict_distance(rows[rows["ahead"] == ahead], history, seasons)
        for ahead in range(weeks)
    ]
    # Two matches in one gameweek count together, as they do in FPL.
    keys = ["season", "gw", "ahead", "match_gw", "player"]
    return pd.concat(predicted).groupby(keys, as_index=False)["predicted"].sum()


def _predict_distance(
    rows: pd.DataFrame, history: pd.DataFrame, seasons: Sequence[str]
) -> pd.DataFrame:
    """Predict the matches at one distance, with models for that distance."""
    chances = minutes.gradient_boosting()
    learning = minutes.honest_chances(with_results(rows, history), chances)
    predicted = []
    for season in seasons:
        earlier = learning[learning["season"] < season]
        now = minutes.learn_and_predict(
            chances,
            earlier.drop(columns=minutes.OUTCOMES),
            rows[rows["season"] == season],
        )
        minutes.refuse_gaps(now, points.INPUTS)
        model = clone(points.linear_regression()).fit(
            points.if_playing(earlier), earlier["total_points"]
        )
        others = model.predict(points.if_playing(now))
        defensive = now["defensive_rate"] * now["60_plus"]
        predicted.append(now.assign(predicted=others + defensive))
    return pd.concat(predicted)


def last_10_ahead(
    history: pd.DataFrame, seasons: Sequence[str], weeks: int
) -> pd.DataFrame:
    """The score to beat for the next `weeks` gameweeks, in the form of `predict_ahead`.

    The average of the last 10 matches doesn't know the opponent, so a player gets the
    same points for every match.
    """
    calendar = first_calendar(history)
    tables = []
    for season in seasons:
        for past, upcoming in walk_forward(with_last_season(history, season), [season]):
            known = upcoming[[c for c in KNOWN_BEFORE_DEADLINE if c in upcoming]]
            rows = players_ahead(past, known, calendar, weeks)
            tables.append(rows.assign(predicted=last_10_average(past, rows)))
    keys = ["season", "gw", "ahead", "match_gw", "player"]
    return pd.concat(tables).groupby(keys, as_index=False)["predicted"].sum()
