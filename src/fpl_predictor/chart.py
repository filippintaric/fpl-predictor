"""Draw the final test for the README: the lead over the average manager, week by week.

The chart is an SVG file, which is text, so it needs no plotting library.

Run with: uv run fpl-chart
"""

import pandas as pd

from fpl_predictor.final import RESULT

FILES = {mode: RESULT.with_name(f"final_test_{mode}.svg") for mode in ("light", "dark")}
COLORS = {  # blue and orange stay different for color-blind readers
    "light": {"model": "#257de0", "last 10": "#f47230", "text": "#1f2328",
              "quiet": "#59636e", "grid": "#d1d9e0", "page": "#ffffff"},
    "dark": {"model": "#338ced", "last 10": "#e76624", "text": "#f0f6fc",
             "quiet": "#9198a1", "grid": "#3d444d", "page": "#0d1117"},
}  # fmt: skip
NAMES = {"model": "Our model", "last 10": "Same optimiser, last 10 matches"}

WIDTH, HEIGHT = 840, 380
TOP, BOTTOM = 96, 340  # the plot's upper and lower edge
PANEL_STARTS, PANEL_WIDTH = (48, 470), 312
LOWEST, HIGHEST, STEP = -100, 300, 100  # points on the vertical axis


def leads(results: pd.DataFrame) -> pd.DataFrame:
    """Points ahead of the average manager so far, for every gameweek."""
    total = results.groupby("season")[["model", "last 10", "average manager"]].cumsum()
    ahead = total[["model", "last 10"]].sub(total["average manager"], axis=0)
    return results[["season", "gw"]].join(ahead)


def height(points: float) -> float:
    """Where this many points are on the page. In SVG, 0 is at the top."""
    return BOTTOM - (points - LOWEST) / (HIGHEST - LOWEST) * (BOTTOM - TOP)


def signed(points: float) -> str:
    return f"{points:+.0f}".replace("-", "\N{MINUS SIGN}") if points else "0"


def draw(results: pd.DataFrame, mode: str) -> str:
    """The whole chart as SVG text, in the colors for a light or dark page."""
    color = COLORS[mode]
    lead = leads(results)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        'font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, '
        'sans-serif" font-size="13" role="img">',
        "<title>Points ahead of the average manager, week by week</title>",
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{color["page"]}"/>',
        _text(0, 20, "Points ahead of the average manager", color["text"], size=17),
        *_legend(color),
    ]
    for start, (season, rows) in zip(PANEL_STARTS, lead.groupby("season"), strict=True):
        parts += _panel(start, season, rows, color)
    return "\n".join([*parts, "</svg>"]) + "\n"


def _panel(start: int, season: str, rows: pd.DataFrame, color: dict) -> list[str]:
    """One season: the grid, the average manager as the zero line, and both models."""
    end = start + PANEL_WIDTH
    weeks = rows["gw"].max()

    def across(gw: int) -> float:
        return start + (gw - 1) / (weeks - 1) * PANEL_WIDTH

    parts = [_text(start, TOP - 14, season, color["text"], weight=600)]
    for points in range(LOWEST, HIGHEST + 1, STEP):
        y = height(points)
        line = (
            f'stroke="{color["quiet"]}" stroke-width="1.5" stroke-dasharray="6 4"'
            if points == 0
            else f'stroke="{color["grid"]}"'
        )
        parts.append(f'<line x1="{start}" x2="{end}" y1="{y:.1f}" y2="{y:.1f}" {line}/>')
        label = signed(points)
        parts.append(_text(start - 8, y + 4, label, color["quiet"], anchor="end"))
    for gw in (1, 10, 20, 30, 38):
        if gw <= weeks:
            x = across(gw)
            parts.append(_text(x, BOTTOM + 20, gw, color["quiet"], anchor="middle"))
    parts.append(
        _text(start + PANEL_WIDTH / 2, BOTTOM + 37, "Gameweek", color["quiet"],
              anchor="middle")
    )  # fmt: skip

    for name in ("last 10", "model"):  # our model last, so it lies on top
        ends_at = rows[name].iloc[-1]
        points = " ".join(
            f"{across(gw):.1f},{height(value):.1f}"
            for gw, value in zip(rows["gw"], rows[name], strict=True)
        )
        parts += [
            f'<polyline class="{name}" points="{points}" fill="none" '
            f'stroke="{color[name]}" stroke-width="2" stroke-linejoin="round" '
            'stroke-linecap="round"/>',
            f'<circle cx="{end}" cy="{height(ends_at):.1f}" r="4" fill="{color[name]}" '
            f'stroke="{color["page"]}" stroke-width="2"/>',
            _text(end + 9, height(ends_at) + 4.5, signed(ends_at), color["text"],
                  weight=600),
        ]  # fmt: skip
    return parts


def _legend(color: dict) -> list[str]:
    """Which line is which, in one row under the title."""
    parts, y = [], 46
    lines = [
        (0, NAMES["model"], f'stroke="{color["model"]}" stroke-width="2"'),
        (112, NAMES["last 10"], f'stroke="{color["last 10"]}" stroke-width="2"'),
        (356, "Average manager",
         f'stroke="{color["quiet"]}" stroke-width="1.5" stroke-dasharray="6 4"'),
    ]  # fmt: skip
    for x, name, line in lines:
        parts.append(f'<line x1="{x}" x2="{x + 22}" y1="{y}" y2="{y}" {line}/>')
        parts.append(_text(x + 29, y + 4.5, name, color["quiet"]))
    return parts


def _text(x, y, words, fill, size=13, weight=400, anchor="start") -> str:
    return (
        f'<text x="{x:g}" y="{y:g}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{words}</text>'
    )


def main() -> None:
    results = pd.read_csv(RESULT)
    for mode, path in FILES.items():
        path.write_text(draw(results, mode))
        print(f"Drew {path}")
