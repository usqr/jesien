# Jesien serif kerning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kerning for Jesien at `SERF` 40 and 100 that keeps the LatoVar gap of each pair relative to the `nn` gap, with `SERF` 0 the same as LatoVar.

**Architecture:** A new module `tools/jesien/11_kerning.py` makes ink profiles of glyphs, calculates the gap of a pair, and solves the kern for many pairs at once with numpy. After `9_full_font.py` saves the nine masters, it opens them again, calls `kern_masters`, saves them, and then builds the variable font. `varLib` interpolates the kern values between the masters.

**Tech Stack:** Python 3, fontTools (TTFont, GPOS otTables, varLib), numpy, uharfbuzz and pytest for the tests. Run everything with `uv run`.

**Spec:** `docs/superpowers/specs/2026-12-15-jesien-serif-kerning-design.md`

## Global Constraints

- UPM is 2000. Masters: `wght` 100, 400, 900 × `SERF` 0, 40, 100.
- `SERF` 0 masters keep the LatoVar kerning exactly (no calculation).
- Target gap: `T = G0(L, R) − G0(nn) + Gs(nn)`. The `nn` gap uses kern 0.
- Gap measure: mean of `min(d(y), CAP)` over rows where the two glyphs have ink, rows at a step of `STEP` = 10 units, from the descender (`p` yMin) to the ascender (`l` yMax).
- `d(y) = advance(L) − right(L, y) + k + left(R, y)`.
- `CAP` = the width of the `n` counter at y = x-height / 2 in the `SERF` 0 master of the weight.
- Collision limit: `min d(y) ≥ min(min d0(y), MIN_GAP)`, with `MIN_GAP` = 20.
- Round k to an integer. If |k| < 10, use 0 (`ZERO` = 10).
- Exception limit `EXC` = 30. Exceptions go into one new format 1 subtable before the format 2 subtable, in all nine masters. At `SERF` 0 an exception has the LatoVar class value.
- No new kerning for class 0 on either side, or for glyphs outside the coverage.
- If a glyph has no ink (for example `space`), the pair keeps its LatoVar value.
- `tools/jesien/` is excluded from ruff. `tests/` obeys the ruff rules in `pyproject.toml`.
- The kerning step must take less than 60 seconds for the nine masters.
- Commits: conventional commits, body in STE, end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Pairs whose ink rows do not overlap (for example `quoteright` + `period`): use the gap between the ink boxes as one row. Test in Task 1.
- Glyphs with no ink in a class or a pair (`space`): keep the LatoVar value, do not crash. Test in Task 2.
- The nine masters must have the same GPOS structure, or `varLib` fails or merges wrongly. Test in Task 2.
- The kern at an intermediate location (`SERF` 70) must be between the values at 40 and 100. Test in Task 3.
- An exception pair must not change `SERF` 0. Test in Task 3 (the parity test).

---

### Task 0: Branch

- [ ] **Step 1:** `git switch -c feat/jesien-serif-kerning` from `master`.
- [ ] **Step 2:** Commit the spec and this plan: `docs: add the Jesien serif kerning design and plan`.

### Task 1: The gap measure and the kern solver

**Files:**
- Create: `tools/jesien/11_kerning.py` (part 1: profiles and solver, no GPOS code)
- Test: `tests/test_jesien_kerning.py`

The tests load the module with `importlib.util.spec_from_file_location("jesien_kerning", ROOT / "tools/jesien/11_kerning.py")`, because the file name starts with a figure.

**Interfaces:**
- Produces:
  - Constants `STEP = 10`, `MIN_GAP = 20`, `ZERO = 10`, `EXC = 30`.
  - `class Profile(NamedTuple): left: np.ndarray; right: np.ndarray; advance: int; box: tuple[float, float] | None` — `left`/`right` have one value for each row, `nan` for a row with no ink. `box` is `(xMin, xMax)` of the ink, `None` if no ink.
  - `rows(font: TTFont) -> np.ndarray` — the y values from the `p` yMin to the `l` yMax at `STEP`, plus `STEP / 2`.
  - `profile(glyph_set, name: str, ys: np.ndarray) -> Profile` — flatten the outline (quadratic curves into 8 lines), and find the leftmost and the rightmost crossing in each row.
  - `base(lp: Profile, rp: Profile) -> np.ndarray` — `d(y)` with k = 0, `nan` where one glyph has no ink. If no row has ink in the two glyphs, return a one-row array with `lp.advance − lp.box[1] + rp.box[0]`.
  - `gap(b: np.ndarray, k: np.ndarray, cap: float) -> np.ndarray` — the measure for N pairs. `b` has shape (N, R), `k` shape (N,).
  - `solve(b: np.ndarray, target: np.ndarray, cap: float, limit: np.ndarray) -> np.ndarray` — integer kerns, shape (N,). Bisection on all N at once in [−1000, 1000]. Then `k = max(k, limit − nanmin(b))`. Then the `ZERO` rule.

