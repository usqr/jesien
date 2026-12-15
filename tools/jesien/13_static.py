"""Jesien static fonts: one TTF and one WOFF2 for each fvar named instance.

For apps that do not read variable fonts. The names come from STAT (12_names.py), so a
SERF 0 instance is in the family "Jesien Sans". The overlaps are removed with skia-pathops,
because some apps draw overlapping contours of a static font with gaps or dark spots.

pathops can give a wrong union where two contours have the same edge (tau: the stem top is
on the bar top). Thus each glyph is rendered with FreeType before and after the removal. A
glyph that changed gets its original contours back. The overlap flag stays on each glyph
that still has an overlap, as in the variable font.

Usage: 13_static.py "build/Jesien/fonts/Jesien[SERF,wght].ttf" outdir
"""
import copy
import io
import os
import sys

import freetype
import numpy as np
import pathops
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import componentsOverlap, removeOverlaps
from fontTools.varLib import instancer

OVERLAP_SIMPLE, OVERLAP_COMPOUND = 0x40, 0x400
PPEM = 250  # 8 font units a pixel
TOLERANCE = 0.01  # the part of the ink that can change, for pixels at the edge


def _drop_duplicate_components(font) -> None:
    """Remove a component that is the same as an earlier one (f_j has f_uni0237 two times)."""
    for glyph in font["glyf"].glyphs.values():
        if not glyph.isComposite():
            continue
        seen, keep = set(), []
        for c in glyph.components:
            key = (c.glyphName, c.x, c.y, str(getattr(c, "transform", None)))
            if key not in seen:
                seen.add(key)
                keep.append(c)
        glyph.components = keep


def _render(font) -> list:
    """(left, top, gray pixels) of each glyph, without hinting."""
    data = io.BytesIO()
    font.save(data)
    face = freetype.Face(io.BytesIO(data.getvalue()))
    face.set_pixel_sizes(0, PPEM)
    out = []
    for gid in range(face.num_glyphs):
        face.load_glyph(gid, freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
        bm = face.glyph.bitmap
        pixels = np.array(bm.buffer, dtype=np.int32).reshape(bm.rows, bm.pitch)[:, :bm.width]
        out.append((face.glyph.bitmap_left, face.glyph.bitmap_top, pixels))
    return out


def _changed(a, b) -> bool:
    """True if the two renders differ by more than the edge tolerance."""
    left, top = min(a[0], b[0]), max(a[1], b[1])
    rows = max(top - x[1] + x[2].shape[0] for x in (a, b))
    cols = max(x[0] - left + x[2].shape[1] for x in (a, b))
    canvas = np.zeros((2, rows, cols), dtype=np.int32)
    for i, (x, y, px) in enumerate((a, b)):
        canvas[i, top - y:top - y + px.shape[0], x - left:x - left + px.shape[1]] = px
    diff, ink = np.abs(canvas[0] - canvas[1]).sum() / 255, canvas[0].sum() / 255
    return diff > max(2.0, TOLERANCE * ink)


def _overlaps(glyph_set, glyf, name: str) -> bool:
    glyph = glyf[name]
    if glyph.isComposite():
        return componentsOverlap(glyph, glyph_set)
    if glyph.numberOfContours <= 0:
        return False
    raw = pathops.Path()
    glyph_set[name].draw(pathops.PathPen(raw, glyph_set))
    union = pathops.Path(raw)
    union.simplify()
    return abs(raw.area - union.area) > 1


def _set_overlap_flags(font, keep=(), all_glyphs: bool = False) -> None:
    """Set the overlap flag on each glyph in keep, or that has an overlap (or on all glyphs).
    Clear it on the others."""
    glyf, glyph_set = font["glyf"], font.getGlyphSet()
    for name in glyf.keys():
        glyph = glyf[name]
        flag = all_glyphs or name in keep or _overlaps(glyph_set, glyf, name)
        if glyph.isComposite():
            for i, c in enumerate(glyph.components):
                c.flags = c.flags | OVERLAP_COMPOUND if flag and i == 0 else c.flags & ~OVERLAP_COMPOUND
        elif glyph.numberOfContours > 0:
            glyph.flags[0] = glyph.flags[0] | OVERLAP_SIMPLE if flag else glyph.flags[0] & ~OVERLAP_SIMPLE


def _remove_overlaps(font) -> list[str]:
    """Remove the overlaps, and restore each glyph that renders differently. Returns those."""
    glyf, order = font["glyf"], font.getGlyphOrder()
    before = {g: copy.deepcopy(glyf[g]) for g in order}
    lsb = {g: font["hmtx"][g] for g in order}
    renders = _render(font)
    removeOverlaps(font, ignoreErrors=True)
    _set_overlap_flags(font, all_glyphs=True)  # FreeType oversamples flagged glyphs: render alike
    restored = [g for g, a, b in zip(order, renders, _render(font), strict=True) if _changed(a, b)]
    for g in restored:
        glyf[g] = before[g]
        font["hmtx"][g] = lsb[g]
    return restored


def instance(font, location: dict):
    """A static font at the location, with names from STAT, and with overlaps removed."""
    static = instancer.instantiateVariableFont(font, location, updateFontNames=True,
                                               overlap=instancer.OverlapMode.KEEP_AND_SET_FLAGS)
    _drop_duplicate_components(static)
    _set_overlap_flags(static, all_glyphs=True)
    static.restored = _remove_overlaps(static)
    _set_overlap_flags(static, keep=set(static.restored))
    return static


def instances(font):
    """(PostScript name, location) of each named instance."""
    name = font["name"]
    return [(name.getDebugName(i.postscriptNameID), i.coordinates) for i in font["fvar"].instances]


def main(path: str, out: str) -> None:
    os.makedirs(out, exist_ok=True)
    variable = TTFont(path)
    for ps, location in instances(variable):
        f = instance(variable, location)
        f.save(f"{out}/{ps}.ttf")
        f.flavor = "woff2"
        f.save(f"{out}/{ps}.woff2")
        print(ps, "restored:", " ".join(f.restored) or "none", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
