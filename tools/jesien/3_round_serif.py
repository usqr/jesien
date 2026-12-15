"""Throwaway spike v2: flat serifs, round inner angles (Lato motif). Run in lato-var. Args: workdir outdir"""
import sys, os, copy
from fontTools.ttLib import newTable
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "1_study.py")).read()
exec(src[:src.index("def serif(C,item")])  # outlines, terminals, plan
out = sys.argv[2]
# reach, thickness, tip radius, join radius
Q = {100: (120, 20, 8, 45), 400: (150, 78, 46, 62), 900: (140, 130, 70, 70)}

def half(xin, x, y, v, sg, L, t, r1, r2, X):
    """one half serif: sharp base corner, round tip, round join"""
    r1 = min(r1, L * .45); r2 = min(r2, L * .45)
    tip = X(t) + sg * L
    return [(xin(0), y), (X(0) + sg * L, y), (tip, y + v * (t - r1)), (tip, y + v * t), (tip - sg * r1, y + v * t),
            (X(t) + sg * r2, y + v * t), (X(t), y + v * t), (X(t + r2), y + v * (t + r2)), (xin(t + r2), y + v * (t + r2))]
ON = [1, 1, 1, 0, 1, 1, 0, 1, 1]

def serif(C, item, w, k):
    lv, e, side = item; p, on = C[e[0]]; fl = sorted([p[e[1]], p[e[2]]]); y = fl[0][1]
    v = 1 if lv == "b" else -1; sg = 1 if side == "R" else -1; ix = sg > 0
    def edge(h):
        xs = flat_at(p, on, y + v * h)
        return max(zip(xs[::2], xs[1::2]), key=lambda s: min(s[1], fl[1][0]) - max(s[0], fl[0][0]))
    e1, e2 = edge(110), edge(190); sl = 0 if lv == "f" else (e2[ix] - e1[ix]) / 80
    x0 = fl[0][0] if lv == "f" else e1[ix] - sl * 110
    if abs(sl) > .9: sl, x0 = 0, fl[ix][0]
    half_w = min(e1[1] - e1[0], W_STEM[w]) / 2
    if not k: return [(e1[ix] - sg * half_w, y + v * 110 + 2 * (i == 8)) for i in range(9)]
    L, t, r1, r2 = Q[w]; X = lambda h: x0 + sl * h
    return half(lambda h: X(h) - sg * half_w, x0, y, v, sg, L * k, t, r1, r2, X)
W_STEM = {100: 24, 400: 185, 900: 320}

def beak(C, tok, w, k):
    best = None; T = tok[0] == "T"; sg = 1 if tok[1] == "R" else -1
    for p, on in C:
        for i in range(len(p)):
            a, b_ = p[i], p[(i + 1) % len(p)]
            if on[i] and on[(i + 1) % len(p)] and abs(a[0] - b_[0]) < 40 and 10 < abs(a[1] - b_[1]) < 330:
                ys = sorted((a[1], b_[1])); s = (ys[1] if T else -ys[0]) * 10 + sg * a[0]
                if best is None or s > best[0]: best = (s, a[0], ys)
    _, x, (lo_, hi) = best; o_, n_ = (hi, lo_) if T else (lo_, hi); v = -1 if T else 1
    L, t, r1, r2 = Q[w]; t *= 1.05
    if not k: return [(x - sg * 40, (lo_ + hi) / 2 + 2 * (i == 8)) for i in range(9)]
    D = L * .8 * k; r1 = min(r1, D * .45); r2 = min(r2, D * .45); i = x - sg * t; f = n_ + v * D
    return [(x, o_), (x, f), (i + sg * r1, f), (i, f), (i, f - v * r1), (i, n_ + v * r2), (i, n_), (i - sg * r2, n_), (i - sg * r2, o_)]

def area(p): return sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) / 2

