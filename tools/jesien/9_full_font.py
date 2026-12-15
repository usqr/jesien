"""Jesien, full glyph set: the approved serif design on all LatoVar glyphs. Run in lato-var. Args: workdir outdir refs.py"""
import re, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = sys.argv[1]
SRC7 = open(HERE + "/7_balance_and_joins.py").read(); __file__ = HERE + "/7_balance_and_joins.py"
exec(SRC7[:SRC7.index("def glyph(g, w, pos)")]); exec(open(HERE + "/8_rules.py").read())

HAND = {g: base_of[g] for g in order if base_of.get(g) and base_of[g].isalpha() and g == cm[ord(base_of[g])]}
LIB = [(HAND[g], i, p, on) for g in HAND for i, (p, on) in enumerate(conts(outline(ref, g)[0]))]
NAME = {v: k for k, v in HAND.items()}
def full(w):
    f = instancer.instantiateVariableFont(TTFont(SRC), {"wght": w}, overlap=instancer.OverlapMode.KEEP_AND_SET_FLAGS)
    for t in ("fpgm", "prep", "cvt ", "cvar", "gasp"):
        if t in f: del f[t]
    return f
W = {w: full(w) for w in PAIR}; Y = {w: full(v) for w, v in PAIR.items()}
ref = W[400]; order = ref.getGlyphOrder(); cm = ref.getBestCmap(); glyf = ref["glyf"]; CH = {}
for c, g in cm.items(): CH.setdefault(g, chr(c))
XH, CAP, ASC, DE = height(ref, "x"), height(ref, "H"), height(ref, "l"), glyf[cm[ord("p")]].yMin
SUP = .512
LATIN_LIKE = set("аеорсухѕіјһћђԁԛԝӏҫүұӿӽ")       # Cyrillic small letters with the Latin construction
DIAG_SET = set("vwxyAVWXYɅʌΛλʍʏУуҮүҰұѴѵɎɏӾӿӼӽҲҳХхᴀᴠᴡꝨƔ")
ONLY = {"ɔ": "B", "Ɔ": "B", "ↄ": "B", "ᴐ": "B", "э": "T", "Э": "T", "ә": "", "ə": "", "Ə": "", "Ә": "", "ɘ": "", "ǝ": "", "ɚ": "", "ɝ": "TB"}
NO_ENDS = set("ИиҊҋᴎᴻʬҩΣƩƸƱƤƥǷȠƄƅƼƽƻƾɝðЂђƪ")       # a stroke that starts in a stem is not a free end
NO_CONTRAST = set("ѺѻДдИиҊҋᴎᴻͶͷʬʭᴑᴒᴓᴖᴗᴝᴞᴟᵔᵕᵙᴥᵜ")    # sideways letters, and diagonals that cross themselves
BEAKS_ONLY = set("ΩΩƱ"); NO_SERIFS = set("Дд")
FIG_ENDS = {"2": [(0, 5, 9, 1.05)], "3": [(0, 5, 9, 1.05), (0, 46, 42, 1.05)], "5": [(0, 25, 21, 1.05)]}
LEGS = set("ЯяᴙʁʀꝚ")

def kind(g):
    """(style, scale, baseline, character) or None for a glyph that does not change"""
    q = glyf[g]
    if q.isComposite() or q.numberOfContours < 1 or g in (".notdef", "uniF8FF"): return None
    base, _, suf = g.partition(".") if not g.startswith(".") else (g, "", ""); ch = CH.get(g) or CH.get(base)
    small = any(z in suf for z in ("sups", "numr")) or ch and g in CH and (0x2b0 <= ord(ch) <= 0x2b8 or 0x2e0 <= ord(ch) <= 0x2e4 or 0x1d2c <= ord(ch) <= 0x1d61 or 0x1d78 == ord(ch) or 0x1d9b <= ord(ch) <= 0x1dbf or ch == "\u2071")
    if base.startswith(("_", "tone", "circle", "ring", "adiota")): return None
    if ch is None:
        parts = base.split("_")
        return ("lc", 1, 0, "") if len(parts) > 1 and all(parts) else None
    cat = U.category(ch); n = U.name(ch, "")
    s_, y0 = (SUP, 914) if small else (SUP, 0) if "dnom" in suf or "sinf" in suf else (1, 0)
    if ch in "ªº": return ("plain", 1, 0, ch)
    if cat == "Nd": return ("digit", s_, y0, ch)
    if cat in ("Po", "Ps", "Pe", "Sc", "Pi", "Pf", "Pd"): return ("plain", 1, 0, ch) if s_ == 1 and "PRIME" not in n else None
    if cat[0] != "L" or 0x2bb <= ord(ch) <= 0x2df: return None
    if "GREEK" in n or "COPTIC" in n: return ("cap" if "CAPITAL" in n and "COPTIC" not in n else "plain", s_, y0, ch)
    if "SMALL CAPITAL" in n: return ("sc", s_, y0, ch)
    if cat == "Lm" and "CAPITAL" in n or cat == "Lu": return ("cap", s_, y0, ch)
    if "CYRILLIC" in n and ch not in LATIN_LIKE: return ("sc", s_, y0, ch)
    if any(z in n for z in ("CLICK", "GLOTTAL", "PHARYNGEAL")): return ("plain", s_, y0, ch)
    return ("lc", s_, y0, ch)

