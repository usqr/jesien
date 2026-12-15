"""Jesien serif kerning: each pair keeps its LatoVar gap relative to the nn gap.

Design: docs/superpowers/specs/2026-12-15-jesien-serif-kerning-design.md
Part 1: ink profiles, the gap measure and the kern solver.
"""
from collections import Counter
from typing import NamedTuple

import numpy as np
from fontTools.otlLib.builder import buildPairPosGlyphsSubtable
from fontTools.pens.basePen import BasePen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.otBase import ValueRecord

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
    return _Gap(b, cap)(k)


class _Gap:
    """The gap measure of fixed pairs, for many kerns: the masks are made one time."""

    def __init__(self, b: np.ndarray, cap: float):
        self.valid = ~np.isnan(b)
        self.b = np.where(self.valid, b, cap).astype(np.float32)  # a row without ink adds 0
        self.count, self.cap = self.valid.sum(axis=1), cap

    def __call__(self, k: np.ndarray) -> np.ndarray:
        k = np.asarray(k, dtype=np.float32)[:, None]
        less = np.minimum(self.b + k, self.cap) - self.cap  # 0 for rows without ink
        return self.cap + np.where(self.valid, less, 0).sum(axis=1) / self.count


def solve(b: np.ndarray, target: np.ndarray, cap: float, limit: np.ndarray,
          prefer: np.ndarray | None = None) -> np.ndarray:
    """The integer kern that gives the target gap, with the collision limit and the ZERO rule.

    If all rows are wider than cap at the kern, the gap does not change with more kern.
    Then any larger kern also gives the target, and the kern is prefer when that is larger.
    """
    measure = _Gap(b, cap)
    lo, hi = np.full(len(b), -1000), np.full(len(b), 1000)
    while (hi - lo > 1).any():
        mid = (lo + hi) // 2
        low = measure(mid) < target
        lo, hi = np.where(low, mid, lo), np.where(low, hi, mid)
    nearer = np.abs(measure(lo) - target) <= np.abs(measure(hi) - target)
    k = np.where(nearer, lo, hi)
    if prefer is not None:
        flat = measure(np.full(len(b), 1000)) - measure(k) < 0.5
        k = np.where(flat, np.maximum(k, prefer), k)
    k = np.maximum(k, np.ceil(limit - np.nanmin(b, axis=1)))
    return np.where(np.abs(k) < ZERO, 0, k).astype(int)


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


def counter_width(font, ys) -> float:
    """The width of the n counter at half the x-height: the CAP of the gap measure."""
    glyphs, name = font.getGlyphSet(), font.getBestCmap()[ord("n")]
    pen = _Edges(glyphs)
    glyphs[name].draw(pen)
    y = font["OS/2"].sxHeight / 2
    xs = sorted(x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                for x0, y0, x1, y1 in pen.edges if min(y0, y1) <= y < max(y0, y1))
    return xs[2] - xs[1]


