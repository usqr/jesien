"""Unit tests of the Jesien serif kerning: the gap measure, the solver and the masters."""

import copy
import importlib.util
from functools import cache
from pathlib import Path

import numpy as np
import pytest
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
LATOVAR = ROOT / "build/LatoVar/fonts/LatoVar[wght].ttf"
NAN = np.nan


def _load():
    spec = importlib.util.spec_from_file_location(
        "jesien_kerning", ROOT / "tools/jesien/11_kerning.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kerning = _load()


@cache
def latovar(weight: int) -> TTFont:
    """LatoVar at one weight, as the Jesien masters are made."""
    return instancer.instantiateVariableFont(TTFont(LATOVAR), {"wght": weight})


@pytest.mark.font
def test_base_uses_the_box_gap_when_rows_do_not_overlap():
    font = latovar(400)
    ys, glyphs = kerning.rows(font), font.getGlyphSet()
    left = kerning.profile(glyphs, "quoteright", ys)
    right = kerning.profile(glyphs, "period", ys)
    assert left.box is not None and right.box is not None
    expected = left.advance - left.box[1] + right.box[0]
    assert kerning.base(left, right).tolist() == [pytest.approx(expected)]


@pytest.mark.font
def test_profile_of_n_has_two_stems_at_half_x_height():
    font = latovar(400)
    ys, glyphs = kerning.rows(font), font.getGlyphSet()
    n = kerning.profile(glyphs, "n", ys)
    x_height = font["OS/2"].sxHeight
    row = int(np.argmin(np.abs(ys - x_height / 2)))
    assert not np.isnan(n.left[row]) and not np.isnan(n.right[row])
    assert n.left[row] < n.right[row]


def _subtables(font: TTFont) -> list:
    return [getattr(st, "ExtSubTable", st) for st in kerning.kern_lookup(font).SubTable]


def _values(font: TTFont) -> dict:
    """Every kern value of the font: glyph pairs and class cells."""
    out = {}
    for i, st in enumerate(_subtables(font)):
        if st.Format == 1:
            for left, pair_set in zip(st.Coverage.glyphs, st.PairSet, strict=True):
                for rec in pair_set.PairValueRecord:
                    value = getattr(rec.Value1, "XAdvance", 0) or 0
                    out[i, left, rec.SecondGlyph] = value
        else:
            for c1, row in enumerate(st.Class1Record):
                for c2, cell in enumerate(row.Class2Record):
                    out[i, c1, c2] = getattr(cell.Value1, "XAdvance", 0) or 0
    return out


def _structure(font: TTFont) -> list:
    return [
        (st.Format, tuple(st.Coverage.glyphs), tuple(k for k in _values(font) if k[0] == i))
        for i, st in enumerate(_subtables(font))
    ]


def _masters(change=None) -> dict:
    """Nine masters at weight 400 that are copies of LatoVar; change(font) edits SERF 100."""
    masters = {(400, s): copy.deepcopy(latovar(400)) for s in (0, 40, 100)}
    if change:
        change(masters[400, 100])
    return masters


def _move(font: TTFont, char: str, dx: int, wider: int) -> None:
    """Move the outline of a glyph by dx, and make its advance wider.

    A composite that uses the glyph as its first component moves with it, so it gets the
    same advance change, as the serif generator gives it.
    """
    glyf, name = font["glyf"], font.getBestCmap()[ord(char)]
    glyf[name].coordinates.translate((dx, 0))
    users = [
        g for g in glyf.keys() if glyf[g].isComposite() and glyf[g].components[0].glyphName == name
    ]
    for g in [name, *users]:
        glyf[g].recalcBounds(glyf)
        advance, lsb = font["hmtx"][g]
        font["hmtx"][g] = (advance + wider, lsb + dx)


def _changed(font: TTFont) -> None:
    """V moves right in its box. H and Я move left, so that pairs with them on the right collide."""
    _move(font, "V", 100, 0)
    _move(font, "H", -400, 0)
    _move(font, "Я", -400, 0)


@cache
def _kerned(changed: bool) -> dict:
    masters = _masters(_changed if changed else None)
    kerning.kern_masters(masters, {400: latovar(400)})
    return masters


def _min_distance(font: TTFont, left: str, right: str) -> float:
    ys, glyphs = kerning.rows(font), font.getGlyphSet()
    base = kerning.base(kerning.profile(glyphs, left, ys), kerning.profile(glyphs, right, ys))
    return float(np.nanmin(base)) + kerning.pair_value(font, left, right)


@pytest.mark.font
def test_identity_masters_keep_the_latovar_kerning():
    reference = _values(latovar(400))
    for master in _kerned(False).values():
        assert _values(master) == reference


@pytest.mark.font
def test_a_pair_without_a_collision_keeps_its_kern():
    reference, master = latovar(400), _kerned(True)[400, 100]
    assert kerning.pair_value(master, "A", "V") == kerning.pair_value(reference, "A", "V")
    assert kerning.pair_value(master, "n", "n") == 0


@pytest.mark.font
def test_a_class_pair_that_collides_gets_a_looser_exception():
    master = _kerned(True)[400, 100]
    assert kerning.pair_value(master, "I", "H") > 0
    assert _min_distance(master, "I", "H") >= kerning.MIN_GAP


@pytest.mark.font
def test_a_left_class_zero_pair_that_collides_gets_an_exception():
    master = _kerned(True)[400, 100]  # "i" has no left class; the class 0 cell for H is -15
    assert kerning.pair_value(master, "i", "H") > kerning.pair_value(latovar(400), "i", "H")
    assert _min_distance(master, "i", "H") >= kerning.MIN_GAP


@pytest.mark.font
def test_an_unkerned_pair_that_overlaps_gets_an_exception():
    cmap = latovar(400).getBestCmap()
    masters, a, ya = _kerned(True), cmap[ord("А")], cmap[ord("Я")]
    assert kerning.pair_value(masters[400, 100], a, ya) > 0
    assert _min_distance(masters[400, 100], a, ya) >= 0
    assert kerning.pair_value(masters[400, 0], a, ya) == 0


@pytest.mark.font
def test_a_pair_of_two_scripts_gets_no_exception():
    ya = latovar(400).getBestCmap()[ord("Я")]
    assert _min_distance(_kerned(True)[400, 100], "A", ya) < 0
    assert kerning.pair_value(_kerned(True)[400, 100], "A", ya) == 0


@pytest.mark.font
def test_scripts_give_none_for_common_glyphs():
    scripts = kerning.scripts(latovar(400))
    assert (scripts["A"], scripts["period"], scripts["zero"]) == ("LATIN", None, None)
    assert kerning.can_meet(scripts, "A", "period")
    assert not kerning.can_meet(scripts, "A", latovar(400).getBestCmap()[ord("Я")])


@pytest.mark.font
def test_all_masters_have_the_same_gpos_structure():
    structures = [_structure(master) for master in _kerned(True).values()]
    assert all(s == structures[0] for s in structures)


@pytest.mark.font
def test_glyph_without_ink_keeps_its_value():
    reference, master = latovar(400), _kerned(True)[400, 100]
    pairs = [(k[1], k[2]) for k in _values(reference) if len(k) == 3 and k[2] == "space"]
    left, right = pairs[0]
    assert kerning.pair_value(master, left, right) == kerning.pair_value(reference, left, right)


def test_raise_to_keeps_k0_or_rounds_up_to_a_quant_step():
    floor = np.array([-200.0, -101.0, -95.0, 3.0])
    k0 = np.array([-100, -100, -100, 0])
    assert kerning.raise_to(floor, k0).tolist() == [-100, -100, -90, 10]