def norm(font, g, s_, y0):
    return [([(x / s_, (y - y0) / s_) for x, y in p], on) for p, on in conts(outline(font, g)[0])]

def match(p, on, only=None, tol=24):
    """the approved stroke that has the same outline: (letter, contour, rotation)"""
    best = (tol, None); n = len(p)
    for ch, i, q, o2 in LIB:
        if len(q) != n or n == 4 and not only or only and (ch, i) != only: continue
        for r in range(n):
            if on[r:] + on[:r] != o2: continue
            pr = p[r:] + p[:r]; dx = sum(a[0] - b[0] for a, b in zip(pr, q)) / n
            d = max(max(abs(a[0] - b[0] - dx), abs(a[1] - b[1])) for a, b in zip(pr, q))
            if d < best[0]: best = (d, (ch, i, r))
    return best[1]

NC = {}
for ch, i, *_ in LIB: NC[ch] = NC.get(ch, 0) + 1
FIG = {c: conts(outline(ref, cm[ord(c)])[0]) for c in FIG_ENDS}
def figure_ends(C, ch):
    """the drops of 2, 3 and 5, also for figures in another position"""
    p, on = C[0]; q, o2 = FIG[ch][0]
    if len(C) != 1 or on != o2: return []
    return FIG_ENDS[ch]

def hidden(C, it, w=400, e=4):
    """at SERF 0 a serif must be in the stroke"""
    pts = serif(C, it, w, 0, 100); n = len(pts)
    for i in range(n):
        for u in (0, .5):
            x, y = lerp(pts[i], pts[(i + 1) % n], u); I = ink(C, min(max(y, pts[0][1] + (1 if it[0] == "b" else -14)), pts[0][1] + (14 if it[0] == "b" else -1)))
            if not any(a - e <= x <= b + e for a, b in I): return False
    return True

