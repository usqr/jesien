"""Jesien serif kerning: the LatoVar kerning, with exception pairs where the serifs collide.

Design: docs/superpowers/specs/2026-12-15-jesien-serif-kerning-design.md
The serif spacing (SHIFT) gives each side of a glyph its space, so each pair keeps its LatoVar
kern at all SERF values (the user's decision on 2026-12-15, the "per side" rule). A pair gets
a looser kern only where the ink of a serif master comes nearer than the collision limit.
A new exception pair is made only for two glyphs that can be next to each other in text
(can_meet), so that the font does not get larger for pairs of two scripts.
"""
import unicodedata
from collections import Counter
from typing import NamedTuple

import numpy as np
from fontTools.otlLib.builder import buildPairPosGlyphsSubtable
from fontTools.pens.basePen import BasePen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.otBase import ValueRecord

STEP = 10      # the distance between two rows, in font units
MIN_GAP = 20   # the collision limit of a kerned pair, in font units
QUANT = 10     # the step of a kern change from LatoVar, so that the masters share deltas
SEGMENTS = 8   # lines for each curve when an outline is flattened
TEXT = "LNP"   # the Unicode categories of the unkerned glyphs that get a collision check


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


def raise_to(floor: np.ndarray, k0: np.ndarray) -> np.ndarray:
    """k0, or the smallest k0 + n * QUANT that is not less than floor."""
    steps = np.maximum(np.ceil((floor - k0) / QUANT), 0).astype(int)
    return k0 + steps * QUANT


# Part 2: the GPOS of the masters.

def kern_lookup(font):
    """The first lookup of the kern feature."""
    table = font["GPOS"].table
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            return table.LookupList.Lookup[record.Feature.LookupListIndex[0]]
    raise ValueError("no kern feature")


def _subtables(font):
    return [getattr(st, "ExtSubTable", st) for st in kern_lookup(font).SubTable]


def _x(value) -> int:
    return getattr(value, "XAdvance", 0) or 0 if value is not None else 0


def _set_x(holder, value: int) -> None:
    if holder.Value1 is None:
        holder.Value1 = ValueRecord()
    holder.Value1.XAdvance = int(value)


def pair_value(font, left: str, right: str) -> int:
    """The kern of a pair, as a shaper finds it: the first subtable that has the pair wins."""
    for st in _subtables(font):
        if left not in st.Coverage.glyphs:
            continue
        if st.Format == 2:
            c1, c2 = st.ClassDef1.classDefs.get(left, 0), st.ClassDef2.classDefs.get(right, 0)
            return _x(st.Class1Record[c1].Class2Record[c2].Value1)
        pairs = st.PairSet[st.Coverage.glyphs.index(left)].PairValueRecord
        for rec in pairs:
            if rec.SecondGlyph == right:
                return _x(rec.Value1)
    return 0


class _Shapes:
    """The profiles of one font, made when they are necessary."""

    def __init__(self, font, ys):
        self.glyphs, self.ys, self.cache = font.getGlyphSet(), ys, {}

    def __getitem__(self, name: str) -> Profile:
        if name not in self.cache:
            self.cache[name] = profile(self.glyphs, name, self.ys)
        return self.cache[name]