def _bases(lefts: list[Profile], rights: list[Profile], product: bool = True) -> np.ndarray:
    """d(y) with kern 0: for every pair of lefts × rights, shape (nL * nR, R),
    or with product=False for each pair (lefts[i], rights[i]), shape (N, R)."""
    right = np.array([p.right for p in lefts])
    adv = np.array([p.advance for p in lefts], dtype=float)
    left = np.array([p.left for p in rights])
    if product:
        b = ((adv[:, None] - right)[:, None, :] + left[None, :, :]).reshape(-1, right.shape[1])
        pair = lambda i: (lefts[i // len(rights)], rights[i % len(rights)])  # noqa: E731
    else:
        b = adv[:, None] - right + left
        pair = lambda i: (lefts[i], rights[i])  # noqa: E731
    for i in np.flatnonzero(np.isnan(b).all(axis=1)):  # no common row: the box gap
        lp, rp = pair(i)
        b[i, 0] = lp.advance - lp.box[1] + rp.box[0]
    return b


class _Solver:
    """The kern of pairs at one serif master, with the relative gap."""

    def __init__(self, ref_shapes, shapes, cap, n):
        self.p0, self.ps, self.cap = ref_shapes, shapes, cap
        zero = np.array([0])
        self.shift = (gap(_bases([shapes[n]], [shapes[n]]), zero, cap)
                      - gap(_bases([ref_shapes[n]], [ref_shapes[n]]), zero, cap))[0]

    def inked(self, name: str) -> bool:
        return self.p0[name].box is not None and self.ps[name].box is not None

    def __call__(self, lefts: list[str], rights: list[str], k0: np.ndarray,
                 product: bool = True) -> np.ndarray:
        """Kerns for lefts × rights (or for zip(lefts, rights)); k0 has one value for each pair."""
        b0 = _bases([self.p0[g] for g in lefts], [self.p0[g] for g in rights], product)
        bs = _bases([self.ps[g] for g in lefts], [self.ps[g] for g in rights], product)
        target = gap(b0, k0, self.cap) + self.shift
        limit = np.minimum(np.nanmin(b0, axis=1) + k0, MIN_GAP)
        return solve(bs, target, self.cap, limit, k0)


def _kern_pairs(st, solve_pairs, stats) -> None:
    """Format 1: a new value for each pair with ink, all pairs of the subtable at one time."""
    recs = [(left, r) for left, ps in zip(st.Coverage.glyphs, st.PairSet, strict=True)
            for r in ps.PairValueRecord
            if solve_pairs.inked(left) and solve_pairs.inked(r.SecondGlyph)]
    if not recs:
        return
    k0 = np.array([_x(r.Value1) for _, r in recs])
    k = solve_pairs([g for g, _ in recs], [r.SecondGlyph for _, r in recs], k0, product=False)
    for (_, rec), value in zip(recs, k, strict=True):
        _set_x(rec, value)
    stats["pairs"] += len(recs)


def _members(class_def, glyphs, count: int, solve_pairs) -> list[list[str]]:
    """The glyphs with ink in each class, in glyph-ID order; class 0 stays empty."""
    out = [[] for _ in range(count)]
    for g in glyphs:
        c = class_def.get(g, 0)
        if c and solve_pairs.inked(g):
            out[c].append(g)
    return out


def _kern_classes(font, st, solve_pairs, singles, stats) -> dict:
    """Format 2: a new value for each cell from the key glyphs, and the member exceptions."""
    order = font.getGlyphOrder()
    rank = {g: i for i, g in enumerate(order)}
    lefts = _members(st.ClassDef1.classDefs, sorted(st.Coverage.glyphs, key=rank.get),
                     st.Class1Count, solve_pairs)
    rights = _members(st.ClassDef2.classDefs, order, st.Class2Count, solve_pairs)
    cols = [c for c in range(1, st.Class2Count) if rights[c]]
    flat = [g for c in cols for g in rights[c]]
    col_of = np.repeat(np.arange(len(cols)), [len(rights[c]) for c in cols])
    key_at = np.cumsum([0] + [len(rights[c]) for c in cols[:-1]])
    exceptions = {}
    for c1 in range(1, st.Class1Count):
        if not lefts[c1]:
            continue
        row = st.Class1Record[c1].Class2Record
        k0 = np.array([_x(row[c].Value1) for c in cols])
        k = solve_pairs(lefts[c1], flat, np.tile(k0[col_of], len(lefts[c1])))
        k = k.reshape(len(lefts[c1]), len(flat))
        cell = k[0, key_at]
        for j, c in enumerate(cols):
            stats["new_cells"] += bool(cell[j]) and not k0[j]
            _set_x(row[c], cell[j])
        stats["cells"] += len(cols)
        far = np.argwhere(np.abs(k - cell[col_of][None, :]) > EXC)
        for i, j in far:
            pair = (lefts[c1][i], flat[j])
            if pair not in singles:
                exceptions[pair] = int(k[i, j])
    return exceptions


def _kern_master(font, solve_pairs, stats) -> dict:
    subtables = _subtables(font)
    singles = set()
    for st in subtables:
        if st.Format == 1:
            _kern_pairs(st, solve_pairs, stats)
            for left, ps in zip(st.Coverage.glyphs, st.PairSet, strict=True):
                singles.update((left, r.SecondGlyph) for r in ps.PairValueRecord)
    st2 = next(st for st in subtables if st.Format == 2)
    if st2.ValueFormat1 & 4 == 0:
        st2.ValueFormat1 |= 4
    return _kern_classes(font, st2, solve_pairs, singles, stats)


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
        n = ref.getBestCmap()[ord("n")]
        shapes = ref_shapes.setdefault(w, _Shapes(ref, ys))
        solve_pairs = _Solver(shapes, _Shapes(font, ys), counter_width(ref, ys), n)
        exceptions[w, serf] = _kern_master(font, solve_pairs, stats)
    _add_exceptions(masters, exceptions)
    stats["exceptions"] = len({p for found in exceptions.values() for p in found})
    return dict(stats)
