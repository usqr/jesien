"""Throwaway spike v6: balanced s, clean diagonal joins, round inner angles (Lato motif). Run in lato-var. Args: workdir outdir refs.py"""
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
ENDS = {"a": [(0, 8, 12, 1)], "c": [(0, 0, 42, 1)], "f": [(0, 14, 13, .84)], "g": [(3, 5, 1, .72)], "j": [(0, 12, 11, .84)], "r": [(0, 0, 19, 1)],
        "s": [(0, 0, 64, .96), (0, 34, 30, .96)], "C": [(0, 27, 23, 1.12)], "G": [(0, 33, 29, 1.12)], "J": [(0, 18, 12, 1.08)], "S": [(0, 0, 62, 1.1), (0, 33, 29, 1.1)]}
RAD = {100: 25, 400: 70, 900: 112}; EX = 1.2  # half thickness of the drop, and how much longer than thick it is
NS = 18  # outline segments in a drop
NECK = {"f": 4.1, "j": 4.2, 'J': 2.9}  # where the neck starts, in drop radii; short hooks start farther back
UNDER = .75  # part of the inner edge that becomes the lower side of the drop, in drop radii
import math
CUTS = {}
lerp = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
unit = lambda a, b: (lambda h: ((b[0] - a[0]) / h, (b[1] - a[1]) / h))(math.dist(a, b) or 1)

def to_segs(p, on):
    """outline as segments (start, control or None, end, index of the start point)"""
    n = len(p); out_ = []; i = 0
    while i < n:
        j = i + 1; offs = []
        while not on[j % n]: offs.append(p[j % n]); j += 1
        a = p[i]; tag = i
        for m, c in enumerate(offs):
            e = p[j % n] if m == len(offs) - 1 else lerp(c, offs[m + 1], .5)
            out_.append((a, c, e, tag)); a = e; tag = None
        if not offs: out_.append((a, None, p[j % n], tag))
        i = j
    return out_

def split(sg, t):
    a, c, b, tag = sg
    if c is None: m = lerp(a, b, t); return (a, None, m, tag), (m, None, b, None)
    u, v = lerp(a, c, t), lerp(c, b, t); m = lerp(u, v, t)
    return (a, u, m, tag), (m, v, b, None)

at_t = lambda sg, t: split(sg, t)[0][2]
length = lambda sg: sum(math.dist(at_t(sg, z / 8), at_t(sg, (z + 1) / 8)) for z in range(8))
node = lambda S_, i: next(k for k, z in enumerate(S_) if z[3] == i)

def find_cut(S_, k, d, dist):
    """(number of segments from node k in direction d, t) at a distance along the outline"""
    m = 0
    while True:
        sg = S_[(k + m) % len(S_)] if d > 0 else S_[(k - 1 - m) % len(S_)]; h = length(sg)
        if dist < h * .97: return m, (dist / h if d > 0 else 1 - dist / h)
        dist -= h; m += 1

def pieces(S_, k0, k1):
    n = len(S_); return [S_[(k0 + z) % n] for z in range((k1 - k0) % n)]

def subdivide(part, plan):
    out_ = []
    for sg, n in zip(part, plan):
        for z in range(n, 1, -1): a, sg = split(sg, 1 / z); out_.append(a)
        out_.append(sg)
    return out_

def plan_of(part, total):
    hs = [length(z) for z in part]; n = [1] * len(part)
    while sum(n) < total: n[max(range(len(n)), key=lambda z: hs[z] / n[z])] += 1
    fr = [0.]
    for h, c in zip(hs, n): fr += [fr[-1] + h * (z + 1) / c / sum(hs) for z in range(c)]
    return n, fr

flip = lambda S_: [(b, c, a, None) for a, c, b, _ in S_[::-1]]

