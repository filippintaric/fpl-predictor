import xml.etree.ElementTree as ET

import pandas as pd
import pytest

from fpl_predictor.chart import COLORS, FILES, draw, leads
from fpl_predictor.final import RESULT

SVG = "{http://www.w3.org/2000/svg}"


@pytest.fixture
def results():
    """Two seasons of three gameweeks."""
    return pd.DataFrame(
        {
            "season": ["2024-25"] * 3 + ["2025-26"] * 3,
            "gw": [1, 2, 3] * 2,
            "model": [50, 60, 70, 40, 40, 40],
            "last 10": [40, 50, 60, 50, 50, 50],
            "average manager": [50, 50, 50, 50, 50, 40],
        }
    )


def test_the_lead_adds_up_week_by_week(results):
    lead = leads(results)
    first = lead[lead["season"] == "2024-25"]
    assert first["model"].tolist() == [0, 10, 30]
    assert first["last 10"].tolist() == [-10, -10, 0]


def test_the_second_season_starts_again_from_zero(results):
    lead = leads(results)
    second = lead[lead["season"] == "2025-26"]
    assert second["model"].tolist() == [-10, -20, -20]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_line_has_a_point_per_gameweek(results, mode):
    chart = ET.fromstring(draw(results, mode))
    lines = chart.findall(f".//{SVG}polyline")
    assert len(lines) == 4  # two seasons, two lines each
    assert all(len(line.get("points").split()) == 3 for line in lines)


def test_a_bigger_lead_is_drawn_higher(results):
    chart = ET.fromstring(draw(results, "light"))
    model = chart.find(f".//{SVG}polyline[@class='model']").get("points").split()
    heights = [float(point.split(",")[1]) for point in model]
    assert heights[0] > heights[1] > heights[2]  # in SVG, 0 is at the top


def test_each_line_ends_with_its_final_lead(results):
    texts = [t.text for t in ET.fromstring(draw(results, "light")).iter(f"{SVG}text")]
    assert {"+30", "0", "\N{MINUS SIGN}20", "+10"} <= set(texts)


def test_light_and_dark_differ_only_in_color(results):
    light, dark = draw(results, "light"), draw(results, "dark")
    assert light != dark
    for role, color in COLORS["light"].items():
        light = light.replace(color, role)
        dark = dark.replace(COLORS["dark"][role], role)
    assert light == dark


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_published_chart_shows_the_published_result(mode):
    assert FILES[mode].read_text() == draw(pd.read_csv(RESULT), mode)