def glyph(g, w, pos):
    k = {0: 0, 40: .4, 100: 1}[pos]; val, adv = outline(W[w], g); C = conts(val); ch = base_of.get(g, "x")
    if pos == 100:  # contrast: y from a lighter weight
        h = "x" if ch.islower() else "H"; r = height(W[w], h) / height(Y[w], h)
        C = [([(a[0], b_[1] * (r if b_[1] > 0 else 1)) for a, b_ in zip(p, q)], on) for (p, on), (q, _) in zip(C, conts(outline(Y[w], g)[0]))]
    items = PLAN[g]; tight = .62 if ch in "vwxykKMWmAVXY" else 1; add = []
    for it in items:
        f = (lambda z: beak(C, it[2], w, z)) if it[0] == "beak" else (lambda z: serif(C, it, w, z * tight))
        pts, on = f(k), ON
        if area(f(1)) < 0: pts, on = pts[::-1], ON[::-1]
        add.append((pts, on))
    s = (.46 if ch in "vwxyVWXYA" else .3) * Q[w][0] * k; sides = {i[2] for i in items if i[0] != "beak"}
    l, r = s * bool(sides & {"L", "F"}), s * ("R" in sides); pen = TTGlyphPen(None)
    for pts, on in C + add:
        z = [(round(x + l), round(y)) for x, y in pts]; pen.moveTo(z[0]); buf = []
        for pt, o_ in list(zip(z, on))[1:]:
            buf.append(pt)
            if o_: (pen.lineTo(pt) if len(buf) == 1 else pen.qCurveTo(*buf)); buf = []
        if buf: pen.qCurveTo(*buf, z[0])
        pen.closePath()
    if pos == 0: assert all(abs(area(p)) < .01 for p, _ in add), g  # no added ink at SERF 0
    return pen.glyph(dropImpliedOnCurves=False), round(adv + l + r)

ds = DesignSpaceDocument()
ds.addAxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=900)
ds.addAxisDescriptor(tag="SERF", name="Serif", minimum=0, default=100, maximum=100)
for w in (400, 100, 900):
    for pos in (100, 40, 0):
        m = copy.deepcopy(W[w])
        for t in ("STAT", "fvar", "avar", "gvar", "HVAR", "MVAR"):
            if t in m: del m[t]
        for g in order:
            q, adv = glyph(g, w, pos); m["glyf"][g] = q; q.recalcBounds(m["glyf"]); m["hmtx"][g] = (adv, getattr(q, "xMin", 0))
        for n in m["name"].names:
            if n.nameID in (1, 4, 16): n.string = "Serif Spike"
            if n.nameID == 6: n.string = "SerifSpike-Regular"
        fn = f"{OUT}/{w}-{pos}.ttf"; m.save(fn)
        ds.addSourceDescriptor(path=fn, name=f"{w}-{pos}", location={"Weight": w, "Serif": pos})
ds.write(OUT + "/r.designspace"); vf = vbuild(OUT + "/r.designspace")[0]
for q in vf["glyf"].glyphs.values():
    if getattr(q, "numberOfContours", 0) > 0: q.flags[0] |= 0x40
av = newTable("avar"); av.majorVersion, av.minorVersion = 1, 0
av.segments = {"wght": TTFont(SRC)["avar"].segments["wght"], "SERF": {-1: -1, 0: 0, 1: 1}}; vf["avar"] = av
vf.save(out + "/SerifSpike2.ttf"); vf.flavor = "woff2"; vf.save(out + "/SerifSpike2.woff2"); 
a = TTFont(SRC); n = sum(1 for g in order if not vf["gvar"].variations.get(g) and vf["glyf"][g].numberOfContours > 0)
assert n == 0, f"{n} glyphs do not vary"
for w_ in (100, 250, 400, 650, 900):
    x, y_ = vf.getGlyphSet(location=dict(wght=w_, SERF=0)), a.getGlyphSet(location=dict(wght=w_))
    for c, g in vf.getBestCmap().items():
        h = a.getBestCmap()[c]; assert abs(x[g].width - y_[h].width) <= 1, (g, w_)
        P, R_ = conts((lambda q: (x[g].draw(q), q.value)[1])(DecomposingRecordingPen(x))), conts((lambda q: (y_[h].draw(q), q.value)[1])(DecomposingRecordingPen(y_)))
        base = P[:len(R_)]; extra = P[len(R_):]
        assert all(abs(area(p)) < 400 for p, _ in extra), (g, w_, "ink")
print("checks passed")