- [ ] **Step 1: Write the failing tests**

```python
def test_gap_counts_only_rows_with_ink_in_the_two_glyphs(): ...
    # b = [[100, nan, 300]], k = [0], cap = 1000 → gap == 200
def test_gap_limits_open_rows_to_cap(): ...
    # b = [[100, 900]], cap = 300 → gap == 200
def test_solve_returns_the_kern_that_gives_the_target(): ...
    # b = [[200, 200]], target = [150], limit = [-inf] → k == [-50]
def test_solve_obeys_the_collision_limit(): ...
    # b = [[50, 400]], target = [100], limit = [20] → k == [-30]
def test_solve_sets_small_kerns_to_zero(): ...
    # b = [[200, 200]], target = [205] → k == [0]
def test_base_uses_the_box_gap_when_rows_do_not_overlap(): ...
    # Profiles of `quoteright` and `period` from LatoVar wght 400: base has one row,
    # value == advance(quoteright) − xMax(quoteright) + xMin(period)
def test_profile_of_n_has_two_stems_at_half_x_height(): ...
    # LatoVar wght 400, `n`: left < right in the row nearest x-height / 2, and both not nan
```

- [ ] **Step 2:** Run `uv run pytest tests/test_jesien_kerning.py -v`. Expected: FAIL (module not found).
- [ ] **Step 3:** Implement the interfaces above in `tools/jesien/11_kerning.py`.
- [ ] **Step 4:** Run the tests again. Expected: PASS. Run `uv run ruff check tests/test_jesien_kerning.py`. Expected: no errors.
- [ ] **Step 5:** Commit: `feat: add the gap measure and the kern solver for Jesien`.

### Task 2: Kern the masters

**Files:**
- Modify: `tools/jesien/11_kerning.py` (part 2: GPOS)
- Test: `tests/test_jesien_kerning.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `kern_masters(masters: dict[tuple[int, int], TTFont], refs: dict[int, TTFont]) -> dict[str, int]` — keys of `masters` are `(wght, serf)`. `refs[w]` is the instanced LatoVar font at `w`. The function changes the GPOS of the `SERF` 40 and 100 masters in place, and adds the exception subtable to all nine masters. It returns counts: `{"pairs": …, "cells": …, "new_cells": …, "exceptions": …}`.

The algorithm for each weight w and each serif master s:

1. Find the kern lookup through the `kern` feature (lookup type 9, the extension). Format 1 values are `PairValueRecord.Value1.XAdvance`. Format 2 values are `Class1Record[c1].Class2Record[c2].Value1.XAdvance` (if `Value1` is `None` or has no `XAdvance`, the value is 0).
2. Make the profiles of all glyphs that occur in the lookup, in `refs[w]` and in the master. Calculate `CAP` from `refs[w]`.
3. `G0(nn)`, `Gs(nn)`: the gap of `n n` with k = 0.
4. Format 1: for each pair, `b0 = base(ref profiles)`, `G0 = gap(b0, k0)`, `limit = min(nanmin(b0) + k0, MIN_GAP)`, target as in the constraints, `k = solve(bs, target, CAP, limit)`. Skip pairs with a glyph without ink.
5. Format 2: the same for each cell (c1 ≥ 1, c2 ≥ 1). The key glyph of a class is the member with the lowest glyph ID that has ink. Also solve each member pair `(l, r)` of the cell. If `|k(l, r) − k(cell)| > EXC`, record an exception `(l, r)`.
6. After all masters: the union of exceptions makes one format 1 subtable (`ValueFormat1 = 4`, `ValueFormat2 = 0`), inserted in the lookup before the format 2 subtable, in all nine masters. The value in a serif master is that master's solved member kern. The value in a `SERF` 0 master is the LatoVar class value of the cell. Wrap the subtable in an extension subtable as the others are.
7. Set the format 2 `ValueFormat1 = 4` if a new cell needs a value object.

- [ ] **Step 1: Write the failing tests** (slow tests use the mark `font`, as in `tests/test_jesien.py`)

```python
def test_identity_masters_keep_the_latovar_kerning(): ...
    # refs = {400: LatoVar@400}; masters = {(400, 0), (400, 40), (400, 100)} = copies of LatoVar@400.
    # After kern_masters: every format 1 and format 2 value differs from LatoVar by ≤ ZERO.
def test_wider_glyph_gets_a_tighter_kern(): ...
    # Same as above, but in the (400, 100) master move the outline of `V` 100 units right and add 200 to its advance.
    # Kern of `A V` in that master == LatoVar kern − 100 (± 2); kern of `n n` stays 0.
def test_all_masters_have_the_same_gpos_structure(): ...
    # After the wider-glyph case: the same number of subtables, the same coverage glyphs
    # and the same pairs in each master.
def test_glyph_without_ink_keeps_its_value(): ...
    # A pair with `space` has the LatoVar value in the (400, 100) master.
