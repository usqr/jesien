"""Tests of the built Jesien font: names, axes, and agreement with LatoVar at SERF 0."""

import importlib.util
from functools import cache
from pathlib import Path

import numpy as np
import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from test_font_parity import KERN_LETTERS
from test_font_shaping import shape

ROOT = Path(__file__).resolve().parents[1]
JESIEN = ROOT / "build/Jesien/fonts/Jesien[SERF,wght].ttf"
LATOVAR = ROOT / "build/LatoVar/fonts/LatoVar[wght].ttf"

pytestmark = pytest.mark.font

_spec = importlib.util.spec_from_file_location(
    "jesien_kerning", ROOT / "tools/jesien/11_kerning.py"
)
kerning = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kerning)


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


@cache
def _jesien(weight: int, serf: int) -> TTFont:
    location = {"wght": weight, "SERF": serf}
    return instancer.instantiateVariableFont(TTFont(JESIEN), location)


def _kern(font, text: str) -> int:
    """The kern of a pair, from HarfBuzz: the advance with kern minus the advance without it."""
    width = [sum(p.x_advance for p in shape(font, text, {"kern": on})[1]) for on in (True, False)]
    return width[0] - width[1]


def _hb(path: Path, **location) -> hb.Font:
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    font.set_variations(location)
    return font


def _pair_names(font: TTFont, text: str) -> tuple[str, str]:
    cmap = font.getBestCmap()
    return cmap[ord(text[0])], cmap[ord(text[1])]


def _distances(font: TTFont, text: str) -> np.ndarray:
    """d(y) of a pair with its kern, in the rows where the two glyphs have ink."""
    left, right = _pair_names(font, text)
    ys, glyphs = kerning.rows(font), font.getGlyphSet()
    base = kerning.base(kerning.profile(glyphs, left, ys), kerning.profile(glyphs, right, ys))
    return base + kerning.pair_value(font, left, right)


PAIRS = [a + b for a in KERN_LETTERS for b in KERN_LETTERS]
CLASS_ZERO = [
    a + b for a in "iíj" for b in "lhbHBE"
]  # left glyphs in the class 0 of the kern table


def _same_text(font: TTFont, pairs: list[str]) -> list[str]:
    """The pairs whose glyphs can be next to each other in text (not two scripts)."""
    scripts = kerning.scripts(font)
    return [p for p in pairs if kerning.can_meet(scripts, *_pair_names(font, p))]


@pytest.mark.parametrize("weight", [100, 400, 900])
def test_serf_zero_keeps_latovar_kerning(fonts, weight):
    ours, theirs = _hb(JESIEN, wght=weight, SERF=0), _hb(LATOVAR, wght=weight)
    wrong = [p for p in PAIRS if abs(_kern(ours, p) - _kern(theirs, p)) > 1]
    assert wrong == []


@pytest.mark.parametrize("weight", [100, 400, 900])
def test_no_new_collisions_at_serf_100(fonts, weight):
    sans, serif = _jesien(weight, 0), _jesien(weight, 100)
    new = [
        p
        for p in _same_text(serif, PAIRS + CLASS_ZERO)
        if np.nanmin(_distances(serif, p)) < 0 <= np.nanmin(_distances(sans, p))
    ]
    assert new == []


def test_straight_pairs_have_no_kern(fonts):
    for weight in (100, 400, 900):
        for serf in (0, 40, 100):
            font = _hb(JESIEN, wght=weight, SERF=serf)
            assert (_kern(font, "nn"), _kern(font, "HH")) == (0, 0), (weight, serf)


@pytest.mark.parametrize("weight", [100, 400, 900])
def test_serif_kern_is_latovar_unless_the_pair_collides(fonts, weight):
    """The per-side rule: the serif spacing gives each side its space, so the kern stays."""
    latovar, serif = _hb(LATOVAR, wght=weight), _jesien(weight, 100)
    hb_serif = _hb(JESIEN, wght=weight, SERF=100)
    for pair in ["AV", "To", "Ty", "LT", "rv", "nn", "HH", "oo", "no"]:
        before, after = _kern(latovar, pair), _kern(hb_serif, pair)
        if after != before:
            near = np.nanmin(_distances(serif, pair)) - after + before
            assert after > before and near < kerning.MIN_GAP, (pair, before, after)


def test_intermediate_kern_is_between_the_masters(fonts):
    kerns = [_kern(_hb(JESIEN, wght=400, SERF=s), "AV") for s in (40, 70, 100)]
    assert min(kerns[0], kerns[2]) <= kerns[1] <= max(kerns[0], kerns[2])
