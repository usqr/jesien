"""Tests of the built Jesien font: names, axes, and agreement with LatoVar at SERF 0."""

from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
JESIEN = ROOT / "build/Jesien/fonts/Jesien[SERF,wght].ttf"
LATOVAR = ROOT / "build/LatoVar/fonts/LatoVar[wght].ttf"

pytestmark = pytest.mark.font


@pytest.fixture(scope="module")
def fonts() -> tuple[TTFont, TTFont]:
    if not JESIEN.exists():
        pytest.skip("build Jesien first: tools/jesien/9_full_font.py")
    return TTFont(JESIEN), TTFont(LATOVAR)


def test_names_do_not_use_the_reserved_name(fonts):
    jesien, _ = fonts
    for name_id in (1, 3, 4, 6, 16, 25):
        record = jesien["name"].getDebugName(name_id)
        assert record is None or "Lato" not in record, name_id
    assert jesien["name"].getDebugName(1) == "Jesien"


def test_axes(fonts):
    jesien, _ = fonts
    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in jesien["fvar"].axes}
    assert axes == {"wght": (100, 400, 900), "SERF": (0, 100, 100)}


@pytest.mark.parametrize("weight", [100, 400, 900])
def test_serf_zero_keeps_latovar_widths(fonts, weight):
    jesien, latovar = fonts
    assert jesien.getGlyphOrder() == latovar.getGlyphOrder()
    a = jesien.getGlyphSet(location={"wght": weight, "SERF": 0})
    b = latovar.getGlyphSet(location={"wght": weight})
    wrong = [g for g in latovar.getGlyphOrder() if abs(a[g].width - b[g].width) > 1]
    assert wrong == []
