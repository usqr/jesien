# Jesien serif kerning: design

Date: 2026-12-15. Status: approved; the kern rule changed during Task 3 (see the decision below).

## Intent

Jesien copies the LatoVar kerning into all nine masters. The kern values do
not change on the `SERF` axis. At `SERF` 100 the generator adds the serif
width to the sidebearings (`SHIFT` in `tools/jesien/9_full_font.py`), so the
pairs open: for example `AV` gets 350 units wider at `wght` 400 (UPM 2000),
and `rv` gets 277 units wider. The LatoVar kern values do not agree with the
serif shapes.

The goal is kerning for the full font at `SERF` 100 and at the intermediate
`SERF` values. The serif spacing (`SHIFT`) stays the base rhythm of the text.
The LatoVar designer's kerning decisions stay: each pair keeps the optical gap
that it has in LatoVar, relative to the gap of `nn` at the same master (the
user's decision).

## Goals

- Kerning at `SERF` 40 and `SERF` 100 for all three weight masters
  (100, 400, 900). The variable font interpolates the kerning between the
  nine masters, so the intermediate locations are correct automatically.
- At `SERF` 0 the kerning is exactly the LatoVar kerning.
- No pair at any master has a collision because of the serifs.
- Pairs that have no LatoVar kern, but where the serifs change the gap (for
  example `rv`, `rn`, `ry`), get a kern value.

## Non-goals

- Change the LatoVar kerning, or the spacing (advances) of the glyphs.
- Kerning for an italic (there is no italic).
- Hinting.

## Anti-goals

- A kerning that is different from LatoVar at `SERF` 0. The tests in
  `tests/test_jesien.py` and the parity tests require LatoVar behavior there.
- A full new autokern that removes the designer's decisions (approach C).
- A large increase of the GPOS table. Prefer class values to glyph pairs.

## Constraints

- The masters are copies of the instanced LatoVar fonts (`W[w]`), so the
  GPOS structure is the same in all masters. `varLib` merges the GPOS of the
  nine masters. Each master must have the same lookups, subtables, coverage
  and classes. A new pair must be in all nine masters (value 0 where not
  necessary).
- The kern lookup has five format 1 subtables (89,539 glyph pairs in total)
  and one format 2 subtable (117 × 92 classes, 1,232 glyphs in the coverage).
- The full build takes about 1.5 minutes at this time. The kerning step must
  not make it much longer: precompute the glyph profiles once, and use numpy.
- `tools/jesien/` is spike code that ruff excludes. The tests in `tests/`
  obey the repo lint rules.

## Approaches

- **A. Keep the same optical gap (chosen).** Measure the gap of each pair at
  `SERF` 0 with the LatoVar kern. Find the kern at `SERF` 40 and 100 that
  gives the same gap. Clear rules, possible to do a test of, and `SERF` 0
  stays LatoVar. A bad LatoVar pair stays bad.
- **B. Remove the serif width only.** Kern at `SERF` 100 = LatoVar kern minus
  the `SHIFT` width. Simple, but it gives sans gaps to serif shapes, so the
  serifs touch. Rejected.
- **C. New autokern for the serif masters.** Removes the designer's
  decisions, makes many new pairs, and is difficult to do a test of.
  Rejected.

The user picked A.

## Decision on 2026-12-15: the per-side rule (replaces approach A)

The build of Task 3 showed two problems of approach A:

- The measure `mean(min(d(y), CAP))` is flat for diagonal pairs. At `wght`
  400, every row of `AV` at `SERF` 100 is wider than `CAP` (486 units), so
  the measure cannot find a kern.
- With a measure that is linear in the kern (the depth starts at the ink
  edge of each glyph, as in HT Letterspacer), a reference for each side of a
  glyph gives the LatoVar kern for almost all pairs. Only a mean of the two
  sides (the self-pair rule) or the `nn` rule changes the kern. The
  self-pair rule gave `AV` −65 and `VA` −151, because the serifs of `A` and
  `V` are not symmetrical. The `nn` rule gave `oo` +58, because round glyphs
  get no `SHIFT`.

The user chose the per-side rule: the serif spacing (`SHIFT`) gives each
side of a glyph its space, so each pair keeps its LatoVar kern at all `SERF`
values. A pair gets a looser kern only where the serifs collide:

- A kerned pair (a format 1 pair or a class member) gets the smallest kern,
  in steps of `QUANT` (10) from the LatoVar kern, that keeps the minimum of
  d(y) at or above the minimum at `SERF` 0, or `MIN_GAP` (20), which is the
  smaller. A class member gets its own format 1 pair; the class cells do not
  change.
- A pair that the class table does not kern gets a pair only where the ink
  of the two glyphs overlaps at the serif master and not at `SERF` 0. Only
  the glyphs in the cmap for a letter, a number or a punctuation character
  are checked.

- A new pair is made only for two glyphs that can be next to each other in
  text: the same script, or one glyph is common (a number or punctuation) or
  has no code point. Without this rule, pairs of two scripts (for example
  Greek Extended and Latin) made the font 25% larger. With it, the build adds
  50,802 pairs, and the TTF is 13.8% larger than without kerning.
- The left class 0 of the class table is a real class with kerned cells
  (`i`, `j`, `í` and others). Its members are checked as class members.

As a result, `rv`, `rn` and `ry` keep kern 0, and the goal for them is
removed. The sections below record approach A as it was designed.

## Design

### The gap measure

For a glyph at one master, make two profiles at a step of 10 units in y: the
left edge of the ink and the right edge of the ink in each row (no value for
a row without ink). For a pair (L, R) with the kern k, the distance in a row
is:

    d(y) = advance(L) − right(L, y) + k + left(R, y)

The vertical range is the part of the two ink ranges that overlap, limited
to the descender and the ascender. Rows where one glyph has no ink do not
count.

The gap measure is the mean of `min(d(y), CAP)` over the range, where `CAP`
is a limit (start value: the `n` counter width at the weight). `CAP` keeps
open rows, for example the top of `T`, from controlling the result. This is
the same idea as the white area that the HT Letterspacer and Kernit tools
use.

### The new kern (relative gap)

The target is relative to the normal letter rhythm, which is the gap of `nn`
with kern 0. For each pair and each weight w:

1. Calculate the gap G0(L, R) at `SERF` 0 with the LatoVar kern of the pair
   (the class value or the glyph-pair value at weight w). Calculate
   G0(nn) at `SERF` 0.
2. At `SERF` s (40 and 100), the target gap is
   `T = G0(L, R) − G0(nn) + Gs(nn)`, where Gs(nn) is the gap of `nn` at
   `SERF` s. Find the kern k that gives the gap T. The measure is monotonic
   in k, so use a bisection on integers.
3. Collision limit: the minimum of d(y) must not be less than the minimum
   of d(y) at `SERF` 0, or `MIN_GAP` (start value: 20 units), which is the
   smaller. If the limit is not obeyed, increase k until it is obeyed.
4. Round k to an integer. If |k| < 10 units, use 0.

As a result, `nn`, `HH` and other straight pairs keep kern 0, and only the
pairs that are different from the `nn` rhythm get a kern. The absolute gap
was rejected: it gives almost every pair a negative kern, removes the serif
spacing in the whole text, and makes the GPOS table much larger.

`SERF` 0 keeps the LatoVar values without calculation.

### Pairs and classes

- **Format 1 glyph pairs:** calculate each pair as above.
- **Format 2 class pairs:** a class value applies to all members, and the
  serifs of the members can be different. Calculate the value with the
  first glyph of each class (the key glyph), for each cell of the
  117 × 92 matrix, also for the cells with value 0 at this time. A cell with
  value 0 that gets a value is a new pair, for example `rv`.
- **Exceptions:** if a member of a class needs a kern that is more than
  `EXC` (start value: 30 units) different from the class value, add a
  format 1 pair for that member. At `SERF` 0 the exception pair has the
  LatoVar class value, not 0: a format 1 match stops the lookup, so 0 would
  change the `SERF` 0 kerning.
- **Glyphs outside the class table** (class 0, and the glyphs that are not
  in the coverage): no new kerning. With the relative gap they keep the
  `SHIFT` rhythm, as the other glyphs do. (Claude's call.)

The master loop in `9_full_font.py` builds `SERF` 100 before `SERF` 0. The
reference for `kern_master` is the instanced LatoVar font `W[w]`, which has
the same glyphs as the `SERF` 0 master, so the loop order can stay. If that
is not true, change the loop order.

### Where the code goes

- New file `tools/jesien/11_kerning.py`: the profiles, the gap measure, and
  a function `kern_master(master, ref, w)` that changes the GPOS values of a
  master. `ref` is the `SERF` 0 master of the same weight.
- `9_full_font.py` calls `kern_master` for each master at `SERF` 40 and 100,
  before it saves the master. New pairs go into all nine masters.

### Tests

In `tests/test_jesien.py`, with HarfBuzz on the built font:

- At `SERF` 0, the kerning of the `KERN_LETTERS` pairs (as in
  `test_font_parity.py`) is the same as LatoVar at weights 100, 400 and 900.
- At `SERF` 100, no pair of the `KERN_LETTERS` matrix (Latin, Cyrillic,
  Greek, figures, punctuation) has a collision. A collision is an overlap of
  the outlines of two neighbor glyphs with an area more than 0. A pair that
  overlaps at `SERF` 0 already is exempt. (Claude's call.)
- At `SERF` 100, the relative gap of sample pairs (`AV`, `To`, `Ty`, `LT`,
  `rv`) is within a tolerance of the relative gap at `SERF` 0.
- `nn` and `HH` have kern 0 at all masters.
- `rv` has a negative kern at `SERF` 100 and 0 at `SERF` 0.

### Documentation

- Remove the kerning limit from the known limits in `README.md`, and say how
  the kerning is made.
- Update `tools/jesien/DESIGN.md` (it says "Not included: kerning").

## Left to the builder

- The start values of `CAP`, `MIN_GAP`, `EXC` and the 10-unit step. Tune
  them on a proof page and record the values in `DESIGN.md`.
- If a key glyph is not a good representative of its class, use the median
  of the members.
- If the exceptions make the GPOS table more than 20% larger, increase `EXC`.
- How to add new format 1 pairs to the existing subtables so that `varLib`
  can merge them.
