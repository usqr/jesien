"""Throwaway spike v4: light serifs and soft drops, round inner angles (Lato motif). Run in lato-var. Args: workdir outdir refs.py"""
import sys, os, copy
from fontTools.ttLib import newTable
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "1_study.py")).read()
src = src.replace("PAIR={100:100,400:330,900:560}", "PAIR={100:100,400:308,900:500}")  # more contrast
exec(src[:src.index("def serif(C,item")])  # outlines, terminals, plan
out = sys.argv[2]
# reach, thickness, tip radius, join radius
Q = {100: (116, 16, 7, 42), 400: (146, 60, 36, 58), 900: (136, 98, 56, 66)}

ON = [1, 1, 1, 0, 1, 1, 0, 1, 1]
DIAG = {100: .8, 400: .74, 900: .62}; GAP = {100: 120, 400: 110, 900: 84}

def serif(C, item, w, k, room):
    """half serif: base on the line at every SERF value, vertical tip, joins that follow the stroke"""
    lv, e, side = item; p, on = C[e[0]]; fl = sorted([p[e[1]], p[e[2]]]); y = fl[0][1]
    v = 1 if lv == "b" else -1; sg = 1 if side == "R" else -1; ix = int(sg > 0)
    def edge(h):
        xs = flat_at(p, on, y + v * h)
        return max(zip(xs[::2], xs[1::2]), key=lambda s: min(s[1], fl[1][0]) - max(s[0], fl[0][0]))
    e1, e2 = edge(110), edge(190); sl = 0 if lv == "f" else (e2[ix] - e1[ix]) / 80
    if abs(sl) < .03: sl = 0
    x0 = fl[0][0] if lv == "f" else e1[ix] - sl * 110
    X = lambda h: x0 + sl * h
    half_w = min(e1[1] - e1[0], W_STEM[w]) / 2; mid = lambda h: X(h) - sg * half_w
    L, t, r1, r2 = Q[w]; z = 1 if k in (0, 1) else .82; t, r1, r2 = t * z, r1 * z, r2 * z  # thin short serif
    if sl: L *= DIAG[w]; k = .52 if 0 < k < 1 else k
    L = min(L, room + (x0 - fl[ix][0]) * -sg) * k
    tip = X(t / 2 if sl else 0) + sg * L; top = max((tip - X(t)) * sg, 0)  # free length of the serif top
    r1 = min(r1, t * .6, top * .42); j = min(r2 * (1.25 if sl * sg < 0 else 1), top - r1)
    n = (1 + sl * sl) ** .5; up = j / n  # same tangent length on the serif and on the stroke
    pts = [(mid(0), y), (tip, y), (tip, y + v * (t - r1)), (tip, y + v * t), (tip - sg * r1, y + v * t),
           (X(t) + sg * j, y + v * t), (X(t), y + v * t), (X(t + up), y + v * (t + up)), (mid(t + up), y + v * (t + up))]
    if k: return pts
    safe = lambda h: fl[ix][0] if h < 2 else (x0 if lv == "f" else min(edge(h)[ix] * sg, (fl[ix][0] + (0 if sl * sg < 0 else sl * h)) * sg) * sg) - sg
    hs = [0, 0, 4, 8, 8, 8, 8, 14, 14]  # SERF 0: a flat strip on the line, in the stroke
    return [(mid(h) if i in (0, 8) else safe(h), y + v * h) for i, h in enumerate(hs)]
W_STEM = {100: 24, 400: 185, 900: 320}

def beak(C, tok, w, k, low):
    lim = height(W[w], "x" if low else "H"); best = None; T = tok[0] == "T"; sg = 1 if tok[1] == "R" else -1
    for p, on in C:
        for i in range(len(p)):
            a, b_ = p[i], p[(i + 1) % len(p)]
            if on[i] and on[(i + 1) % len(p)] and abs(a[0] - b_[0]) < 40 and 10 < abs(a[1] - b_[1]) < 330:
                ys = sorted((a[1], b_[1]))
                if ys[0] < -5 or ys[1] > lim + 5: continue  # not on accents or ogoneks
                s = (ys[1] if T else -ys[0]) * 10 + sg * a[0]
                if best is None or s > best[0]: best = (s, a[0], ys)
    _, x, (lo_, hi) = best; o_, n_ = (hi, lo_) if T else (lo_, hi); v = -1 if T else 1
    L, t, r1, r2 = Q[w]; t *= 1.05
    D = L * .8 * k; r1 = min(r1, D * .45); r2 = min(r2, D * .45); i = x - sg * t; f = n_ + v * D
    return [(x, o_), (x, f), (i + sg * r1, f), (i, f), (i, f - v * r1), (i, n_ + v * r2), (i, n_), (i - sg * r2, n_), (i - sg * r2, o_)]

