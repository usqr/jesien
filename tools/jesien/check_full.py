"""Checks for the full font. Run in lato-var. Args: refs.py font [source]"""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
s = open(sys.argv[1]).read(); exec(s[s.index("class Flat"):s.index("def bb(")])
A = TTFont("build/LatoVar/fonts/LatoVar[wght].ttf"); B = TTFont(sys.argv[2]); order = A.getGlyphOrder(); assert order == B.getGlyphOrder()
def flat(gs, g):
    f = Flat(gs); gs[g].draw(f); return f.c
def spans(gs, C, v, ax):  # the same as in refs.py, for an outline that is flat already
    xs = []
    for c in C:
        for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
            if (y0 <= v < y1) or (y1 <= v < y0): xs.append((x0 + (v - y0) * (x1 - x0) / (y1 - y0), 1 if y1 > y0 else -1))
    xs.sort(); w = 0; out = []
    for x, d in xs:
        if w == 0: s_ = x
        w += d
        if w == 0 and x - s_ > .5:
            if out and s_ - out[-1][1] < .5: out[-1] = (out[-1][0], x)
            else: out.append((s_, x))
    return out
name = {}
for c, g in A.getBestCmap().items(): name.setdefault(g, chr(c))
lab = lambda g: name.get(g, g)
tot = lambda q: sum(b - a for a, b in q)
diff, adv, slit, stat = set(), set(), set(), []
for w in (100, 400, 900):
    a, b, f = A.getGlyphSet(location=dict(wght=w)), B.getGlyphSet(location=dict(wght=w, SERF=0)), B.getGlyphSet(location=dict(wght=w, SERF=100))
    for g in order:
        if abs(a[g].width - b[g].width) > 1: adv.add(lab(g))
        oa, ob, of = flat(a, g), flat(b, g), flat(f, g); ys = [q[1] for c in oa + ob for q in c] or [0]; rows = range(int(min(ys)) + 3, int(max(ys)), 31); n = 0
        for y in rows:
            P, R = spans(a, oa, y + .5, 0), spans(b, ob, y + .5, 0)
            if not P and not R: continue
            if len(P) != len(R) or any(abs(i[0] - j[0]) + abs(i[1] - j[1]) > 6 for i, j in zip(P, R)):
                near = [tot(spans(a, oa, y + .5 + e, 0)) for e in (-3, 3)] + [tot(P)]
                if not min(near) - 9 <= tot(R) <= max(near) + 9: diff.add(lab(g))
            if A["glyf"][g].isComposite(): continue
            F = spans(f, of, y + .5, 0); lim = 5 if w == 100 else 22
            bad = lambda S_: sum(q[0] - p[1] < lim for p, q in zip(S_, S_[1:])) + sum(q[1] - q[0] < lim * .6 for q in S_)
            n += bad(F) > bad(P)
        if n: slit.add((lab(g), w, n))
print("SERF 0 advance differences:", len(adv), sorted(adv)[:20]); print("SERF 0 ink differences:", len(diff), " ".join(sorted(diff))[:900])
print("slits or slivers:", len(slit), " ".join(f"{g}/{w}:{n}" for g, w, n in sorted(slit, key=lambda z: -z[2]))[:2600])
cov = [g for g in order if A["glyf"][g].numberOfContours > 0 and len(B["gvar"].variations.get(g, [])) == 0]
print("glyphs without variation:", len(cov), " ".join(map(lab, cov))[:300])