def drop(S_, key, end, w, full):
    """change the stroke end into a drop: the outer edge runs into the drop, the inner edge into a soft neck"""
    ci, o_, i_, size = end
    ko, ki = node(S_, o_), node(S_, i_); n = len(S_); d = 1 if (ko - ki) % n <= (ki - ko) % n else -1  # d: from the inner to the outer point
    R0 = RAD[400] * size
    if key not in CUTS: CUTS[key] = [find_cut(S_, ko, d, R0 * .55), find_cut(S_, ki, -d, R0 * NECK.get(base_of.get(key[0], 'x'), 2.4))]
    (mo, to), (mi, ti) = CUTS[key][:2]
    if d > 0: so, si = (ko + mo) % n, (ki - 1 - mi) % n
    else: so, si = (ko - 1 - mo) % n, (ki + mi) % n
    o1, o2 = split(S_[so], to); i1, i2 = split(S_[si], ti)
    if d > 0:
        rest = [o2] + pieces(S_, so + 1, si) + [i1]
        neck = [i2] + pieces(S_, si + 1, ki); cap = pieces(S_, ki, so) + [o1]
        cap, neck = flip(cap), flip(neck)  # order: outer cut, outer point, inner point, inner cut
    else:
        rest = [i2] + pieces(S_, si + 1, so) + [o1]
        cap = [o2] + pieces(S_, so + 1, ki); neck = pieces(S_, ki, si) + [i1]
    path = cap + neck
    if len(CUTS[key]) == 2:
        pl, fr = plan_of(path, NS); tot = sum(map(length, path)); goal = (sum(map(length, cap)) + UNDER * R0) / tot
        nb = min(range(3, len(fr) - 3), key=lambda z: abs(fr[z] - goal)); CUTS[key] += [pl, fr, nb]
    pl, fr, nb = CUTS[key][2:]; new = subdivide(path, pl)
    fc, fn_ = [z / fr[nb] for z in fr[:nb + 1]], [(z - fr[nb]) / (1 - fr[nb]) for z in fr[nb:]]
    if full:
        qo, qi = cap[0][0], neck[-1][2]; dx, dy = unit(qo, cap[0][1] or cap[0][2])
        inn = neck[0][0]; sd = 1 if (inn[0] - qo[0]) * -dy + (inn[1] - qo[1]) * dx > 0 else -1; nx, ny = -dy * sd, dx * sd
        thick = abs((inn[0] - qo[0]) * nx + (inn[1] - qo[1]) * ny); R = max(RAD[w] * size, thick * .56)
        c = (qo[0] + nx * R, qo[1] + ny * R); rx, ry = qi[0] - c[0], qi[1] - c[1]
        u, v = (rx * dx + ry * dy) / R / EX, (rx * nx + ry * ny) / R; D = max(math.hypot(u, v), 1)
        pe = (math.atan2(v, u) - math.acos(1 / D)) % (2 * math.pi)
        if pe > math.pi * 1.6: pe -= 2 * math.pi
        pe = min(pe + .28, math.pi * .86)
        P = lambda f: (c[0] + R * (dx * EX * math.cos(f) + nx * math.sin(f)), c[1] + R * (dy * EX * math.cos(f) + ny * math.sin(f)))
        T = lambda f: (-dx * EX * math.sin(f) + nx * math.cos(f), -dy * EX * math.sin(f) + ny * math.cos(f))
        ph = [-math.pi / 2 + (pe + math.pi / 2) * z for z in fc]; pt = [(P(f), T(f)) for f in ph]
        A, ta = pt[-1]; ta = unit((0, 0), ta); last = neck[-1]; tq = unit(last[1] or last[0], qi); L = math.dist(A, qi)
        B = [A, (A[0] + ta[0] * L * .36, A[1] + ta[1] * L * .36), (qi[0] - tq[0] * L * .42, qi[1] - tq[1] * L * .42), qi]
        def bez(t):
            a, b, e = (lerp(B[z], B[z + 1], t) for z in range(3)); f, g = lerp(a, b, t), lerp(b, e, t)
            return lerp(f, g, t), (g[0] - f[0], g[1] - f[1])
        pt += [bez(t) for t in fn_[1:]]
        def ctrl(a, b):
            (p0, t0), (p1, t1) = a, b; den = t0[0] * t1[1] - t0[1] * t1[0]
            if abs(den) > 1e-6 * math.hypot(*t0) * math.hypot(*t1):
                z = ((p1[0] - p0[0]) * t1[1] - (p1[1] - p0[1]) * t1[0]) / den; q = (p0[0] + t0[0] * z, p0[1] + t0[1] * z)
                if z > 0 and (p1[0] - q[0]) * t1[0] + (p1[1] - q[1]) * t1[1] > 0: return q
            return lerp(p0, p1, .5)
        new = [(a[0], ctrl(a, b), b[0], None) for a, b in zip(pt, pt[1:])]
    else: new = [(a, c or lerp(a, b, .5), b, None) for a, c, b, _ in new]
    if d > 0: new = flip(new)
    return new + rest

def from_segs(S_):
    p, on = [], []
    for a, c, b, _ in S_:
        p.append(a); on.append(True)
        if c: p.append(c); on.append(False)
    return p, on