def thin(C, V):
    """diagonal stress: rising strokes take their width from the lighter weight; the ends stay centred"""
    out_ = []
    for (p, on), (q, _) in zip(C, V):
        ys = [a[1] for a in p]; lo_, hi = min(ys), max(ys); mean = lambda z, y: (lambda m: sum(m) / len(m))([a[0] for a, b_ in zip(z, p) if abs(b_[1] - y) < 3])
        if hi - lo_ < 600: out_.append((p, on)); continue
        b0, b1, c0, c1 = mean(p, lo_), mean(p, hi), mean(q, lo_), mean(q, hi)
        if b1 - b0 < 150: out_.append((p, on)); continue
        f = lambda y: (b0 - c0) + ((b1 - c1) - (b0 - c0)) * (y - lo_) / (hi - lo_)
        out_.append(([(d[0] + f(a[1]), a[1]) for a, d in zip(p, q)], on))
    return out_

def rooms(C, items, w):
    """free space for each serif: facing serifs keep a gap"""
    T = [(it, sorted([C[it[1][0]][0][it[1][1]], C[it[1][0]][0][it[1][2]]])) for it in items if it[0] != "beak"]; r = []
    for it in items:
        if it[0] == "beak": r.append(0); continue
        me = sorted([C[it[1][0]][0][it[1][1]], C[it[1][0]][0][it[1][2]]]); y = me[0][1]; best = 999
        for o_, f in T:
            if abs(f[0][1] - y) > 3 or f == me: continue
            d = f[0][0] - me[1][0] if it[2] == "R" else me[0][0] - f[1][0]
            if d > 0: best = min(best, (d - GAP[w]) / 2)
        r.append(max(best, 20))
    return r

# free stroke ends: contour, outer end point, inner end point, size
ENDS = {"a": [(0, 8, 12, 1)], "c": [(0, 0, 42, 1)], "f": [(0, 14, 13, 1)], "g": [(3, 5, 1, .72)], "j": [(0, 12, 11, 1)], "r": [(0, 0, 19, 1)],
        "s": [(0, 0, 64, .96), (0, 34, 30, .96)], "C": [(0, 27, 23, 1.12)], "G": [(0, 33, 29, 1.12)], "J": [(0, 18, 12, 1.08)], "S": [(0, 0, 62, 1.1), (0, 33, 29, 1.1)]}
RAD = {100: 28, 400: 76, 900: 120}
import math

def walk(p, on, i, d, dist):
    """point on the outline at a distance from point i, in direction d"""
    n = len(p); cur = p[i]; left = dist
    while True:
        seg = []
        while True:
            i = (i + d) % n; seg.append(p[i])
            if on[i]: break
        offs = seg[:-1]; a = cur; line = []
        for m, c in enumerate(offs):
            e = seg[-1] if m == len(offs) - 1 else ((c[0] + offs[m + 1][0]) / 2, (c[1] + offs[m + 1][1]) / 2)
            line += [tuple((1 - u) ** 2 * a[v] + 2 * u * (1 - u) * c[v] + u * u * e[v] for v in (0, 1)) for u in (z / 10 for z in range(1, 11))]; a = e
        for q in line or [seg[-1]]:
            h = math.dist(cur, q)
            if h >= left: return tuple(cur[v] + (q[v] - cur[v]) * left / h for v in (0, 1))
            left -= h; cur = q

def drop(C, end, w, full):
    """soft drop: round end, tangent to the outer edge, with a neck on the two edges; also moves the old end into it"""
    ci, out_, inn, size = end; p, on = C[ci]; R = RAD[w] * size; n = len(p)
    d_out = 1 if (out_ - inn) % n < n * .6 else -1  # away from the end
    t0, t1 = p[out_], walk(p, on, out_, d_out, R * .5)
    a = math.atan2(t0[1] - t1[1], t0[0] - t1[0])  # direction of the stroke end
    dx, dy = math.cos(a), math.sin(a); side = 1 if (p[inn][0] - p[out_][0]) * -dy + (p[inn][1] - p[out_][1]) * dx > 0 else -1
    c = (t0[0] - side * dy * R, t0[1] + side * dx * R)
    qo, qi = walk(p, on, out_, d_out, R * 2), walk(p, on, inn, -d_out, R * 1.9)
    if not full:  # hidden in the stroke
        m = ((qo[0] + qi[0]) / 2, (qo[1] + qi[1]) / 2); f = {100: .2, 400: .06, 900: .04}[w]; sh = lambda z: (m[0] + (z[0] - c[0]) * f, m[1] + (z[1] - c[1]) * f)
    else: sh = lambda z: z
    def tangent(q, s_):
        b = math.atan2(q[1] - c[1], q[0] - c[0]); al = math.acos(min(1, R / max(math.dist(q, c), R)))
        rel = [((b + k_ * al - a) * s_) % (2 * math.pi) for k_ in (1, -1)]
        return min(rel, key=lambda z: abs(z - math.pi / 2))
    A, B = tangent(qi, side), tangent(qo, -side); N = 6; st = (A + B) / N; pts, o_ = [qi], [1]
    at = lambda z, rr: (c[0] + rr * math.cos(a + side * z), c[1] + rr * math.sin(a + side * z))
    for k_ in range(N + 1):
        if k_: pts.append(at(A - st * (k_ - .5), R / math.cos(st / 2))); o_.append(0)
        pts.append(at(A - st * k_, R)); o_.append(1)
    pts.append(qo); o_.append(1)
    if full:
        i = inn  # keep the old end inside the dot
        while i != out_:
            f_ = min(1, R * .85 / max(math.dist(p[i], c), 1))
            p[i] = (c[0] + (p[i][0] - c[0]) * f_, c[1] + (p[i][1] - c[1]) * f_); i = (i + d_out) % n
    return [sh(z) for z in pts], o_

