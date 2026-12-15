"""Rules that place serifs, beaks, drops and clean joins on any LatoVar glyph. Uses the functions of 7_balance_and_joins.py (executed before this file)."""
import unicodedata as U

BARH = [200]  # an arm is not thicker than this
solid = lambda c: area(c[0]) > 0

def own(c, y):
    xs = flat_at(c[0], c[1], y); return list(zip(xs[::2], xs[1::2]))

def ink(C, y):
    """union of the filled spans of all contours at height y"""
    ev = []
    for c in C:
        d = 1 if solid(c) else -1
        for a, b in own(c, y): ev += [(a, d), (b, -d)]
    out_, n, s_ = [], 0, 0
    for x, d in sorted(ev, key=lambda z: (z[0], -z[1])):
        if n <= 0 < n + d: s_ = x
        if n > 0 >= n + d and x - s_ > .5: out_.append((s_, x))
        n += d
    return out_

def at(S_, x): return next((s for s in S_ if s[0] - 2 <= x <= s[1] + 2), None)

def flats(C, LV, tol):
    """flat horizontal stroke ends on a level: (contour, i, j, direction into the glyph, level)"""
    r = []
    for ci, (p, on) in enumerate(C):
        if not solid(C[ci]): continue
        for i in range(len(p)):
            j = (i + 1) % len(p)
            if not (on[i] and on[j]) or abs(p[i][1] - p[j][1]) > 1 or abs(p[i][0] - p[j][0]) < 60: continue
            for lv, v in LV:
                if abs(p[i][1] - lv) > tol: continue
                y = p[i][1]; x = (p[i][0] + p[j][0]) / 2
                if at(own(C[ci], y + v * 6), x): r.append((ci, i, j, v, y)); break
    return r

def is_bar(C, f):
    ci, i, j, v, y = f; a, b = sorted((C[ci][0][i][0], C[ci][0][j][0]))
    return not any(min(s[1], b + 130) - max(s[0], a - 130) > 40 for s in own(C[ci], y + v * BARH[0]))

def auto_serifs(C, style, LV, tol=5):
    """style: cap, lc (Latin small letters), sc (small capitals and Cyrillic small letters), digit"""
    F_ = flats(C, LV, tol); bars = {f: is_bar(C, f) for f in F_}; items = []
    X_ = lambda f: sorted((C[f[0]][0][f[1]][0], C[f[0]][0][f[2]][0]))
    for f in F_:
        if bars[f]: continue
        ci, i, j, v, y = f; a, b = X_(f); mid = (a + b) / 2
        if style == "digit" and v < 0: continue
        if any(g is not f and g[0] != ci and abs(g[4] - y) < 6 and not bars[g] and min(b, X_(g)[1]) - max(a, X_(g)[0]) > 12 for g in F_): continue  # a vertex of two strokes
        near = lambda h: max(own(C[ci], y + v * h), key=lambda s: min(s[1], b) - max(s[0], a), default=None)
        o8, o110, o190 = near(8), near(110), near(190)
        if not (o8 and o110 and o190): continue
        if o190[0] < a - 25 and o190[1] > b + 25: continue  # a vertex in one contour
        sl = [(o190[z] - o110[z]) / 80 for z in (0, 1)]; diag = min(abs(sl[0]), abs(sl[1])) > .05
        if style == "lc" and v > 0 and y < -50 and diag: continue  # the tail of y
        sides = []
        for z, sg in ((0, -1), (1, 1)):
            if abs(o110[z] - sl[z] * 110 - (a, b)[z]) > 150: continue  # the stroke continues as a bowl or an arm
            if b - a > 400 and abs(sl[z]) > .05: continue
            if abs(sl[1 - z]) < .03 and sl[z] * sg > .12: continue  # a diagonal that leaves a vertical stem
            me = near(30); free = 999
            for h in (12, 30, 60):
                S_ = ink(C, y + v * h); m = at(S_, mid)
                if not m: continue
                if (m[z] - near(h)[z]) * sg > 10: free = 0; break
                for s in S_:
                    d = (s[1 - z] - m[z]) * sg
                    if d > 0: free = min(free, d)
            if free < 45: continue
            if style == "lc" and not diag and (o110[z] - o8[z]) * sg > 12: continue  # Lato spur: the round corner has no serif
            sides.append("LR"[z])
        if style == "lc" and v < 0 and not diag:
            if "L" in sides: items.append(("f" if abs(o8[1] - b) > 1 or (b - a) > o190[1] - o190[0] + 8 or abs(sl[0]) > .05 else "t", (ci, i, j), "F"))
            continue
        items += [("b" if v > 0 else "t", (ci, i, j), s) for s in sides]
    return items

def auto_beaks(C, LV):
    items = []
    for ci, (p, on) in enumerate(C):
        if not solid(C[ci]): continue
        for i in range(len(p)):
            j = (i + 1) % len(p); a, b = p[i], p[j]
            if not (on[i] and on[j]) or abs(a[0] - b[0]) >= 40 or not 40 < abs(a[1] - b[1]) < 330: continue
            lo_, hi = sorted((a[1], b[1])); x = (a[0] + b[0]) / 2; m = (lo_ + hi) / 2
            for lv, v in LV:
                if abs((hi if v < 0 else lo_) - lv) > 6: continue
                s = min(own(C[ci], m), key=lambda s: min(abs(s[0] - x), abs(s[1] - x)), default=None)
                if not s: continue
                sg = 1 if abs(s[1] - x) < abs(s[0] - x) else -1; I = at(ink(C, m), x - sg * 12)
                if not I or abs((I[1] if sg > 0 else I[0]) - x) > 25 or I[1] - I[0] < 330: continue
                inner = lo_ if v < 0 else hi
                if at(ink(C, inner + v * 60), x - sg * 25) or at(ink(C, inner + v * 60), x - sg * 130): continue
                items.append(("beak", (ci, i, j), ("T" if v < 0 else "B") + ("R" if sg > 0 else "L")))
    return items