# inner joins of diagonals: pairs of edges (contour, far point, near point, end point)
JOINS = {"v": [((0, 7, 6, 1), (1, 4, 5, 10))], "V": [((1, 7, 6, 1), (0, 4, 5, 10))], "y": [((0, 7, 6, 1), (1, 4, 5, 8))],
         "Y": [((1, 7, 6, 1), (0, 4, 5, 10))], "A": [((0, 4, 5, 10), (2, 7, 6, 1))],
         "w": [((0, 55, 54, 49), (0, 42, 43, 48)), ((0, 35, 34, 29), (0, 22, 23, 28)), ((0, 4, 5, 8), (0, 13, 12, 9))],
         "W": [((1, 7, 6, 1), (0, 3, 4, 9)), ((0, 30, 29, 24), (2, 4, 5, 10)), ((0, 10, 11, 16), (0, 23, 22, 17))]}

def straighten(C, pairs):
    """straight inner edges that meet in one clean point"""
    C = [(list(p), on) for p, on in C]
    for pair in pairs:
        (a, b), (c, d) = [(C[ci][0][far], C[ci][0][near]) for ci, far, near, _ in pair]
        u, v = unit(a, b), unit(c, d); den = u[0] * v[1] - u[1] * v[0]
        z = ((c[0] - a[0]) * v[1] - (c[1] - a[1]) * v[0]) / den; meet = (a[0] + u[0] * z, a[1] + u[1] * z)
        for ci, far, near, end in pair:
            p, on = C[ci]; assert on[far] and on[near] and on[end], (pair, [len(q[0]) for q in C], "".join(str(int(z)) for z in on))
            st = 1 if end > near else -1; offs = list(range(near + st, end, st)); f, n_ = p[far], p[near]; t = unit(f, n_)
            run = (meet[0] - n_[0]) * t[0] + (meet[1] - n_[1]) * t[1]
            if run <= 0: continue  # the strokes meet before the curve starts
            run = (run + 5) / .95; lim_ = (p[end][1] - n_[1]) / t[1]; run = min(run, max(lim_, 1)); E = (n_[0] + t[0] * run, n_[1] + t[1] * run)
            for z_, i in enumerate(offs): p[i] = lerp(n_, E, .9) if z_ == 0 else lerp(E, p[end], (z_ - 1) / (len(offs) - 1))
    return C

def balance(p, H):
    """s and S: the lower bowl is the widest part on the right; the lower drop stays near the upper bowl on the left"""
    mid = H * .5; cx = (min(a[0] for a in p) + max(a[0] for a in p)) / 2
    up, lo_ = [a[0] for a in p if a[1] > mid], [a[0] for a in p if a[1] <= mid]
    dt = max(0, max(up) - (max(lo_) - .035 * H)); db = max(0, (min(up) - .022 * H) - min(lo_))
    ss = lambda z: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, z)))
    wr, wl = max(up) - cx, cx - min(lo_)
    return [(x - dt * ss((y / H - .52) / .22) * max(0, (x - cx) / wr) + db * ss((.48 - y / H) / .22) * max(0, (cx - x) / wl), y) for x, y in p]

def area(p): return sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(p, p[1:] + p[:1])) / 2