def area(p): return sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) / 2

def glyph(g, w, pos):
    k = {0: 0, 40: .4, 100: 1}[pos]; val, adv = outline(W[w], g); C = conts(val); ch = base_of.get(g, "x")
    if pos == 100:  # contrast: y from a lighter weight
        h = "x" if ch.islower() else "H"; r = height(W[w], h) / height(Y[w], h)
        C = [([(a[0], b_[1] * (r if b_[1] > 0 else 1)) for a, b_ in zip(p, q)], on) for (p, on), (q, _) in zip(C, conts(outline(Y[w], g)[0]))]
        if ch in "vwxyAVWXY": C = thin(C, conts(outline(Y[w], g)[0]))
    items = PLAN[g]; rm = rooms(C, items, w); add = []
    for it, ro in zip(items, rm):
        f = (lambda z: beak(C, it[2], w, z, ch.islower())) if it[0] == "beak" else (lambda z: serif(C, it, w, z, ro))
        pts, on = f(k), ON
        if area(f(1)) < 0: pts, on = pts[::-1], ON[::-1]
        add.append((pts, on))
    for end in ENDS.get(ch, []):
        C = [(list(p), on) for p, on in C]; pts, on = drop(C, end, w, pos == 100)
        if area(pts) < 0: pts, on = pts[::-1], on[::-1]
        add.append((pts, on))
    s = (.6 if ch in "vwxyVWXYAkKR" else {100: .3, 400: .3, 900: .46}[w]) * Q[w][0] * k; sides = {i[2] for i in items if i[0] != "beak"}
    l, r = s * bool(sides & {"L", "F"}), s * ("R" in sides); x_ = {100: 4, 400: 14, 900: 44}[w] * (pos == 100); l += x_ * (ch in "asSjJ"); r += x_ * (ch in "cfgrCG"); pen = TTGlyphPen(None)
    for pts, on in C + add:
        z = [(round(x + l), round(y)) for x, y in pts]; pen.moveTo(z[0]); buf = []
        for pt, o_ in list(zip(z, on))[1:]:
            buf.append(pt)
            if o_: (pen.lineTo(pt) if len(buf) == 1 else pen.qCurveTo(*buf)); buf = []
        if buf: pen.qCurveTo(*buf, z[0])
        pen.closePath()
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
vf.save(out + "/SerifSpike4.ttf"); vf.flavor = "woff2"; vf.save(out + "/SerifSpike4.woff2"); 

from fontTools.pens.basePen import BasePen
refs = open(sys.argv[3]).read(); exec(refs[refs.index("class Flat"):refs.index("def bb(")])
a = TTFont(SRC); bad = set()
for w_ in (100, 250, 400, 650, 900):
    x, y_ = vf.getGlyphSet(location=dict(wght=w_, SERF=0)), a.getGlyphSet(location=dict(wght=w_))
    for c, g in vf.getBestCmap().items():
        h = a.getBestCmap()[c]; assert abs(x[g].width - y_[h].width) <= 1, (g, w_)
        for yy in range(-350, 1480, 13):
            P, R_ = spans(x, g, yy + .5, 0), spans(y_, h, yy + .5, 0)
            if len(P) != len(R_) or any(abs(i[0] - j[0]) + abs(i[1] - j[1]) > 5 for i, j in zip(P, R_)):
                near = [spans(y_, h, yy + .5 + e, 0) for e in (-2, 2)]  # allow 2 units in y on almost horizontal edges
                tot = lambda q: sum(b_ - a_ for a_, b_ in q)
                if not min(map(tot, near)) - 6 <= tot(P) <= max(map(tot, near)) + 6: bad.add((chr(c), w_, yy, round(tot(P) - tot(R_))))
print("SERF 0 ink differences:", len(bad), sorted(bad)[:8])
lift = set()
for w_ in (100, 400, 900):
    for sv in (5, 26, 40, 70, 100):
        x = vf.getGlyphSet(location=dict(wght=w_, SERF=sv))
        for c in "nHmhilfrTIPF" + ("xAXkK" if sv > 20 else ""):
            lo_, up = (sum(q[1] - q[0] for q in spans(x, vf.getBestCmap()[ord(c)], h, 0)) for h in (1.5, Q[w_][1] * .4))
            if lo_ < up * .93 - 3: lift.add((c, w_, sv))
print("lifted serifs:", sorted(lift))
