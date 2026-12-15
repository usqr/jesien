"""Throwaway study font: overlapping serif contours on Lato outlines. Axes wght SERF BRKT SRFT CTRS."""
import sys,io,copy
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.varLib import instancer, build as vbuild
from fontTools.designspaceLib import DesignSpaceDocument, AxisDescriptor, SourceDescriptor
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
SRC='build/LatoVar/fonts/LatoVar[wght].ttf'; OUT=sys.argv[1]
TXT=''.join(map(chr,range(32,127)))+'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ’‘“”–—·→'
o=subset.Options(); o.hinting=False; o.layout_features=['kern','liga']; o.notdef_outline=True; o.name_IDs=['*']
f=TTFont(SRC); s=subset.Subsetter(o); s.populate(text=TXT); s.subset(f)
b=io.BytesIO(); f.save(b)
def inst(w):
    b.seek(0); return instancer.instantiateVariableFont(TTFont(b),{'wght':w},overlap=instancer.OverlapMode.KEEP_AND_SET_FLAGS)
# contrast: x from weight w, y from a lighter weight
PAIR={100:100,400:330,900:560}
W={w:inst(w) for w in PAIR}; Y={w:inst(v) for w,v in PAIR.items()}
def outline(font,g):
    gs=font.getGlyphSet(); p=DecomposingRecordingPen(gs); gs[g].draw(p); return p.value,gs[g].width
ref=W[400]; cm=ref.getBestCmap(); order=ref.getGlyphOrder()
def height(font,ch):
    g=font['glyf'][font.getBestCmap()[ord(ch)]]; return g.yMax
P={ # reach, thickness (thin, slab), bracket max, flag drop
 100:dict(L=120,t0=14,t1=26,b=330,d=70),400:dict(L=158,t0=34,t1=128,b=330,d=80),900:dict(L=150,t0=70,t1=215,b=330,d=90)}
# masks: for every flat terminal in order found: which sides. key glyph -> {(level,idx):'L','R','LR','F'(flag)}
lo='b0:LR'
TAB={'a':'b-1:R','b':'t0:F','d':'t0:F b0:R','f':'b0:LR','h':'t0:F b0:LR b1:LR','i':'t0:F b0:LR','j':'t0:F','k':'t0:F b0:LR b1:LR t1:R','l':'t0:F b0:LR',
'm':'f0:F b0:LR b1:LR b2:LR','n':'f0:F b0:LR b1:LR','p':'f0:F b0:LR','q':'b0:LR','r':'f0:F b0:LR','u':'t0:F t1:F b-1:R','v':'t0:LR t-1:LR','w':'t0:LR t-1:LR',
'x':'t0:LR t1:LR b0:LR b1:LR','y':'t0:LR t-1:LR','A':'b0:LR b-1:LR','B':'t0:L','D':'t0:L b0:L','E':'t0:L b0:L','F':'t0:L b0:LR','H':'t0:LR t1:LR b0:LR b1:LR',
'I':'t0:LR b0:LR','J':'t0:LR','K':'t0:LR t1:LR b0:LR b1:LR','L':'t0:LR b0:L','M':'t0:L t-1:R b0:LR b-1:LR','N':'t0:L t-1:LR b0:LR','P':'t0:L b0:LR','R':'t0:L b0:LR b1:R',
'T':'b0:LR','U':'t0:LR t1:LR','V':'t0:LR t-1:LR','W':'t0:LR t-1:LR','X':'t0:LR t1:LR b0:LR b1:LR','Y':'t0:LR t-1:LR b0:LR'}
BEAK={'E':'TR BR','F':'TR','L':'BR','T':'TL TR','Z':'TL BR','z':'TL BR'}
DIA=dict(zip('ąćęłńóśźżĄĆĘŁŃÓŚŹŻ','acelnoszzACELNOSZZ'))
def conts(val):
    out=[]
    for op,a in val:
        if op=='moveTo': out.append([[a[0]],[True]])
        elif op=='lineTo': out[-1][0].append(a[0]); out[-1][1].append(True)
        elif op=='qCurveTo':
            out[-1][0].extend(a); out[-1][1].extend([False]*(len(a)-1)+[True])
    return out
def flat_at(p,on,h):
    """crossings of one contour with y=h"""
    pts=[];n=len(p);i=0
    k=on.index(True); p=p[k:]+p[:k]; on=on[k:]+on[:k]
    cur=p[0]; pts=[cur]; buf=[]
    for q,o_ in list(zip(p,on))[1:]+[(p[0],True)]:
        if not o_: buf.append(q); continue
        offs=buf; buf=[]
        for m,c in enumerate(offs):
            e=q if m==len(offs)-1 else ((c[0]+offs[m+1][0])/2,(c[1]+offs[m+1][1])/2)
            for z in range(1,13):
                u=z/12; pts.append(tuple((1-u)**2*cur[v]+2*u*(1-u)*c[v]+u*u*e[v] for v in(0,1)))
            cur=e
        if not offs: pts.append(q)
        cur=q
    xs=[]
    for a_,b_ in zip(pts,pts[1:]):
        if (a_[1]<=h<b_[1]) or (b_[1]<=h<a_[1]): xs.append(a_[0]+(h-a_[1])*(b_[0]-a_[0])/(b_[1]-a_[1]))
    return sorted(xs)