def glyph(g, w, pos):
    k = {0: 0, 40: .4, 100: 1}[pos]; val, adv = outline(W[w], g); C = conts(val); ch = base_of.get(g, "x")
    if pos == 100:  # contrast: y from a lighter weight
        h = "x" if ch.islower() else "H"; r = height(W[w], h) / height(Y[w], h)
        C = [([(a[0], b_[1] * (r if b_[1] > 0 else 1)) for a, b_ in zip(p, q)], on) for (p, on), (q, _) in zip(C, conts(outline(Y[w], g)[0]))]
        if ch in "vwxyAVWXY": C = thin(C, conts(outline(Y[w], g)[0]))
        if ch in JOINS: C = straighten(C, JOINS[ch])
        if ch == "Y":  # the stem starts where the outer edges of the arms cross its sides
            (a0, _), (a1, _), (st_, on_) = C[:3]
            cross = lambda a, b, x: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
            C[2] = ([cross(a0[0], a0[11], st_[0][0]), cross(a1[11], a1[0], st_[1][0])] + st_[2:], on_)
        if ch == "y":  # the end of the short stroke stays in the long stroke
            q, e = C[0][0], C[1][0]; x_ = e[14][0] + (e[0][0] - e[14][0]) * (q[1][1] - e[14][1]) / (e[0][1] - e[14][1])
            q[1] = (min(q[1][0], x_ - 6), q[1][1])
    items = PLAN[g]; rm = rooms(C, items, w); add = []
    for it, ro in zip(items, rm):
        f = (lambda z: beak(C, it[2], w, z, ch.islower())) if it[0] == "beak" else (lambda z: serif(C, it, w, z, ro))
        pts, on = f(k), ON
        if area(f(1)) < 0: pts, on = pts[::-1], ON[::-1]
        add.append((pts, on))
    E_ = ENDS.get(ch, [])
    for ci in {e[0] for e in E_}:
        S_ = to_segs(*C[ci])
        for n_, end in enumerate(E_):
            if end[0] != ci: continue
            if (g, n_) not in CUTS and (w, pos) != (400, 0):  # the cuts come from one master, so that all masters agree
                glyph(g, 400, 0)
            S_ = drop(S_, (g, n_), end, w, pos == 100)
        if ch in "sS" and pos == 100: p_, on_ = from_segs(S_); S_ = to_segs(balance(p_, height(W[w], h)), on_)
        C = [from_segs(S_) if k_ == ci else z for k_, z in enumerate(C)]
    s = (.6 if ch in "vwxyVWXYAkKR" else {100: .3, 400: .3, 900: .46}[w]) * Q[w][0] * k; sides = {i[2] for i in items if i[0] != "beak"}
    l, r = s * bool(sides & {"L", "F"}), s * ("R" in sides); x_ = {100: 4, 400: 14, 900: 44}[w] * (pos == 100); l += x_ * (ch in "ajJ"); r += x_ * (ch in "cfgrCG"); pen = TTGlyphPen(None)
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
vf.save(out + "/SerifSpike6.ttf"); vf.flavor = "woff2"; vf.save(out + "/SerifSpike6.woff2"); 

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

from fontTools.pens.recordingPen import DecomposingRecordingPen as DP
def turns(x, ch):
    pen = DP(x); x[vf.getBestCmap()[ord(ch)]].draw(pen); out_ = {}
    C = conts(pen.value)
    for ci in {e[0] for e in ENDS[ch]}:
        S_ = to_segs(*C[ci]); ar = 1 if area([z[0] for z in S_]) > 0 else -1
        for k_, (a_, b_) in enumerate(zip(S_, S_[1:] + S_[:1])):
            u, v = unit(a_[1] or a_[0], a_[2]), unit(b_[0], b_[1] or b_[2])
            out_[ci, k_] = (math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) * ar, min(length(a_), length(b_)), b_[0])
    return out_
tips = set()
for w_ in (100, 400, 650, 900):  # the outer side of a diagonal join is a straight line: no hidden edge comes through it
    for sv in (40, 70, 100):
        x = vf.getGlyphSet(location=dict(wght=w_, SERF=sv)); b_ = {}
        for ch in JOINS:
            g = vf.getBestCmap()[ord(ch)]; H_ = height(W[400], "x" if ch.islower() else "H")
            for sd in (0, 1):
                e_ = [(yy, (lambda q: q[-1][1] if sd else q[0][0])(spans(x, g, yy + .5, 0))) for yy in range(-200 if ch == "y" else 8, int(H_ * .86), 4) if not (ch in "AY" and yy < H_ * .2)]
                for (a0, a1, a2) in zip(e_, e_[2:], e_[4:]):
                    if abs(a0[1] - 2 * a1[1] + a2[1]) > 9: tips.add((ch, w_, sv, "LR"[sd], a1[0]))
            lo_ = min(spans(x, g, yy + .5, 0) != [] and yy for yy in range(-40, 0)) if ch in "vwVW" else 0
            if lo_ < -2: tips.add((ch, w_, sv, "below", lo_))
print("tips at diagonal joins:", len(tips), sorted(tips)[:60])
rough = set()
for w_ in (100, 250, 400, 650, 900):  # no new re-entrant corner in a drop at any SERF value
    for ch in ENDS:
        t0 = turns(vf.getGlyphSet(location=dict(wght=w_, SERF=0)), ch)
        for sv in (50, 60, 70, 80, 90, 100):
            for k_, (t, h, q) in turns(vf.getGlyphSet(location=dict(wght=w_, SERF=sv)), ch).items():
                if t < min(-14, t0[k_][0] - 10) and h > 6: rough.add((ch, w_, sv, round(t), tuple(map(round, q))))
print("new re-entrant corners:", len(rough), sorted(rough))
