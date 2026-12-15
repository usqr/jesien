"""Unit tests of the Jesien serif kerning: the gap measure, the solver and the masters."""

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


def test_gap_counts_only_rows_with_ink_in_the_two_glyphs():
    gap = kerning.gap(np.array([[100.0, NAN, 300.0]]), np.array([0]), 1000)
    assert gap.tolist() == [200]


def test_gap_limits_open_rows_to_cap():
    gap = kerning.gap(np.array([[100.0, 900.0]]), np.array([0]), 300)
    assert gap.tolist() == [200]


def test_solve_returns_the_kern_that_gives_the_target():
    k = kerning.solve(np.array([[200.0, 200.0]]), np.array([150.0]), 1000, np.array([-np.inf]))
    assert k.tolist() == [-50]


def test_solve_obeys_the_collision_limit():
    k = kerning.solve(np.array([[50.0, 400.0]]), np.array([100.0]), 1000, np.array([20.0]))
    assert k.tolist() == [-30]


def test_solve_sets_small_kerns_to_zero():
    k = kerning.solve(np.array([[200.0, 200.0]]), np.array([205.0]), 1000, np.array([-np.inf]))
    assert k.tolist() == [0]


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