def terminals(C,base):
    xh,cap=height(ref,'x'),height(ref,'H'); asc=height(ref,'l'); de=ref['glyf'][cm[ord('p')]].yMin
    r=dict(b=[],t=[],f=[])
    for ci,(p,on) in enumerate(C):
        n=len(p)
        for i in range(n):
            j=(i+1)%n
            if not(on[i] and on[j]) or abs(p[i][1]-p[j][1])>1 or abs(p[i][0]-p[j][0])<60: continue
            y=p[i][1]; e=(ci,i,j)
            if min(abs(y),abs(y-de))<5: r['b'].append(e)
            elif min(abs(y-xh),abs(y-cap),abs(y-asc))<3: r['f' if base in 'mnpr' else 't'].append(e)
    for k in r: r[k].sort(key=lambda e:min(C[e[0]][0][e[1]][0],C[e[0]][0][e[2]][0]))
    return r
def bars(C):
    xs=[x for p,_ in C for x,_ in p]; return min(xs),max(xs)
base_of={}
for ch in TXT:
    if ord(ch) in cm: base_of.setdefault(cm[ord(ch)],DIA.get(ch,ch))
REP=[]
def plan(g):
    ch=base_of.get(g); 
    if ch is None or (ch not in TAB and ch not in BEAK): return []
    C=conts(outline(ref,g)[0]); T=terminals(C,ch); out=[]
    for tok in TAB.get(ch,'').split():
        a,m=tok.split(':'); lv,ix=a[0],int(a[1:])
        try: e=T[lv][ix]
        except IndexError: REP.append((g,tok,{k:len(v) for k,v in T.items()})); continue
        for s in m: out.append((lv,e,s))
    for tok in BEAK.get(ch,'').split(): out.append(('beak',None,tok))
    return out
PLAN={g:plan(g) for g in order}
def serif(C,item,serf,L,t,b,d,stem):
    lv,e,side=item; p,on=C[e[0]]; fl=sorted([p[e[1]],p[e[2]]]); y0=fl[0][1]; v=1 if lv=='b' else -1
    if lv=='f': side='F'
    sg=1 if side=='R' else -1
    def edge(h):
        xs=flat_at(p,on,y0+v*h); sp=list(zip(xs[::2],xs[1::2])); tgt=fl[0][0] if sg<0 else fl[1][0]
        ov=lambda s_:min(s_[1],fl[1][0]+v*0)-max(s_[0],fl[0][0])
        return max(sp,key=ov)
    e1,e2=edge(110),edge(190); ix=0 if sg<0 else 1
    sl=0 if lv=='f' else (e2[ix]-e1[ix])/80
    x0=fl[0][0] if lv=='f' else e1[ix]-sl*110
    if abs(sl)>.9: sl=0;x0=fl[ix][0]
    inn=min(e1[1]-e1[0],stem)*.5
    soft=max(0,(x0-fl[ix][0])*sg)+2 if lv!='f' else 0   # rounded corner: hide the serif at SERF 0
    ins=-sg*soft*(1-serf) if soft>4 else 0
    if side!='F': d=0
    X=lambda hh:x0+sl*hh
    pts=[(X(0)-sg*inn,y0),(X(0)+ins,y0),(X(d)+sg*L+ins,y0+v*d),(X(d)+sg*L+ins,y0+v*(d+t)),(X(d+t)+ins,y0+v*(d+t)),(X(d+t+b)+ins,y0+v*(d+t+b)),(X(d+t+b)-sg*inn,y0+v*(d+t+b))]
    return pts,[1,1,1,1,0,1,1]
def beak(C,tok,g,D,t,b):
    # arm end: vertical line at the far side of the top/bottom bar
    best=None
    ys=[y for p,_ in C for _,y in p if 1]; 
    for p,on in C:
        n=len(p)
        for i in range(n):
            j=(i+1)%n
            if on[i] and on[j] and abs(p[i][0]-p[j][0])<40 and 10<abs(p[i][1]-p[j][1])<330:
                yy=sorted((p[i][1],p[j][1])); x=p[i][0] if (p[i][1]>p[j][1])==(tok[0]=='T') else p[j][0]
                score=(yy[1] if tok[0]=='T' else -yy[0])*10+(x if tok[1]=='R' else -x)
                if best is None or score>best[0]: best=(score,x,yy)
    _,x,(y1,y2)=best; sg=1 if tok[1]=='R' else -1
    out,inn=(y2,y1) if tok[0]=='T' else (y1,y2); v=-1 if tok[0]=='T' else 1
    pts=[(x,out),(x,inn+v*D),(x-sg*t,inn+v*D),(x-sg*t,inn),(x-sg*(t+b),inn),(x-sg*(t+b),out)]
    return pts,[1,1,1,0,1,1]
