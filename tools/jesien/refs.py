import sys,json
sys.path.insert(0,sys.argv[1]+'/work')
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen
class Flat(BasePen):
    def __init__(s,gs): super().__init__(gs); s.c=[]
    def _moveTo(s,p): s.c.append([p])
    def _lineTo(s,p): s.c[-1].append(p)
    def _qCurveToOne(s,a,b):
        p=s.c[-1][-1]
        for i in range(1,17):
            t=i/16; s.c[-1].append(tuple((1-t)**2*p[k]+2*t*(1-t)*a[k]+t*t*b[k] for k in(0,1)))
def spans(gs,g,v,ax):   # nonzero winding union
    f=Flat(gs); gs[g].draw(f); xs=[]; o=1-ax
    for c in f.c:
        for a,b in zip(c,c[1:]+c[:1]):
            if (a[o]<=v<b[o]) or (b[o]<=v<a[o]):
                xs.append((a[ax]+(v-a[o])*(b[ax]-a[ax])/(b[o]-a[o]),1 if b[o]>a[o] else -1))
    xs.sort(); w=0;out=[]
    for x,d in xs:
        if w==0: s=x
        w+=d
        if w==0 and x-s>.5:
            if out and s-out[-1][1]<.5: out[-1]=(out[-1][0],x)
            else: out.append((s,x))
    return out
def bb(gs,g): p=BoundsPen(gs); gs[g].draw(p); return p.bounds
def meas(path,loc,label):
    f=TTFont(path); gs=f.getGlyphSet(location=loc); cm=f.getBestCmap(); g=lambda c:cm[ord(c)]
    u=f['head'].unitsPerEm; xh=bb(gs,g('x'))[3]; cap=bb(gs,g('H'))[3]; asc=bb(gs,g('l'))[3]; de=bb(gs,g('p'))[1]
    st=spans(gs,g('l'),xh*.55,0)[0]; stem=st[1]-st[0]
    o=bb(gs,g('o')); ov=spans(gs,g('o'),(o[1]+o[3])/2,0)[0]; oh=min(b-a for a,b in spans(gs,g('o'),(o[0]+o[2])/2,1)[:1])
    H=spans(gs,g('H'),cap*.25,0)[0]; foot=spans(gs,g('H'),cap*.004,0)[0]
    reach=H[0]-foot[0]; t=b=0
    if reach>cap*.01:
        y=1
        while y<cap*.25:
            e=H[0]-spans(gs,g('H'),y,0)[0][0]
            if not t and e<reach*.5: t=y
            if e<reach*.04: b=y;break
            y+=u/1000
    r=lambda v:round(100*v/xh,1)
    return dict(font=label,upm=u,xh_em=round(xh/u*100,1),xh_cap=round(xh/cap,3),asc=r(asc),desc=r(de),stem=r(stem),o_v=r(ov[1]-ov[0]),o_h=r(oh),contrast=round(oh/(ov[1]-ov[0]),2),o_w=r(o[2]-o[0]),n_adv=r(gs[g('n')].width),l_adv=r(gs[g('l')].width),H_adv=r(gs[g('H')].width),capstem=r(H[1]-H[0]),serif_reach=r(reach),reach_stem=round(reach/(H[1]-H[0]),2),serif_t=r(t),bracket_top=r(b),axes=[(a.axisTag,a.minValue,a.defaultValue,a.maxValue) for a in f['fvar'].axes] if 'fvar' in f else 'static',glyphs=f['maxp'].numGlyphs)
S=sys.argv[1]+'/ref/'; L='build/LatoVar/fonts/LatoVar[wght].ttf'; R=[]
w=dict(wght=400)
for p,l,n in [(L,w,'LatoVar 400'),(S+'Aleo.ttf',w,'Aleo'),(S+'Roboto.ttf',w,'Roboto'),(S+'RobotoSlab.ttf',w,'Roboto Slab'),(S+'RobotoSerif.ttf',dict(wght=400,opsz=14),'Roboto Serif'),(S+'SourceSans3.ttf',w,'Source Sans 3'),(S+'SourceSerif4.ttf',dict(wght=400,opsz=14),'Source Serif 4'),(S+'PlexSans.ttf',w,'Plex Sans'),(S+'PlexSerif.ttf',{},'Plex Serif'),(S+'PTSans.ttf',{},'PT Sans'),(S+'PTSerif.ttf',{},'PT Serif'),(S+'NotoSans.ttf',w,'Noto Sans'),(S+'NotoSerif.ttf',w,'Noto Serif'),(S+'MerriweatherSans.ttf',w,'Merriweather Sans'),(S+'Merriweather.ttf',dict(wght=400,opsz=18),'Merriweather'),(S+'AlegreyaSans.ttf',{},'Alegreya Sans'),(S+'Alegreya.ttf',w,'Alegreya'),(S+'Commissioner.ttf',dict(wght=400,FLAR=0,VOLM=0),'Commissioner 0/0'),(S+'Commissioner.ttf',dict(wght=400,FLAR=100,VOLM=0),'Commissioner FLAR100'),(S+'Commissioner.ttf',dict(wght=400,FLAR=100,VOLM=100),'Commissioner F100 V100'),(S+'Fraunces.ttf',dict(wght=400,opsz=14),'Fraunces')]:
    R.append(meas(p,l,n))
k=[x for x in R[0] if x not in('axes','upm')]
print('\t'.join(k))
for r in R: print('\t'.join(str(r[x]) for x in k))
for r in R: print(r['font'],r['axes'])
json.dump(R,open(sys.argv[1]+'/work/refs.json','w'))
f=TTFont(S+'Decovar.ttf'); print('Decovar glyphs',f['maxp'].numGlyphs,[(a.axisTag,f['name'].getDebugName(a.axisNameID),a.minValue,a.defaultValue,a.maxValue) for a in f['fvar'].axes])
for n in('Aleo','Commissioner'):
    a=TTFont(S+n+'.ttf');
    for i in (0,9,10,13): print(n,i,(a['name'].getDebugName(i) or '')[:200])
# work volume in LatoVar
f=TTFont(L); gl=f['glyf']; cm=f.getBestCmap(); rev={}
for c,g in cm.items(): rev.setdefault(g,c)
import unicodedata
from collections import Counter
C=Counter()
for g in f.getGlyphOrder():
    q=gl[g]; n=q.numberOfContours
    if n==0: C['empty']+=1;continue
    if q.isComposite(): C['composite']+=1;continue
    u=rev.get(g); s='alt/unencoded' if u is None else unicodedata.name(chr(u),'?').split()[0]+('' if not unicodedata.category(chr(u)).startswith('L') else ' letter')
    C[s]+=1
print(C.most_common(25))