def ang(u, v): return math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))

def bend(S_, k, d, dist):
    """sum of the turns along the outline from node k, in direction d"""
    t = h = 0; n = len(S_); last = None
    for m in range(n):
        sg = S_[(k + m) % n] if d > 0 else S_[(k - 1 - m) % n]
        u, v = unit(sg[0], sg[1] or sg[2]), unit(sg[1] or sg[0], sg[2]); t += ang(u, v); h += length(sg)
        if h > dist: break
        nx = S_[(k + m + 1) % n] if d > 0 else S_[(k - 2 - m) % n]
        c = ang(v, unit(nx[0], nx[1] or nx[2])) if d > 0 else ang(unit(nx[1] or nx[0], nx[2]), u)
        if abs(c) > 25: break
    return t, h

def auto_ends(C, LV, want=None):
    """free ends of curved strokes: (contour, outer point, inner point, size)"""
    out_ = []
    for ci, c in enumerate(C):
        if not solid(c): continue
        S_ = to_segs(*c); n = len(S_); N = [k for k in range(n) if S_[k][3] is not None]; best = []
        for k in N:
            h = 0; t = 0; u0 = unit(S_[k - 1][1] or S_[k - 1][0], S_[k - 1][2]); last = u0
            for m in range(1, 9):
                sg = S_[(k + m - 1) % n]; a, b = unit(sg[0], sg[1] or sg[2]), unit(sg[1] or sg[0], sg[2])
                t += ang(last, a) + ang(a, b); last = b; h += length(sg); e = (k + m) % n
                if h > 260: break
                if S_[e][3] is None or h < 45: continue
                t2 = t + ang(last, unit(S_[e][0], S_[e][1] or S_[e][2]))
                if not 128 < t2 < 225: continue
                (b1, h1), (b2, h2) = bend(S_, k, -1, 260), bend(S_, e, 1, 260)
                if min(h1, h2) < 85 or max(b1, b2) < 12 or min(b1, b2) > 3: continue
                best.append((h, k, e, b1, b2))
        used = set()
        for h, k, e, b1, b2 in sorted(best):
            rng = {(k + z) % n for z in range((e - k) % n + 1)}
            if rng & used: continue
            used |= rng; o_, i_ = (k, e) if b1 > b2 else (e, k); po, pi = S_[o_][0], S_[i_][0]
            if any(abs(z[0][1] - lv) < 4 and abs(z[2][1] - lv) < 4 and length(z) > 40 for z in (S_[q] for q in rng - {e}) for lv, _ in LV): continue
            mx, my = (po[0] + pi[0]) / 2, (po[1] + pi[1]) / 2
            if any(q != ci and solid(C[q]) and at(own(C[q], my + .3), mx) for q in range(len(C))): continue
            tin = S_[o_ - 1] if o_ == k else S_[o_]; w_ = unit(tin[1] or tin[0], tin[2]) if o_ == k else unit(tin[1] or tin[2], tin[0])
            top = po[1] > pi[1]; left = w_[0] < 0
            if not top and not left: continue  # c, e, t: the lower right end stays open
            if want and ("T" if top else "B") not in want: continue
            out_.append((ci, S_[o_][3], S_[i_][3], 1))
    return out_

def auto_joins(C, tol=8):
    """pairs of straight inner edges that bend just before a vertex"""
    E_ = []
    for ci, (p, on) in enumerate(C):
        n = len(p)
        if not solid(C[ci]): continue
        for far in range(n):
            for st in (1, -1):
                near = (far + st) % n
                if not (on[far] and on[near]) or abs(p[far][1] - p[near][1]) < 250 or abs(p[far][0] - p[near][0]) < 25: continue
                z = (near + st) % n; m = 0
                while not on[z]: z = (z + st) % n; m += 1
                if m < 2 or not 120 < abs(p[z][1] - p[near][1]) < 520: continue
                E_.append((ci, far, near, z))
    P_ = []
    for x in range(len(E_)):
        for y in range(x + 1, len(E_)):
            a, b = E_[x], E_[y]; pa, pb = C[a[0]][0], C[b[0]][0]
            if abs(pa[a[3]][1] - pb[b[3]][1]) > tol: continue
            u, v = unit(pa[a[1]], pa[a[2]]), unit(pb[b[1]], pb[b[2]]); den = u[0] * v[1] - u[1] * v[0]
            if abs(den) < .15 or u[1] * v[1] < 0: continue
            c, d = pa[a[1]], pb[b[1]]; z = ((d[0] - c[0]) * v[1] - (d[1] - c[1]) * v[0]) / den; meet = (c[0] + u[0] * z, c[1] + u[1] * z)
            if max(math.dist(meet, pa[a[2]]), math.dist(meet, pb[b[2]])) > 480 or z < 0: continue
            P_.append((a, b))
    return P_