def area(p): return sum(a[0]*c[1]-c[0]*a[1] for a,c in zip(p,p[1:]+p[:1]))/2
SIGN={}
def glyph(g,w,serf=0,brkt=0,srft=0,ctrs=0):
    val,adv=outline(W[w],g); C=conts(val)
    if ctrs:
        V=conts(outline(Y[w],g)[0]); ch=base_of.get(g,'x'); r=height(W[w],'x')/height(Y[w],'x') if ch.islower() else height(W[w],'H')/height(Y[w],'H')
        C=[([(x,y2*(r if y2>0 else 1)) for (x,_),(_,y2) in zip(p,q)],on) for (p,on),(q,_) in zip(C,V)]
    k=P[w]; L=k['L']*serf; t=k['t0']+(k['t1']-k['t0'])*srft; bb=k['b']*brkt; d=k['d']*brkt
    add=[]
    for n,it in enumerate(PLAN[g]):
        small=.62 if base_of[g] in 'vwxykKMWmAVXY' else 1   # shorter serifs where space is tight
        for L_,real in ((L,1),):
            mk=lambda l:beak(C,it[2],g,l*.8,t*.9,bb*.35) if it[0]=='beak' else serif(C,it,serf if l==L else 1,l*small,t,bb,d,{100:24,400:185,900:320}[w])
        if (g,n) not in SIGN: SIGN[g,n]=area(mk(k['L'])[0])>0
        pts,on=mk(L)
        if not SIGN[g,n]: pts=pts[::-1]; on=on[::-1]
        # start on an on-curve point
        add.append((pts,on))
    items=PLAN[g]; q_=.46 if (base_of.get(g) or '-') in 'vwxyVWXYA' else .3; lsb=any(i[0]!='beak' and i[2] in'LF' for i in items)*q_*L; rsb=any(i[0]!='beak' and i[2]=='R' for i in items)*q_*L
    pen=TTGlyphPen(None)
    for pts,on in C+add:
        q=[(round(x+lsb),round(y)) for x,y in pts]
        pen.moveTo(q[0]); buf=[]
        for pt,o_ in list(zip(q,on))[1:]:
            buf.append(pt)
            if o_:
                pen.lineTo(pt) if len(buf)==1 else pen.qCurveTo(*buf); buf=[]
        if buf: pen.qCurveTo(*buf,q[0])
        pen.closePath()
    return pen.glyph(dropImpliedOnCurves=False),round(adv+lsb+rsb)
AX=['SERF','BRKT','SRFT','CTRS']
ds=DesignSpaceDocument()
def axis(tag,name,lo,de,hi):
    a=AxisDescriptor(); a.tag=tag;a.name=name;a.minimum,a.default,a.maximum=lo,de,hi; ds.addAxis(a); return a
wa=axis('wght','Weight',100,400,900)
for t,n in zip(AX,['Serif','Bracket','Serif Thickness','Contrast']): axis(t,n,0,0,100)
import os
for w in (400,100,900):
    for x in [None]+AX:
        m=copy.deepcopy(W[w]); 
        for t in ('STAT','fvar','avar','gvar','HVAR','MVAR'): 
            if t in m: del m[t]
        for g in order:
            gl,adv=glyph(g,w,**({x.lower():1} if x else {})); m['glyf'][g]=gl
            gl.recalcBounds(m['glyf']); m['hmtx'][g]=(adv,getattr(gl,'xMin',0) if gl.numberOfContours else 0)
        for i in m['name'].names:
            if i.nameID in(1,16): i.string='Serif Study'
            if i.nameID==4: i.string='Serif Study'
            if i.nameID==6: i.string='SerifStudy-Regular'
        fn=f'{OUT}/m-{w}-{x}.ttf'; m.save(fn)
        d=SourceDescriptor(); d.path=fn; d.name=f'{w}{x}'; d.location={'Weight':w,**{n:(100 if t==x else 0) for t,n in zip(AX,['Serif','Bracket','Serif Thickness','Contrast'])}}
        ds.addSource(d)
print('missing terminals:',REP)
ds.write(OUT+'/s.designspace')
vf,_,_=vbuild(OUT+'/s.designspace')
for g in vf['glyf'].glyphs:
    q=vf['glyf'][g]
    if q.numberOfContours>0: q.flags[0]|=0x40
# keep the Lato avar curve for weight
src=TTFont(SRC)
if 'avar' in src:
    from fontTools.ttLib import newTable
    av=newTable('avar'); av.segments={t.axisTag:{-1:-1,0:0,1:1} for t in vf['fvar'].axes}; av.segments['wght']=src['avar'].segments['wght']; av.majorVersion,av.minorVersion=1,0; vf['avar']=av
vf.save(OUT+'/SerifStudy.ttf'); vf.flavor='woff2'; vf.save(OUT+'/SerifStudy.woff2')
print(os.path.getsize(OUT+'/SerifStudy.ttf'),os.path.getsize(OUT+'/SerifStudy.woff2'))