INFO = {}
def analyse(g):
    style, s_, y0, ch = kind(g); C = norm(ref, g, s_, y0); n = [len(p) for p, _ in C]; r = dict(style=style, s=s_, y0=y0, ch=ch, items=[], ends=[], joins=[], twin=None, diag=ch in DIAG_SET and style != "plain", bal=[])
    tol = 5 if s_ == 1 else 14; BARH[0] = 200 if s_ == 1 else 290
    for t in (NC if s_ == 1 else ()):  # the same letter in another script or in an alternative glyph
        if NC[t] == len(C) and t.islower() == (style in ("lc", "sc")) and style not in ("plain", "digit") and all(match(*c, only=(t, i)) == (t, i, 0) for i, c in enumerate(C)): r["twin"] = t; break
    t = HAND.get(g) or r["twin"]
    if t:
        r.update(twin=t, items=PLAN[NAME[t]], ends=ENDS.get(t, []), joins=JOINS.get(t, []), diag=t in "vwxyAVWXY", bal=[0] if t in "sS" else []); return r
    if style == "plain": return r
    top = {"lc": [(XH, -1), (ASC, -1), (CAP, -1)], "sc": [(XH, -1), (CAP, -1), (ASC, -1)], "cap": [(CAP, -1)], "digit": [(CAP, -1)]}[style]; LV = [(0, 1), (DE, 1)] + top
    M = [match(*c) for c in C]; it = auto_serifs(C, style, LV, tol)
    tall = [max(y for _, y in p) - min(y for _, y in p) > 480 for p, _ in C]
    if style == "digit": r["items"] = []; r["ends"] = figure_ends(C, ch) if ch in FIG_ENDS else []; return r
    it = [i for i in it if tall[i[1][0]] and hidden(C, i) and all(hidden(norm(W[w], g, s_, y0), i, w, 12) for w in (100, 900))] if not (ch and ch in BEAKS_ONLY) else []
    def allowed(i):  # an approved stroke keeps only its approved serifs
        m = M[i[1][0]]
        if not m: return True
        a = (i[1][1] - m[2]) % n[i[1][0]]
        return any(h[0] != "beak" and h[1][:2] == (m[1], a) and (h[2] == i[2] or style == "sc") for h in PLAN[NAME[m[0]]])
    it = [i for i in it if allowed(i)]
    feet = [i for i in it if i[0] == "b"]
    if ch in LEGS and feet:  # the foot of a leg has only its outer side
        right = ch == "ʀ"; x = lambda i: C[i[1][0]][0][i[1][1]][0]; leg = (max if right else min)(feet, key=x)
        it = [i for i in it if not (i[0] == "b" and i[1] == leg[1] and i[2] == ("L" if right else "R"))]
    zed = bool(re.search(r"\b(Z|EZH)\b", U.name(ch or "a", "")))  # flat bars: beaks and no serifs
    if zed: it = []
    if ch and ch in "ѡѿ": it = [i for i in it if i[0] != "b"]  # no feet, as in w
    bk = auto_beaks(C, LV) if not (ch and ch in NO_SERIFS) and (style in ("cap", "sc") or zed or ch and ch in "ʣʥƻ") else []
    r["items"] = it + bk
    ends = auto_ends(C, LV, ONLY.get(ch) if ch in ONLY else None) if ONLY.get(ch, "TB") and not (ch and ch in NO_ENDS) and "CURL" not in U.name(ch or "a", "") else []
    for ci, m in enumerate(M):
        if not m: continue
        ends = [e for e in ends if e[0] != ci]
        for _, a, b, z in [e for e in ENDS.get(m[0], []) if e[0] == m[1]]:
            po, pi = (C[ci][0][(q + m[2]) % n[ci]] for q in (a, b))
            if any(q != ci and solid(C[q]) and at(own(C[q], (po[1] + pi[1]) / 2 + .3), (po[0] + pi[0]) / 2) for q in range(len(C))): continue
            ends.append((ci, (a + m[2]) % n[ci], (b + m[2]) % n[ci], z))
        if m[0] in "sS" and m[1] == 0: r["bal"].append(ci)
    if not any(M): ends = [(a, b, c, 1.08 if style == "cap" else 1 if style != "digit" else 1.05) for a, b, c, _ in ends]
    r["ends"] = ends
    if r["diag"]: r["joins"] = auto_joins(C)
    return r

def reach(C, it, w):
    """free distance from a serif to other ink, at all weights"""
    ci, i, j = it[1]; a, b = sorted((C[ci][0][i], C[ci][0][j])); v = 1 if it[0] == "b" else -1; sg = 1 if it[2] == "R" else -1; d = 999
    for h in (10, Q[w][1] * .6):
        I = ink(C, a[1] + v * h); m = at(I, (a[0] + b[0]) / 2)
        if not m: continue
        for s in I:
            z = (s[0] - m[1]) if sg > 0 else (m[0] - s[1])
            if z > 0: d = min(d, z)
    return d

def beak_at(C, it, w, k):
    ci, i, j = it[1]; a, b = C[ci][0][i], C[ci][0][j]; T = it[2][0] == "T"
    return beak([([a, b], [True, True])], it[2], w, k, None)

_h = height
def height(f, c): return 9999 if c is None or c == "H" and f is None else _h(f, c)
beak_src = SRC7[SRC7.index("def beak("):SRC7.index("def thin(")].replace('height(W[w], "x" if low else "H")', '(9999 if low is None else height(W[w], "x" if low else "H"))').replace("if ys[0] < -5 or", "if low is not None and (ys[0] < -16 or ys[1] > lim + 16): continue\n                if 0 and").replace("abs(a[0] - b_[0]) < 40 and 10 < abs(a[1] - b_[1]) < 330", "(low is None or abs(a[0] - b_[0]) < 40 and 10 < abs(a[1] - b_[1]) < 345)")
exec(beak_src)

