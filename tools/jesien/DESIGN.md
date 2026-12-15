# Proof set: draft for approval
- Goal: long text serif. Axes: wght, SERF (0 sans, 40 short serif, 100 text).
- Rejected: wght-only family, axis in LatoVar.
- Glyphs: n o H O a d v x f r s g e A R S at 100/400/900.
- Draw: terminals, diagonal stress.
- Gates: SERF 0 = LatoVar; text at 16 px.
- Kerning (`11_kerning.py`): the LatoVar kerning at all SERF values. A kerned pair that is nearer than MIN_GAP = 20 (or the SERF 0 gap, if smaller) gets a looser kern in QUANT = 10 steps. An unkerned pair gets a kern only if the ink overlaps, for encoded L, N and P glyphs (TEXT). A new pair is made only for glyphs of the same script, or with a common or unencoded glyph (can_meet). Ink rows: STEP = 10.
- Named instances (`12_names.py`): the 9 LatoVar weights at SERF 100 and SERF 0, with STAT names. "Serif" and "Regular" are elidable, so SERF 0 instances are "Sans", "Sans Bold", and so on.
- Static fonts (`13_static.py`): one TTF and WOFF2 for each named instance, with names from STAT. The STAT records and AxisOrdering both put SERF first, so the names are "Jesien Sans Bold" in GDI and in the static files. Overlaps are removed with skia-pathops. A glyph that renders differently after the removal (FreeType, 250 ppem, more than 1% of the ink) gets its contours back and keeps the overlap flag: pathops fails where two contours have the same edge (tau). Duplicate components are removed first (LatoVar f_j).
- Not included: italic, hinting.