def _bases(lefts: list[Profile], rights: list[Profile], product: bool = True) -> np.ndarray:
    """d(y) with kern 0, as base(): for every pair of lefts × rights, shape (nL * nR, R),
    or with product=False for each pair (lefts[i], rights[i]), shape (N, R)."""
    white = np.array([p.advance - p.right for p in lefts])
    left = np.array([p.left for p in rights])
    if product:
        b = (white[:, None, :] + left[None, :, :]).reshape(-1, white.shape[1])
        pair = lambda i: (lefts[i // len(rights)], rights[i % len(rights)])  # noqa: E731
    else:
        b = white + left
        pair = lambda i: (lefts[i], rights[i])  # noqa: E731
    for i in np.flatnonzero(np.isnan(b).all(axis=1)):  # no common row: the box gap
        lp, rp = pair(i)
        b[i, 0] = lp.advance - lp.box[1] + rp.box[0]
    return b


class _Floor:
    """The smallest kern of pairs at one serif master without a new collision."""

    def __init__(self, ref_shapes, shapes):
        self.p0, self.ps = ref_shapes, shapes

    def inked(self, name: str) -> bool:
        return self.p0[name].box is not None and self.ps[name].box is not None

    def __call__(self, lefts: list[str], rights: list[str], k0: np.ndarray,
                 product: bool = True, min_gap: float = MIN_GAP) -> np.ndarray:
        """For lefts × rights (or zip(lefts, rights)), k0 has one value for each pair:
        the kern that gives min d(y) >= min(min d0(y) at k0, min_gap)."""
        b0 = _bases([self.p0[g] for g in lefts], [self.p0[g] for g in rights], product)
        bs = _bases([self.ps[g] for g in lefts], [self.ps[g] for g in rights], product)
        limit = np.minimum(np.nanmin(b0, axis=1) + k0, min_gap)
        return np.ceil(np.round(limit - np.nanmin(bs, axis=1), 3))  # no float noise above k0


def scripts(font) -> dict:
    """The script of each encoded glyph: the first word of the Unicode name of a letter
    (LATIN, CYRILLIC, GREEK...), None for a number, punctuation or other common glyph."""
    out = {}
    for u, g in sorted(font.getBestCmap().items()):
        letter = unicodedata.category(chr(u))[0] == "L"
        out.setdefault(g, unicodedata.name(chr(u), " ").split()[0] if letter else None)
    return out


def can_meet(scripts: dict, left: str, right: str) -> bool:
    """True if the two glyphs can be next to each other in text: the same script, or one of
    them is common or has no code point (an alternate that a feature puts in the text)."""
    a, b = scripts.get(left), scripts.get(right)
    return a is None or b is None or a == b


def _kern_pairs(st, floor, stats) -> None:
    """Format 1: a pair with ink gets a looser value where it collides."""
    recs = [(left, r) for left, ps in zip(st.Coverage.glyphs, st.PairSet, strict=True)
            for r in ps.PairValueRecord if floor.inked(left) and floor.inked(r.SecondGlyph)]
    if not recs:
        return
    k0 = np.array([_x(r.Value1) for _, r in recs])
    k = raise_to(floor([g for g, _ in recs], [r.SecondGlyph for _, r in recs], k0, False), k0)
    for (_, rec), value, before in zip(recs, k, k0, strict=True):
        if value != before:
            _set_x(rec, value)
            stats["pairs"] += 1


def _members(class_def, glyphs, count: int, floor, zero: bool) -> list[list[str]]:
    """The glyphs with ink in each class, in glyph-ID order. Class 0 stays empty unless zero:
    in ClassDef1 class 0 holds the covered glyphs without a class, and its cells are kerned."""
    out = [[] for _ in range(count)]
    for g in glyphs:
        c = class_def.get(g, 0)
        if (c or zero) and floor.inked(g):
            out[c].append(g)
    return out


def _kern_classes(font, st, floor, singles, exceptions) -> None:
    """Format 2: the cells keep their values; a member pair that collides gets an exception.
    Right class 0 is not here: _unkerned_collisions checks it."""
    order, meet = font.getGlyphOrder(), scripts(font)
    lefts = _members(st.ClassDef1.classDefs, st.Coverage.glyphs, st.Class1Count, floor, True)
    rights = _members(st.ClassDef2.classDefs, order, st.Class2Count, floor, False)
    flat = [g for c in range(1, st.Class2Count) for g in rights[c]]
    col = np.array([c for c in range(1, st.Class2Count) for _ in rights[c]])
    for c1 in range(st.Class1Count):
        if not lefts[c1] or not flat:
            continue
        row = st.Class1Record[c1].Class2Record
        k0 = np.tile([_x(row[c].Value1) for c in col], len(lefts[c1]))
        k = raise_to(floor(lefts[c1], flat, k0), k0)
        for i in np.flatnonzero(k != k0):
            pair = (lefts[c1][i // len(flat)], flat[i % len(flat)])
            if pair not in singles and can_meet(meet, *pair):
                exceptions[pair] = int(k[i])


def _unkerned_collisions(font, st, floor, singles, exceptions) -> None:
    """A pair that the class table does not kern (its left glyph is not in the coverage, or
    its right glyph is in class 0) gets an exception only where the ink of the two glyphs
    overlaps and did not overlap at SERF 0. Only text glyphs are checked: the glyphs in the
    cmap for a letter, a number or a punctuation character (TEXT), in pairs that can_meet.

    The kern of these pairs is 0 (no class 0 cell has a value). Only a pair with a box gap
    less than 0 at the serif master can overlap, so the profiles are compared for those.
    """
    text = {g for u, g in font.getBestCmap().items() if unicodedata.category(chr(u))[0] in TEXT}
    inked = [g for g in font.getGlyphOrder() if g in text and floor.inked(g)]
    covered, classes, meet = set(st.Coverage.glyphs), st.ClassDef2.classDefs, scripts(font)
    white_r = np.array([floor.ps[g].advance - floor.ps[g].box[1] for g in inked])
    white_l = np.array([floor.ps[g].box[0] for g in inked])
    free_l = np.array([g not in covered for g in inked])
    free_r = np.array([not classes.get(g, 0) for g in inked])
    near = (white_r[:, None] + white_l[None, :] < 0) & (free_l[:, None] | free_r[None, :])
    pairs = [(inked[i], inked[j]) for i, j in np.argwhere(near)
             if (inked[i], inked[j]) not in singles and can_meet(meet, inked[i], inked[j])]
    if not pairs:
        return
    zero = np.zeros(len(pairs), dtype=int)
    f = floor([a for a, _ in pairs], [b for _, b in pairs], zero, product=False, min_gap=0)
    for pair, value in zip(pairs, raise_to(f, zero), strict=True):
        if value > 0:
            exceptions[pair] = int(value)


def _kern_master(font, floor, stats) -> dict:
    subtables = _subtables(font)
    singles = set()
    for st in subtables:
        if st.Format == 1:
            _kern_pairs(st, floor, stats)
            for left, ps in zip(st.Coverage.glyphs, st.PairSet, strict=True):
                singles.update((left, r.SecondGlyph) for r in ps.PairValueRecord)
    st2 = next(st for st in subtables if st.Format == 2)
    exceptions = {}
    _kern_classes(font, st2, floor, singles, exceptions)
    _unkerned_collisions(font, st2, floor, singles, exceptions)
    return exceptions


def _add_exceptions(masters: dict, exceptions: dict) -> None:
    """One new format 1 subtable before the class subtable, with the same pairs in all masters."""
    pairs = sorted({p for found in exceptions.values() for p in found})
    if not pairs:
        return
    for key, font in masters.items():
        found = exceptions.get(key, {})
        values = {}
        for left, right in pairs:
            value = found.get((left, right), pair_value(font, left, right))
            rec = ValueRecord()
            rec.XAdvance = value
            values[left, right] = (rec, None)
        st = buildPairPosGlyphsSubtable(values, font.getReverseGlyphMap(), valueFormat1=4)
        ext = ot.ExtensionPos()
        ext.Format, ext.ExtensionLookupType, ext.ExtSubTable = 1, 2, st
        lookup = kern_lookup(font)
        at = next(i for i, s in enumerate(_subtables(font)) if s.Format == 2)
        lookup.SubTable.insert(at, ext)
        lookup.SubTableCount = len(lookup.SubTable)


def kern_masters(masters: dict, refs: dict) -> dict:
    """Kern the SERF 40 and 100 masters in place; masters[(wght, serf)], refs[wght] = LatoVar."""
    stats = Counter()
    exceptions, ref_shapes = {}, {}
    for (w, serf), font in sorted(masters.items()):
        if serf == 0:
            continue
        ref = refs[w]
        ys = rows(ref)
        shapes = ref_shapes.setdefault(w, _Shapes(ref, ys))
        exceptions[w, serf] = _kern_master(font, _Floor(shapes, _Shapes(font, ys)), stats)
    _add_exceptions(masters, exceptions)
    stats["exceptions"] = len({p for found in exceptions.values() for p in found})
    return dict(stats)