```

- [ ] **Step 2:** Run `uv run pytest tests/test_jesien_kerning.py -v`. Expected: the four new tests FAIL.
- [ ] **Step 3:** Implement `kern_masters` as above. If a part of the function gets longer than about 40 lines, move it into a helper.
- [ ] **Step 4:** Run the tests again. Expected: PASS. Run ruff on the test file. Expected: no errors.
- [ ] **Step 5:** Commit: `feat: calculate the serif kerning of the Jesien masters`.

### Task 3: Build the font with the new kerning

**Files:**
- Modify: `tools/jesien/9_full_font.py` (the block before `ds.write(...)`)
- Test: `tests/test_jesien.py`
- Output: `build/Jesien/fonts/Jesien[SERF,wght].ttf` and `.woff2`

**Interfaces:**
- Consumes: `kern_masters` from Task 2.

- [ ] **Step 1: Write the failing tests** in `tests/test_jesien.py` (with uharfbuzz, as in `tests/test_font_shaping.py`; `KERN_LETTERS` as in `tests/test_font_parity.py`)

```python
@pytest.mark.parametrize("weight", [100, 400, 900])
def test_serf_zero_keeps_latovar_kerning(weight): ...
    # For all pairs of KERN_LETTERS: kern of Jesien at SERF 0 == kern of LatoVar (± 1).
@pytest.mark.parametrize("weight", [100, 400, 900])
def test_no_new_collisions_at_serf_100(weight): ...
    # For all pairs of KERN_LETTERS, with the kern applied: the ink of the two glyphs
    # does not overlap in any row (use the profiles of Task 1), unless it overlaps at SERF 0.
def test_straight_pairs_have_no_kern(): ...
    # `nn` and `HH` have kern 0 at SERF 0, 40, 100 and wght 100, 400, 900.
def test_rv_gets_a_negative_kern(): ...
    # wght 400: kern of `rv` == 0 at SERF 0, and < 0 at SERF 100.
def test_relative_gap_stays_the_same(): ...
    # wght 400, pairs AV To Ty LT rv: G100(pair) − G100(nn) differs from G0(pair) − G0(nn) by ≤ 15.
def test_intermediate_kern_is_between_the_masters(): ...
    # wght 400, `AV`: the kern at SERF 70 is between the kerns at SERF 40 and 100.
```

- [ ] **Step 2:** Run `uv run pytest tests/test_jesien.py -v`. Expected: the new tests FAIL with the current font (for example `rv`).
- [ ] **Step 3:** In `9_full_font.py`, after the master loop and before `ds.write`, load the nine master files, call `kern_masters(masters, W)`, print the counts, and save the masters again.
- [ ] **Step 4:** Rebuild:

```sh
mkdir -p /tmp/jesien-work
uv run python tools/jesien/9_full_font.py /tmp/jesien-work build/Jesien/fonts tools/jesien/refs.py
uv run python tools/jesien/check_full.py tools/jesien/refs.py "build/Jesien/fonts/Jesien[SERF,wght].ttf"
```

Expected: the build ends with the glyph count and the file sizes. The check shows 0 `SERF` 0 advance differences. The kerning step takes less than 60 seconds. The TTF gets no more than 20% larger (2,223,976 bytes at this time).

- [ ] **Step 5:** Run `uv run pytest tests/test_jesien.py tests/test_jesien_kerning.py -v`. Expected: PASS.
- [ ] **Step 6:** Commit the code, the tests and the rebuilt fonts: `feat: add serif kerning to the Jesien font`.

### Task 4: Proof, tune, and document

**Files:**
- Modify: `tools/jesien/10_glyph_page.py` (add a kerning proof section)
- Modify: `docs/jesien-glyph-set.html` (output of `10_glyph_page.py`)
- Modify: `README.md` (known limits), `tools/jesien/DESIGN.md`

- [ ] **Step 1:** Add to the glyph page a text block with the `KERN_LETTERS` pairs and a sample paragraph, with the `SERF` and `wght` sliders. Regenerate the page with the command at the top of `10_glyph_page.py`.
- [ ] **Step 2:** Open the page in a browser. Compare `SERF` 0 and 100 at 16 px and at 72 px. Look for pairs that are too tight or too loose. If necessary, change `CAP`, `MIN_GAP`, `EXC` or `STEP`, and do Task 3 steps 4 and 5 again.
- [ ] **Step 3:** In `README.md`, replace "Kerning is the LatoVar kerning. It does not include the serifs." with one sentence that says how the kerning is made. In `DESIGN.md`, remove "kerning" from "Not included" and record the final values of `CAP`, `MIN_GAP`, `EXC` and `STEP`.
- [ ] **Step 4:** Run the full test suite: `uv run pytest`. Expected: PASS, or only the failures that were there before this work (compare with `master`).
- [ ] **Step 5:** Commit: `docs: record the Jesien serif kerning`.
