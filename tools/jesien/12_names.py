"""Jesien named instances: the 9 LatoVar weights at SERF 100 (serif) and SERF 0 (sans).

Apps that install the font (GDI, the font menus, Chrome and Edge for local fonts) show only
the fvar named instances, so without them an installed Jesien has one style. The STAT table
names the same values: "Serif" and "Regular" are elidable, so SERF 0 gets "Sans" names.

Run on a built font to rewrite its names in place: 12_names.py font.ttf [font.woff2 ...]
9_full_font.py calls name_instances() on the font it builds.
"""
import sys

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._f_v_a_r import NamedInstance

FAMILY = "Jesien"
WEIGHTS = {100: "Hairline", 200: "Thin", 300: "Light", 400: "Regular", 500: "Medium",
           600: "Semibold", 700: "Bold", 800: "Heavy", 900: "Black"}
SERIFS = {100: "", 0: "Sans"}  # SERF value: the word before the weight
WINDOWS = ((3, 1, 0x409),)  # the font has Windows names only


def style(serif: int, weight: int) -> str:
    """The subfamily name: "Bold", "Sans Bold", "Regular", "Sans"."""
    words = [SERIFS[serif]] + ([] if serif != 100 and weight == 400 else [WEIGHTS[weight]])
    return " ".join(w for w in words if w)


def _drop_names(font) -> None:
    """Remove the name records above 255 that no fvar axis uses: old instance and STAT names."""
    keep = {a.axisNameID for a in font["fvar"].axes}
    font["name"].names = [n for n in font["name"].names if n.nameID < 256 or n.nameID in keep]


def _instances(font) -> None:
    name, fvar = font["name"], font["fvar"]
    fvar.instances = []
    for serif in SERIFS:
        for weight in WEIGHTS:
            sub = style(serif, weight)
            inst = NamedInstance()
            inst.coordinates = {"wght": weight, "SERF": serif}
            inst.subfamilyNameID = name.addName(sub, WINDOWS)
            inst.postscriptNameID = name.addName(f"{FAMILY}-{sub.replace(' ', '')}", WINDOWS)
            fvar.instances.append(inst)


def _stat(font) -> None:
    weights = [dict(value=w, name=n, flags=2 if w == 400 else 0) for w, n in WEIGHTS.items()]
    serifs = [dict(value=100, name="Serif", flags=2), dict(value=0, name="Sans")]
    # GDI joins the value names in AxisOrdering, and the fontTools instancer (13_static.py)
    # in record order, so SERF goes first in both: "Sans Bold", as in fvar
    buildStatTable(font, [dict(tag="SERF", name="Serif", ordering=0, values=serifs),
                          dict(tag="wght", name="Weight", ordering=1, values=weights)],
                   elidedFallbackName=2, macNames=False)


def name_instances(font) -> None:
    """Give the font its named instances, STAT axis values, and full name."""
    _drop_names(font)
    _instances(font)
    _stat(font)
    font["name"].setName(f"{FAMILY} Regular", 4, 3, 1, 0x409)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        f = TTFont(path)
        name_instances(f)
        f.save(path)
