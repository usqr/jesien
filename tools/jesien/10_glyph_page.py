"""Make glyph-set.html: all encoded glyphs of Jesien with weight and serif sliders. Args: font page font-url"""
import sys, html, unicodedata as U
from fontTools.ttLib import TTFont
cm = TTFont(sys.argv[1]).getBestCmap()
def group(c):
    n, k = U.name(chr(c), ""), U.category(chr(c))
    if k[0] in "CZ" or k == "Mn": return None
    if k == "Nd": return "Figures"
    if k[0] == "L" and k != "Lm" and "MODIFIER" not in n:
        for s in ("LATIN", "CYRILLIC", "GREEK", "COPTIC"):
            if n.startswith(s): return {"LATIN": "Latin", "CYRILLIC": "Cyrillic"}.get(s, "Greek and Coptic") if s != "LATIN" or c < 0x250 or c >= 0x1e00 else "Phonetic letters and small capitals"
    return "Small raised letters" if k == "Lm" or "MODIFIER LETTER" in n else "Punctuation and currency" if k[0] == "P" or k == "Sc" else "Other symbols"
G = {}
for c in sorted(cm):
    if group(c): G.setdefault(group(c), []).append(c)
order = ["Latin", "Cyrillic", "Greek and Coptic", "Figures", "Punctuation and currency", "Phonetic letters and small capitals", "Small raised letters", "Other symbols"]
TEXT = [("pl", "Zażółć gęślą jaźń. Światło padało na stół, na którym leżała otwarta książka, i nikt nie chciał przerwać ciszy."),
        ("cs", "Příliš žluťoučký kůň úpěl ďábelské ódy. Ľubica a Ťava našly vôbec nejkrásnější čtvrť."),
        ("vi", "Tất cả mọi người sinh ra đều được tự do và bình đẳng về nhân phẩm và quyền."),
        ("uk", "Усі люди народжуються вільними і рівними у своїй гідності та правах. Їжак, ґанок, щастя, 1234567890."),
        ("el", "Όλοι οι άνθρωποι γεννιούνται ελεύθεροι και ίσοι στην αξιοπρέπεια και τα δικαιώματα.")]
KERN = "AVTWYLPFKOCHnorvwyaekx.,-’ДГТУЯЬАОЛΑΤΥΛΟ0147"  # KERN_LETTERS in tests/test_font_parity.py
KERN_TEXT = "AVATAR WAVY TOYOTA LTD. Tomorrow, Yvonne P. Kowalski wrote: “Your vow, Lord.” ГУТЕНБЕРГ, ТЯГА, ДАЛЬ. ΑΤΛΑΣ ΤΥΠΟΣ ΛΑΟΣ. 1147, 7401."
out = ['<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Jesien: glyph set</title><style>',
 f'@font-face{{font-family:S;src:url("{sys.argv[3]}") format("woff2");font-weight:100 900}}',
 ''':root{--w:400;--s:100;--z:40;color-scheme:light dark}*{box-sizing:border-box}
body{margin:0;font:16px/1.5 system-ui,sans-serif;background:Canvas;color:CanvasText}
main{max-width:1200px;margin:auto;padding:16px}
form{position:sticky;top:0;z-index:1;background:Canvas;border-bottom:1px solid GrayText;padding:12px 16px;display:flex;flex-wrap:wrap;gap:8px 24px}
label{display:flex;align-items:center;gap:8px}input{width:150px}output{min-width:3ch;font-variant-numeric:tabular-nums}
.f{font-family:S;font-weight:var(--w);font-variation-settings:"SERF" var(--s)}
.t{font-size:22px;max-width:62ch;margin:0 0 .8em}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(calc(var(--z)*1.75px),1fr));gap:4px;font-size:calc(var(--z)*1px);line-height:1.5;text-align:center}
.k{font-size:calc(var(--z)*1px);line-height:1.4}.k p{margin:0 0 .4em}
.g span{overflow:hidden}section{content-visibility:auto;contain-intrinsic-size:auto 2000px}h1{font-size:24px}h2{font-size:18px;margin:32px 0 8px}</style>''',
 '''<form oninput="for(const e of this.querySelectorAll('input')){document.documentElement.style.setProperty('--'+e.name,e.value);e.nextElementSibling.value=e.value}">
<label>Weight <input type="range" name="w" min="100" max="900" value="400"><output>400</output></label>
<label>Serif <input type="range" name="s" min="0" max="100" value="100"><output>100</output></label>
<label>Size <input type="range" name="z" min="20" max="120" value="40"><output>40</output></label></form>''',
 f'<main><h1>Jesien: glyph set</h1><p>{sum(map(len, G.values()))} characters. The serif is 0 for LatoVar and 100 for the text serif.</p>']
out += [f'<p class="f t" lang="{l}">{t}</p>' for l, t in TEXT]
out.append('<section><h2>Kerning</h2><p>Move the serif from 0 to 100. A kerned pair keeps its LatoVar kern, and only a pair that collides gets a looser kern.</p>'
           f'<p class="f t">{html.escape(KERN_TEXT)}</p><div class="f k">' + "".join(f"<p>{html.escape(' '.join(a + b for b in KERN))}</p>" for a in KERN) + "</div></section>")
for n in order:
    out.append(f'<section><h2>{n} ({len(G[n])})</h2><div class="f g">' + "".join(f'<span title="U+{c:04X}">{html.escape(chr(c))}</span>' for c in G[n]) + "</div></section>")
open(sys.argv[2], "w").write("\n".join(out) + "</main></html>")