ch_ = lambda inf: inf["ch"] or "-"
SHIFT = {}; SIGNS = {}
def simple(g, w, pos):
    if g not in INFO: INFO[g] = analyse(g) if kind(g) else None
    inf = INFO[g]; adv = W[w]["hmtx"][g][0]
    if not inf: SHIFT[g, w, pos] = (0, 0); return None
    k = {0: 0, 40: .4, 100: 1}[pos]; s_, y0, style, t = inf["s"], inf["y0"], inf["style"], inf["twin"]; C = norm(W[w], g, s_, y0)
    low = style in ("lc", "sc") or style == "plain" and inf["ch"].islower(); h = "x" if low else "H"
    if pos == 100 and not (inf["ch"] and inf["ch"] in NO_CONTRAST) and not (U.category(inf["ch"] or "a") == "Sc" and inf["ch"] not in "$¢£¥€ƒ"):
        r = height(W[w], h) / height(Y[w], h); V = norm(Y[w], g, s_, y0)
        C = [([(a[0], b_[1] * (r if b_[1] > 0 else 1)) for a, b_ in zip(p, q)], on) for (p, on), (q, _) in zip(C, V)]
        if inf["diag"]: C = thin(C, V)
        if inf["joins"]:
            try: C = straighten(C, inf["joins"])
            except (ZeroDivisionError, AssertionError): REPORT.add(("join", g))
        if t == "Y":
            (a0, _), (a1, _), (st_, on_) = C[:3]
            cross = lambda a, b, x: (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
            C[2] = ([cross(a0[0], a0[11], st_[0][0]), cross(a1[11], a1[0], st_[1][0])] + st_[2:], on_)
        if t == "y":
            q, e = C[0][0], C[1][0]; x_ = e[14][0] + (e[0][0] - e[14][0]) * (q[1][1] - e[14][1]) / (e[0][1] - e[14][1]); q[1] = (min(q[1][0], x_ - 6), q[1][1])
    items = inf["items"]; rm = rooms(C, items, w); add = []
    for n_, (it, ro) in enumerate(zip(items, rm)):
        if it[0] == "beak": f = (lambda z: beak_at(C, it, w, z)) if it[1] else (lambda z: beak(C, it[2], w, z, t.islower()))
        else:
            if not t: ro = min(ro, max(reach(C, it, w) - GAP[w] * .7, 14))
            f = lambda z: serif(C, it, w, z, ro)
        pts, on = f(k), ON
        if SIGNS.setdefault((g, n_), area(f(1)) < 0): pts, on = pts[::-1], ON[::-1]
        add.append((pts, on))
    E_ = inf["ends"]; xs = [x for p, _ in C for x, _ in p]; x0, x1 = min(xs), max(xs); side = [0, 0]
    for e in E_:
        x = C[e[0]][0][e[1]][0]; side[0] |= x - x0 < 60; side[1] |= x1 - x < 60
    for ci in sorted({e[0] for e in E_}):
        S_ = to_segs(*C[ci])
        for n_, end in enumerate(E_):
            if end[0] != ci: continue
            if (g, n_) not in CUTS and (w, pos) != (400, 0): simple(g, 400, 0)
            S_ = drop(S_, (g, n_), end, w, pos == 100)
        if ci in inf["bal"] and pos == 100: p_, on_ = from_segs(S_); S_ = to_segs(balance(p_, height(W[w], h)), on_)
        C = [from_segs(S_) if k_ == ci else z for k_, z in enumerate(C)]
    x_ = {100: 4, 400: 14, 900: 44}[w] * (pos == 100); sf = [i for i in items if i[0] != "beak"]
    if t:
        s = (.6 if t in "vwxyVWXYAkKR" else {100: .3, 400: .3, 900: .46}[w]) * Q[w][0] * k; sd = {i[2] for i in sf}
        l, r = s * bool(sd & {"L", "F"}), s * ("R" in sd); l += x_ * (t in "ajJ"); r += x_ * (t in "cfgrCG")
    else:
        s = (.6 if inf["diag"] else {100: .3, 400: .3, 900: .46}[w]) * Q[w][0] * k; P0 = INFO[g].setdefault("ext", None)
        if P0 is None:
            R_ = norm(ref, g, s_, y0); q = [x for p, _ in R_ for x, _ in p]; e = lambda i, z: (min if z < 0 else max)(R_[i[1][0]][0][i[1][1]][0], R_[i[1][0]][0][i[1][2]][0])
            P0 = INFO[g]["ext"] = (any(i[2] in "LF" and e(i, -1) - min(q) < 90 for i in sf), any(i[2] == "R" and max(q) - e(i, 1) < 90 for i in sf))
        if ch_(inf) in "Łł": P0 = (True, True)
        l, r = s * P0[0] + x_ * side[0] * (not inf["bal"]), s * P0[1] + x_ * side[1] * (not inf["bal"])
    if style == "digit": l = r = 0  # the figures keep their widths
    l, r = l * s_, r * s_; SHIFT[g, w, pos] = (round(l), round(l + r) - round(l)); pen = TTGlyphPen(None)
    for pts, on in C + add:
        z = [(round(x * s_) + round(l), round(y * s_ + y0)) for x, y in pts]
        if z[0] == z[-1]: z[-1] = (z[-1][0] + 1, z[-1][1])
        pen.moveTo(z[0]); buf = []
        for pt, o_ in list(zip(z, on))[1:]:
            buf.append(pt)
            if o_: (pen.lineTo(pt) if len(buf) == 1 else pen.qCurveTo(*buf)); buf = []
        if buf: pen.qCurveTo(*buf, z[0])
        pen.closePath()
    return pen.glyph(dropImpliedOnCurves=False)

def comp_shift(g, w, pos, f):
    """letters in a composite move by the space of the letters before them; marks move with their letter"""
    if (g, w, pos) in SHIFT: return SHIFT[g, w, pos]
    q = f["glyf"][g]; cs = q.components; box = []
    for c in cs:
        b = glyf[c.glyphName]; l, r = comp_shift(c.glyphName, w, pos, f) if b.isComposite() else SHIFT[c.glyphName, w, pos]
        mark = c.glyphName.startswith("_") or U.category((CH.get(c.glyphName) or CH.get(c.glyphName.split(".")[0]) or "a")[0]) in ("Mn", "Sk", "Lm")
        box.append((getattr(b, "xMin", 0) + c.x, getattr(b, "xMax", 0) + c.x, l, r, mark))
    L_ = [i for i, z in enumerate(box) if not z[4]] or [0]; L_.sort(key=lambda i: box[i][0]); dx = {}; acc = 0; grp = []
    for i in L_:  # overlapping parts are one letter
        if grp and box[i][0] < grp[-1][1] - 40 : grp[-1][0].append(i); grp[-1][1] = max(grp[-1][1], box[i][1])
        else: grp.append([[i], box[i][1]])
    for ids, _ in grp:
        l, r = max(box[i][2] for i in ids), max(box[i][3] for i in ids)
        for i in ids: dx[i] = acc + l - box[i][2]
        for i in ids: dx[i, "c"] = acc + l
        acc += l + r
    for i, z in enumerate(box):
        if i not in dx: m = (z[0] + z[1]) / 2; j = min(L_, key=lambda j: max(box[j][0] - m, m - box[j][1], 0) * 10 + abs((box[j][0] + box[j][1]) / 2 - m) * .01); dx[i] = dx[j, "c"] - z[2]
    for i, c in enumerate(cs):
        c.x += dx[i]; b = c.glyphName  # a raised dot or comma keeps its top line
        if c.y > 300 and c.transform[1][1] > 0 and kind(b) and kind(b)[0] == "plain" and not (CH.get(b) or "a").isalpha(): c.y += round(W[w]["glyf"][b].yMax - f["glyf"][b].yMax)
    a, lsb = f["hmtx"][g]; f["hmtx"][g] = (a + acc if a else 0, lsb); SHIFT[g, w, pos] = (dx[L_[0], "c"], acc - dx[L_[0], "c"]); return SHIFT[g, w, pos]

def anchors(f, w, pos):
    seen = set()
    for lk in f["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            st = getattr(st, "ExtSubTable", st)
            if st.LookupType != 4: continue
            for g, rec in zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord):
                for an in rec.BaseAnchor:
                    if an is not None and id(an) not in seen: seen.add(id(an)); an.XCoordinate += SHIFT.get((g, w, pos), (0, 0))[0]

REPORT = set()
if __name__ == "__main__" and not os.environ.get("ONLY_PLAN"):
    ds = DesignSpaceDocument(); ds.addAxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=900); ds.addAxisDescriptor(tag="SERF", name="Serif", minimum=0, default=100, maximum=100)
    for w in (400, 100, 900):
        for pos in (100, 40, 0):
            m = copy.deepcopy(W[w])
            for t in ("STAT", "fvar", "avar", "gvar", "HVAR", "MVAR"):
                if t in m: del m[t]
            for g in order:
                if glyf[g].isComposite(): continue
                try: q = simple(g, w, pos)
                except Exception as e:
                    if os.environ.get("DEBUG"): raise
                    REPORT.add(("failed", g, type(e).__name__ + " " + str(e)[:60])); SHIFT[g, w, pos] = (0, 0); q = None
                if q is not None: l, r = SHIFT[g, w, pos]; m["glyf"][g] = q; q.recalcBounds(m["glyf"]); m["hmtx"][g] = (m["hmtx"][g][0] + l + r, getattr(q, "xMin", 0))
                elif hasattr(m["glyf"][g], "program"): m["glyf"][g].removeHinting()
            for g in order:
                if glyf[g].isComposite(): comp_shift(g, w, pos, m); m["glyf"][g].removeHinting()
            for g in order:
                if glyf[g].isComposite(): q = m["glyf"][g]; q.recalcBounds(m["glyf"]); m["hmtx"][g] = (m["hmtx"][g][0], q.xMin)
            anchors(m, w, pos)
            for n in m["name"].names:
                if n.nameID in (1, 4, 16): n.string = "Jesien"
                if n.nameID == 6: n.string = "Jesien-Regular"
                if n.nameID == 3: n.string = "Jesien-Regular"
            fn = f"{WORK}/{w}-{pos}.ttf"; m.save(fn); ds.addSourceDescriptor(path=fn, name=f"{w}-{pos}", location={"Weight": w, "Serif": pos}); print(w, pos, flush=True)
    print("report", len(REPORT), sorted(REPORT, key=str)[:60])
    import importlib.util  # the serif kerning: 11_kerning.py, see its docstring
    spec = importlib.util.spec_from_file_location("jesien_kerning", HERE + "/11_kerning.py"); KM = importlib.util.module_from_spec(spec); spec.loader.exec_module(KM)
    masters = {(w, pos): TTFont(f"{WORK}/{w}-{pos}.ttf", lazy=False) for w in (400, 100, 900) for pos in (100, 40, 0)}
    print("kerning", KM.kern_masters(masters, W), flush=True)
    for (w, pos), m in masters.items(): m.save(f"{WORK}/{w}-{pos}.ttf")
    ds.write(WORK + "/r.designspace"); vf = vbuild(WORK + "/r.designspace")[0]
    for q in vf["glyf"].glyphs.values():
        if getattr(q, "numberOfContours", 0) > 0: q.flags[0] |= 0x40
    av = newTable("avar"); av.majorVersion, av.minorVersion = 1, 0
    av.segments = {"wght": TTFont(SRC)["avar"].segments["wght"], "SERF": {-1: -1, 0: 0, 1: 1}}; vf["avar"] = av
    NAMES = {5: "Version 0.1; based on Lato 3.100", 10: "Jesien is a serif variant of LatoVar: a SERF axis (0 sans, 100 text serif) and a wght axis (100-900). Modified from the Lato fonts under the SIL OFL.", 25: "Jesien"}
    for n in list(vf["name"].names):
        if n.nameID in (7, 12): vf["name"].names.remove(n)  # the Lato trademark and its vendor URL do not apply
        elif n.nameID in NAMES: n.string = NAMES[n.nameID]
    spec = importlib.util.spec_from_file_location("jesien_names", HERE + "/12_names.py"); NM = importlib.util.module_from_spec(spec); spec.loader.exec_module(NM)
    NM.name_instances(vf)  # the named instances: 12_names.py, see its docstring
    vf.save(out + "/Jesien[SERF,wght].ttf"); vf.flavor = "woff2"; vf.save(out + "/Jesien[SERF,wght].woff2")
    print(len(order), "glyphs", os.path.getsize(out + "/Jesien[SERF,wght].ttf"), os.path.getsize(out + "/Jesien[SERF,wght].woff2"))
