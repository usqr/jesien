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


WEIGHTS = {100: "Hairline", 200: "Thin", 300: "Light", 400: "Regular", 500: "Medium",
           600: "Semibold", 700: "Bold", 800: "Heavy", 900: "Black"}


def _instances(font: TTFont) -> dict:
    name = font["name"]
    return {(i.coordinates["wght"], i.coordinates["SERF"]):
            (name.getDebugName(i.subfamilyNameID), name.getDebugName(i.postscriptNameID))
            for i in font["fvar"].instances}


def test_named_instances_cover_each_weight_at_serf_0_and_100(fonts):
    jesien, _ = fonts
    instances = _instances(jesien)
    assert len(jesien["fvar"].instances) == 18
    for weight, style in WEIGHTS.items():
        assert instances[weight, 100] == (style, f"Jesien-{style}")
        sans = "Sans" if style == "Regular" else f"Sans {style}"
        assert instances[weight, 0] == (sans, f"Jesien-{sans.replace(' ', '')}")


def test_stat_names_each_instance_value(fonts):
    jesien, _ = fonts
    stat, name = jesien["STAT"].table, jesien["name"]
    axes = [a.AxisTag for a in stat.DesignAxisRecord.Axis]
    values = {(axes[v.AxisIndex], v.Value): (name.getDebugName(v.ValueNameID), v.Flags & 2)
              for v in stat.AxisValueArray.AxisValue}
    for weight, style in WEIGHTS.items():
        assert values["wght", weight] == (style, 2 if weight == 400 else 0)
    assert values["SERF", 100] == ("Serif", 2)
    assert values["SERF", 0] == ("Sans", 0)
    assert name.getDebugName(stat.ElidedFallbackNameID) == "Regular"


def test_stat_puts_serf_before_wght_in_style_names(fonts):
    """GDI joins STAT value names in AxisOrdering: "Sans Bold", as in fvar, not "Bold Sans"."""
    jesien, _ = fonts
    order = {a.AxisTag: a.AxisOrdering for a in jesien["STAT"].table.DesignAxisRecord.Axis}
    assert order == {"SERF": 0, "wght": 1}


def test_no_unused_names(fonts):
    jesien, _ = fonts
    used = {a.axisNameID for a in jesien["fvar"].axes}
    used |= {i.subfamilyNameID for i in jesien["fvar"].instances}
    used |= {i.postscriptNameID for i in jesien["fvar"].instances}
    stat = jesien["STAT"].table
    used |= {v.ValueNameID for v in stat.AxisValueArray.AxisValue}
    used |= {a.AxisNameID for a in stat.DesignAxisRecord.Axis} | {stat.ElidedFallbackNameID}
    assert {n.nameID for n in jesien["name"].names if n.nameID > 255} <= used
    assert jesien["name"].getDebugName(4) == "Jesien Regular"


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


_spec_static = importlib.util.spec_from_file_location(
    "jesien_static", ROOT / "tools/jesien/13_static.py"
)
static = importlib.util.module_from_spec(_spec_static)
_spec_static.loader.exec_module(static)


@pytest.mark.parametrize(
    ("weight", "serf", "names"),
    [
        (700, 0, ("Jesien Sans", "Bold", "Jesien Sans Bold", "Jesien-SansBold", "Jesien",
                   "Sans Bold")),
        (100, 100, ("Jesien Hairline", "Regular", "Jesien Hairline", "Jesien-Hairline",
                    "Jesien", "Hairline")),
    ],
)
def test_a_static_instance_has_the_names_of_its_instance(fonts, weight, serf, names):
    jesien, _ = fonts
    font = static.instance(jesien, {"wght": weight, "SERF": serf})
    assert tuple(font["name"].getDebugName(i) for i in (1, 2, 4, 6, 16, 17)) == names
    assert "fvar" not in font and font["OS/2"].usWeightClass == weight


def test_static_file_names_follow_the_postscript_names(fonts):
    jesien, _ = fonts
    names = [n for n, _ in static.instances(jesien)]
    assert len(names) == 18 and "Jesien-SansBold" in names and "Jesien-Regular" in names


def _area(glyphs, name: str, union: bool) -> float:
    import pathops

    path = pathops.Path()
    glyphs[name].draw(pathops.PathPen(path, glyphs))
    if union:
        path.simplify()
    return path.area


def _flagged(font) -> set[str]:
    glyf = font["glyf"]
    return {g for g in glyf.keys()
            if (glyf[g].isComposite() and glyf[g].components[0].flags & static.OVERLAP_COMPOUND)
            or (not glyf[g].isComposite() and glyf[g].numberOfContours > 0
                and glyf[g].flags[0] & static.OVERLAP_SIMPLE)}


@pytest.fixture(scope="module")
def semibold(fonts):
    return static.instance(fonts[0], {"wght": 600, "SERF": 100})


def test_a_static_glyph_renders_as_in_the_variable_font(fonts, semibold):
    variable = instancer.instantiateVariableFont(
        fonts[0], {"wght": 600, "SERF": 100}, overlap=instancer.OverlapMode.KEEP_AND_SET_FLAGS)
    before, after = static._render(variable), static._render(semibold)
    order = semibold.getGlyphOrder()
    assert [g for g, a, b in zip(order, before, after, strict=True) if static._changed(a, b)] == []


def test_a_glyph_that_pathops_breaks_keeps_its_overlap(semibold):
    """pathops gives a wrong union for tau at Semibold: the stem top is on the bar top."""
    assert "tau" in semibold.restored
    assert "tau" in _flagged(semibold)


def test_a_static_glyph_without_the_overlap_flag_has_no_overlap(semibold):
    glyphs, flagged = semibold.getGlyphSet(), _flagged(semibold)
    glyf = semibold["glyf"]
    simple = [g for g in semibold.getGlyphOrder() if g not in flagged
              and not glyf[g].isComposite() and glyf[g].numberOfContours > 0]
    assert len(flagged) < 20
    assert [g for g in simple if abs(_area(glyphs, g, False) - _area(glyphs, g, True)) > 1] == []


def test_duplicate_components_are_removed(fonts):
    """LatoVar f_j has the component f_uni0237 two times at the same position."""
    font = instancer.instantiateVariableFont(fonts[0], {"wght": 400, "SERF": 100})
    static._drop_duplicate_components(font)
    assert [c.glyphName for c in font["glyf"]["f_j"].components] == ["dotaccent.i", "f_uni0237"]
