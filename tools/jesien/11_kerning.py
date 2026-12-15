"""Jesien serif kerning: each pair keeps its LatoVar gap relative to the nn gap.

Design: docs/superpowers/specs/2026-12-15-jesien-serif-kerning-design.md
Part 1: ink profiles, the gap measure and the kern solver.
"""
from typing import NamedTuple

import numpy as np
from fontTools.pens.basePen import BasePen

STEP = 10      # the distance between two rows, in font units
MIN_GAP = 20   # the collision limit, in font units
ZERO = 10      # a kern with a smaller size becomes 0
EXC = 30       # a class member that is more different than this gets its own pair
SEGMENTS = 8   # lines for each curve when an outline is flattened


class Profile(NamedTuple):
    left: np.ndarray    # the leftmost ink in each row, nan where there is no ink
    right: np.ndarray   # the rightmost ink in each row
    advance: int
    box: tuple[float, float] | None  # (xMin, xMax) of the ink, None for a glyph without ink


class _Edges(BasePen):
    """Collect the outline as straight edges (x0, y0, x1, y1)."""

    def __init__(self, glyph_set):
        super().__init__(glyph_set)
        self.edges = []

    def _moveTo(self, pt):
        self.start = self.last = pt

    def _lineTo(self, pt):
        self.edges.append((*self.last, *pt))
        self.last = pt

    def _curveToOne(self, p1, p2, p3):
        p0 = self.last
        for t in np.linspace(0, 1, SEGMENTS + 1)[1:]:
            u = 1 - t
            self._lineTo(tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                               for a, b, c, d in zip(p0, p1, p2, p3, strict=True)))

    def _qCurveToOne(self, p1, p2):
        p0 = self.last
        for t in np.linspace(0, 1, SEGMENTS + 1)[1:]:
            u = 1 - t
            self._lineTo(tuple(u * u * a + 2 * u * t * b + t * t * c
                               for a, b, c in zip(p0, p1, p2, strict=True)))

    def _closePath(self):
        if self.last != self.start:
            self._lineTo(self.start)

    _endPath = _closePath


def rows(font) -> np.ndarray:
    """The y of each row: from the descender of p to the ascender of l, at STEP."""
    cmap, glyf = font.getBestCmap(), font["glyf"]
    bottom, top = glyf[cmap[ord("p")]].yMin, glyf[cmap[ord("l")]].yMax
    return np.arange(bottom, top, STEP) + STEP / 2


def profile(glyph_set, name: str, ys: np.ndarray) -> Profile:
    pen = _Edges(glyph_set)
    glyph_set[name].draw(pen)
    advance = glyph_set[name].width
    if not pen.edges:
        empty = np.full(len(ys), np.nan)
        return Profile(empty, empty.copy(), advance, None)
    x0, y0, x1, y1 = (np.array(pen.edges, dtype=float).T[:, :, None])
    y = ys[None, :]
    cross = ((y0 <= y) & (y < y1)) | ((y1 <= y) & (y < y0))
    with np.errstate(divide="ignore", invalid="ignore"):
        x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    left = np.where(cross, x, np.inf).min(axis=0)
    right = np.where(cross, x, -np.inf).max(axis=0)
    left[~np.isfinite(left)] = np.nan
    right[~np.isfinite(right)] = np.nan
    xs = np.array(pen.edges)[:, [0, 2]]
    return Profile(left, right, advance, (float(xs.min()), float(xs.max())))


def base(lp: Profile, rp: Profile) -> np.ndarray:
    """d(y) with kern 0; the box gap as one row when no row has ink in the two glyphs."""
    d = lp.advance - lp.right + rp.left
    if np.isnan(d).all():
        return np.array([lp.advance - lp.box[1] + rp.box[0]])
    return d


def stack(bases: list[np.ndarray]) -> np.ndarray:
    """Put the d(y) arrays of many pairs into one (N, R) array, with nan as padding."""
    out = np.full((len(bases), max(len(b) for b in bases)), np.nan)
    for i, b in enumerate(bases):
        out[i, : len(b)] = b
    return out


def gap(b: np.ndarray, k: np.ndarray, cap: float) -> np.ndarray:
    """The mean of min(d(y), cap) over the rows with ink, for N pairs."""
    return np.nanmean(np.minimum(b + np.asarray(k)[:, None], cap), axis=1)


def solve(b: np.ndarray, target: np.ndarray, cap: float, limit: np.ndarray) -> np.ndarray:
    """The integer kern that gives the target gap, with the collision limit and the ZERO rule."""
    lo, hi = np.full(len(b), -1000), np.full(len(b), 1000)
    while (hi - lo > 1).any():
        mid = (lo + hi) // 2
        low = gap(b, mid, cap) < target
        lo, hi = np.where(low, mid, lo), np.where(low, hi, mid)
    nearer = np.abs(gap(b, lo, cap) - target) <= np.abs(gap(b, hi, cap) - target)
    k = np.where(nearer, lo, hi)
    k = np.maximum(k, np.ceil(limit - np.nanmin(b, axis=1)))
    return np.where(np.abs(k) < ZERO, 0, k).astype(int)
