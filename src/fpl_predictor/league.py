"""How strong a club is: its position in the league before the deadline."""

import pandas as pd

ENOUGH_MATCHES = 5  # before that, last season says more than this season's table
PROMOTED = 19  # they weren't in the league: the middle of the 3 relegation places


def league_table(rows: pd.DataFrame) -> pd.DataFrame:
    """The league table after the matches in `rows`, which are from one season.

    `rows` has one row per player per match, so every match is in there many times.
    One row per club, with `club` as the label and these columns:

    matches          matches played
    points           3 for a win, 1 for a draw
    goal_difference  goals scored minus goals conceded
    goals            goals scored
    position         1 is top: by points, then goal difference, then goals
    """
    rows = rows.drop_duplicates(['fixture', 'club'])
    rows = rows.assign(points = ((rows['club_goals']>rows['opponent_goals'])*3)
                        + (rows['club_goals']==rows['opponent_goals']), 
                       goal_difference = rows['club_goals']-rows['opponent_goals'])

    table = rows.groupby('club').agg(
        matches = ('fixture', 'size'),
        points = ('points', 'sum'),
        goal_difference = ('goal_difference', 'sum'),
        goals = ('club_goals', 'sum')
    )

    table = table.sort_values(['points', 'goal_difference', 'goals'], ascending=False)

    table = table.assign(position = range(1, len(table) + 1))
    return table


def league_position(
    past: pd.DataFrame, upcoming: pd.DataFrame, column: str
) -> pd.Series:
    """The league position before the deadline, for each row of `upcoming`.

    `column` says whose: "club" for the player's own club, "opponent" for the other one.

    Until a club has played 5 matches this season, last season's final position counts.
    Clubs that weren't in the league last season get 19. Points taken away as a
    punishment are ignored: they say nothing about how well a club plays.
    """
    this_season = upcoming["season"].iloc[0]
    last_season = past.loc[past["season"] < this_season, "season"].max()

    now = league_table(past[past["season"] == this_season])
    before = league_table(past[past["season"] == last_season])

    settled = now.loc[now["matches"] >= ENOUGH_MATCHES, "position"]
    clubs = upcoming[column]
    return clubs.map(settled).fillna(clubs.map(before["position"])).fillna(PROMOTED)
