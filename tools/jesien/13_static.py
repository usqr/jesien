"""Jesien static fonts: one TTF and one WOFF2 for each fvar named instance.

For apps that do not read variable fonts. The names come from STAT (12_names.py), so a
SERF 0 instance is in the family "Jesien Sans". Overlaps stay, with the overlap flag set,
as in the variable font.

Usage: 13_static.py "build/Jesien/fonts/Jesien[SERF,wght].ttf" outdir
"""
import os
import sys

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer


def instance(font, location: dict):
    """A static font at the location, with names from STAT."""
    return instancer.instantiateVariableFont(font, location, updateFontNames=True,
                                             overlap=instancer.OverlapMode.KEEP_AND_SET_FLAGS)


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
        print(ps, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
