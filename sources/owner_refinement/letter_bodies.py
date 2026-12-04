# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Owner-directed 1.005 letter bodies, built from Nambli's own primitives.

The input UFO is modified in memory. The baseline is read-only. Attached
cedillas/ogoneks/horns belong to the following marks pass. Geometry is drawn
upright then sheared once for each true italic face.
"""
from __future__ import annotations
import copy
import json
import math
import unicodedata as ud
import pathops
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import RecordingPointPen
from fontTools.pens.basePen import BasePen
from ufoLib2.objects import Glyph
from primitives import path, stroke, line, ring, ellipse
from design import arc
from outline_polish import polish
from smooth_contours import repair_quantized_g1
from finalize_visual_outlines import remove_zero_length_segments
from diacritic_scope import preserved_contours

STEMS={300:80,400:100,500:114,600:123,700:132,800:146}
COVERED=['R002','R014','R015','R026','R027','R028','R032','R033','R034','R035','R036','R037','R042','R044','R045','R046','R049','R050','R052','R054','R055','R056','R057','R059','R063','R067','R068','R069','R070','R071','R072','R073']

class CubicPen(BasePen):
    def __init__(self,out):super().__init__(None);self.out=out
    def _moveTo(self,p):self.out.moveTo(p)
    def _lineTo(self,p):self.out.lineTo(p)
    def _curveToOne(self,a,b,c):self.out.curveTo(a,b,c)
    def _qCurveToOne(self,a,b):
        p=self._getCurrentPoint()
        self.out.curveTo(tuple(x+(y-x)*2/3 for x,y in zip(p,a)),tuple(x+(y-x)*2/3 for x,y in zip(b,a)),b)
    def _closePath(self):self.out.closePath()
    def _endPath(self):self.out.endPath()

def combine(*parts):
    out=pathops.Path()
    for p in parts:out=pathops.op(out,p,pathops.PathOp.UNION,clockwise=True)
    return out

def geometry(g):
    p=pathops.Path();g.draw(CubicPen(p.getPen()));return p

def recording(g):
    p=RecordingPointPen();g.drawPoints(p);return p.value

def shift_contour(c,dx=0,dy=0):
    result=copy.deepcopy(c)
    for p in result.points:p.x+=dx;p.y+=dy
    return result

def apply(font,baseline):
    cmap={cp:g.name for g in font for cp in g.unicodes}
    oldmap={cp:g.name for g in baseline for cp in g.unicodes}
    t=STEMS[font.info.openTypeOS2WeightClass]
    sl=-math.tan(math.radians(font.info.italicAngle or 0))
    changed={};direct=set();connected=[];manual=[]
    def name(cp):return cmap.get(ord(cp) if isinstance(cp,str) else cp)
    def get(cp,upright=True,source=None):
        src=source or font;n=name(cp) if isinstance(cp,(str,int)) and (not isinstance(cp,str) or len(cp)==1) else cp
        p=geometry(src[n]);return p.transform(1,0,-sl,1,265*sl,0) if upright else p
    def put(cp,p,width=None,reason='',fillet=4.,already_slanted=False,g1_shift=1.,g1_control_shift=3.):
        n=name(cp) if isinstance(cp,int) or isinstance(cp,str) and len(cp)==1 else cp
        if not n or n not in font:return
        if fillet:
            p,_=polish(p,distance=fillet,minimum_angle=10)
        if not already_slanted and sl:p=p.transform(1,0,sl,1,-265*sl,0)
        pen=TTGlyphPen(None);p.draw(Cu2QuPen(pen,max_err=.25,all_quadratic=True));tt=pen.glyph()
        repair_quantized_g1(tt,maximum_shift=g1_shift,maximum_control_shift=g1_control_shift)
        remove_zero_length_segments(tt)
        g=font[n];g.clearContours();tt.drawPoints(g.getPointPen(),None)
        if width is not None:g.width=round(width)
        changed[n]=reason;direct.add(n)
    def alias(chars,p,width,reason,fillet=4):
        for c in chars:put(c,p,width,reason,fillet)
    def s(*commands,w=None):return stroke(list(commands),w or t)
    def cap_poly(points,w=t):return line(points,w)
    def n_arch(w=620,h=530,desc=0):
        xl=46+t/2;xr=w-46-t/2;mid=w/2;peak=h-t/2;join=h*.51
        return s(('moveTo',(xl,t/2)),('lineTo',(xl,join)),
                 ('cubicTo',(xl,join+(peak-join)*.615,xl+(mid-xl)*.399,peak,mid,peak)),
                 ('cubicTo',(xr-(xr-mid)*.399,peak,xr,join+(peak-join)*.615,xr,join)),
                 ('lineTo',(xr,desc+t/2)))
    def r_body(h=740,w=620,bar_y=360):
        xl=46+t/2;xr=w-46-t/2;top=h-t/2;r=(top-bar_y)/2;cy=(top+bar_y)/2;cx=w*.468
        bowl=combine(line([(xl,top),(cx,top)],t),arc(cx,cy,r,r,90,-90,t),line([(cx,bar_y),(xl,bar_y)],t))
        return combine(line([(xl,t/2),(xl,top)],t),bowl,line([(w*.435,bar_y),(xr,t/2)],t))

    # Rebuild intersections with the same stem weight and small fairings.
    # The previous large fillets visibly filled the acute interior spaces.
    xa=46+t/2;ra=630-t/2;top=740-t/2;bottom=t/2
    ay=260;fraction=(ay-bottom)/(top-bottom)
    axl=xa+(338-xa)*fraction;axr=ra-(ra-338)*fraction
    A=combine(line([(xa,bottom),(338,top),(ra,bottom)],t),line([(axl,ay),(axr,ay)],t))
    alias('AΑА',A,676,'Deeper A counter and crossbar corners; round terminals')
    kr=638-t/2;ky=300+(top-300)*(321-xa)/(kr-xa)
    K=combine(line([(xa,bottom),(xa,top)],t),line([(kr,top),(xa,300)],t),line([(321,ky),(kr,bottom)],t))
    alias('KΚК',K,684,'Deeper K intersections with a continuous diagonal')
    M=line([(xa,bottom),(xa,top),(384,330),(722-t/2,top),(722-t/2,bottom)],t)
    alias('MΜМ',M,768,'Deeper M inner corners; retained geometric diagonal structure')
    N=line([(xa,bottom),(xa,top),(640-t/2,bottom),(640-t/2,top)],t)
    alias('NΝ',N,686,'Deeper N diagonal-to-stem intersections')
    put(0x418,N.transform(-1,0,0,1,686,0),686,'Cyrillic I shares the deeper N-type diagonal junctions')
    Z=line([(xa,top),(614-t/2,top),(xa,bottom),(614-t/2,bottom)],t)
    alias('ZΖ',Z,660,'Deeper Z reversals with small smooth fairings')
    for chars,w,h,kind in [('XΧХ',684,740,'x'),('YΥ',660,740,'y'),('V',660,740,'v'),('W',900,740,'w'),('xх',600,530,'x'),('v',600,530,'v'),('w',840,530,'w'),('z',600,530,'z')]:
        left=46+t/2;right=w-46-t/2;hi=h-t/2;lo=t/2
        if kind=='x':p=combine(line([(left,lo),(right,hi)],t),line([(left,hi),(right,lo)],t))
        elif kind=='y':p=combine(line([(left,hi),(w/2,h*.46),(right,hi)],t),line([(w/2,lo),(w/2,h*.46)],t))
        elif kind=='v':p=line([(left,hi),(w/2,lo),(right,hi)],t)
        elif kind=='w':p=line([(left,hi),(w*.29,lo),(w/2,h*.64),(w*.71,lo),(right,hi)],t)
        else:p=line([(left,hi),(right,hi),(left,lo),(right,lo)],t)
        alias(chars,p,w,'Related diagonal junctions: deeper inner cuts, rounded outer tips')
    kxr=550-t/2;khi=500-t/2;kjoin=240+(khi-240)*(290-xa)/(kxr-xa)
    kp=combine(line([(xa,t/2),(xa,712-t/2)],t),line([(kxr,khi),(xa,240)],t),line([(290,kjoin),(kxr,t/2)],t))
    put('k',kp,596,'Deeper lowercase k branch join, without cap bumps')
    kcy=240+(530-t/2-240)*(290-xa)/(kxr-xa)
    kc=combine(line([(xa,t/2),(xa,530-t/2)],t),line([(kxr,530-t/2),(xa,240)],t),line([(290,kcy),(kxr,t/2)],t))
    put(0x43A,kc,596,'Cyrillic ka follows the clean, deeper k junction')

    # Circular lowercase bowls and shoulders without the upper stem stub.
    a=combine(ring(310,265,265,265,t),line([(575-t/2,265),(575-t/2,t/2)],t))
    alias('aа',a,621,'Remove upper a stem stub; deepen lower bowl/stem cut')
    gr=530-t/2;g=combine(ring(310,265,265,265,t),
         s(('moveTo',(575-t/2,265)),('lineTo',(575-t/2,-20)),('cubicTo',(575-t/2,-265,190,-295,90,-155))))
    alias('gɡ',g,621,'Remove g upper stem stub; smooth continuous descender return')
    r=s(('moveTo',(xa,t/2)),('lineTo',(xa,282)),('cubicTo',(xa,482,250,535,410,457)))
    put('r',r,480,'Remove top-left r stub and retain its rounded shoulder')
    ae=combine(a.transform(.82,0,0,1,0,0),get('e').transform(.90,0,0,1,445,0))
    put(0xE6,ae,1048,'Propagate the no-stub a body into ae')

    # Capital circular forms share a true 740-unit diameter.
    radius=(740-t)/2
    O=ring(416,370,370,370,t)
    C=arc(416,370,radius,radius,42,318,t)
    G=combine(arc(416,370,radius,radius,42,360,t),line([(416,370),(416+radius,370)],t))
    alias('OΟО',O,832,'True circular capital O bowl',0)
    alias('CС',C,760,'True circular capital C arc',0)
    put('G',G,832,'Circular capital G with a clean crossbar junction')
    put(0xD8,combine(O,line([(122,76),(710,664)],t*.82)),832,'Circular O with proportional slash')
    put(0x19F,combine(O,line([(416-radius,370),(416+radius,370)],t*.88)),832,'Circular barred O; crossbar terminals remain inside the circular outline at every weight')
    put(0x186,C.transform(-1,0,0,1,760,0),760,'Circular reversed C',0)
    # Capital schwa: the original e skeleton, now circular.
    ep=combine(arc(416,370,radius,radius,0,310,t),line([(416-radius,370),(416+radius,370)],t))
    put(0x18F,ep.transform(-1,0,0,-1,832,740),832,'Circular capital schwa')
    # Thorn uses an actual semicircle instead of a flattened elliptical bowl.
    cy=370;rth=245
    thorn=combine(line([(xa,bottom),(xa,top)],t),arc(xa,cy,rth,rth,-90,90,t))
    put(0xDE,thorn,500,'Thorn bowl is a uniform-width semicircle')

    # Circular J/j/l returns, with actual semicircular line ends.
    jr=(590-92-t)/2;jcx=295;jcy=jr+t/2
    J=combine(arc(jcx,jcy,jr,jr,180,360,t),line([(jcx+jr,jcy),(jcx+jr,top)],t))
    alias('JЈ',J,590,'Capital J lower return is a semicircle')
    jrad=130;jx=260;jcy=-50
    jd=combine(line([(jx,530-t/2),(jx,jcy)],t),arc(jx-jrad,jcy,jrad,jrad,0,-120,t))
    put(0x237,jd,390,'Dotless j with a shorter circular lower arc')
    oldj=baseline[oldmap[ord('j')]]
    dotparts=[]
    for co in oldj.contours:
        if min(pt.y for pt in co.points)>540:
            q=Glyph('dot');q.appendContour(copy.deepcopy(co));dp=geometry(q).transform(1,0,-sl,1,265*sl,0)
            bb=dp.bounds;dotparts.append(dp.transform(1,0,0,1,jx-(bb[0]+bb[2])/2,0))
    alias('jј',combine(jd,*dotparts),390,'j circular lower return; original dot centered on the new stem')
    lr=100;lx=125;lcy=t/2+lr
    lp=combine(line([(lx,712-t/2),(lx,lcy)],t),arc(lx+lr,lcy,lr,lr,180,270,t))
    put('l',lp,310,'l quarter-circle foot and semicircular terminals',0)
    put(0x142,combine(lp,line([(52,310),(250,420)],t*.85)),310,'Quarter-circle l foot propagated to stroked l')
    # Ligature IJ: a descending semicircle places J below the I.
    ijJ=combine(line([(610,top),(610,20)],t),arc(380,20,230,230,0,-180,t))
    put(0x132,combine(get('I'),ijJ),700,'Capital IJ: J return extends beneath I')
    put(0x133,combine(get('i'),get('j').transform(1,0,0,1,130,0)),520,'Lowercase ij tightened')
    put(0x14A,n_arch(686,740,-205),686,'Capital eng uses n-like shoulder and circular return')
    put(0x14B,n_arch(620,530,-205),620,'Lowercase eng no upper stub; circular descending return')
    # Replace the straight descending eng end with a circular terminal arc.
    for cp,w,h in [(0x14A,686,740),(0x14B,620,530)]:
        xl=46+t/2;xr=w-46-t/2;mid=w/2;peak=h-t/2;join=h*.51;rr=120
        en=combine(s(('moveTo',(xl,t/2)),('lineTo',(xl,join)),('cubicTo',(xl,join+(peak-join)*.615,xl+(mid-xl)*.399,peak,mid,peak)),('cubicTo',(xr-(xr-mid)*.399,peak,xr,join+(peak-join)*.615,xr,join)),('lineTo',(xr,-25))),arc(xr-rr,-25,rr,rr,0,-135,t))
        put(cp,en,w,'Eng shoulder without stub, circular descending hook')
    # OE has a truly semicircular left side and keeps the E proportions.
    leftOE=combine(arc(416,370,radius,radius,90,270,t),line([(416,740-t/2),(610,740-t/2)],t),line([(416,t/2),(610,t/2)],t))
    put(0x152,combine(leftOE,get('E').transform(1,0,0,1,515,0)),1150,'OE left side follows a semicircle')
    R=r_body();put('R',R,620,'Narrower R with a round upper bowl and deeper leg join')
    long_s=combine(line([(150,t/2),(150,560)],t),arc(280,560,130,130,180,45,t))
    put(0x17F,long_s,430,'Long s hook follows a circle')
    # Barred b variants have a higher, weight-consistent crossing stroke.
    b=get('b')
    for cp,y in [(0x180,640),(0x182,740-t/2),(0x183,712-t/2)]:
        base=b if cp!=0x182 else combine(b,line([(xa,600),(xa,740-t/2)],t))
        bx=46+t*.2 if cp==0x180 else xa;bw=t*.92 if cp==0x180 else t
        put(cp,combine(base,line([(bx,y),(350,y)],bw)),font[name(cp)].width,'Higher/thicker crossed-b bar')
    # Florin: circular thinner descending return and deeper bar intersections.
    fw=t*.83;fx=205;fr=105
    florin=combine(line([(fx,-45),(fx,570)],t),arc(fx+fr,570,fr,fr,180,45,t),line([(65,415),(390,415)],t),arc(fx-fr,-45,fr,fr,0,-130,fw))
    put(0x192,florin,480,'Florin circular thinner lower hook and clean crossbar')
    put(0x191,florin,480,'Capital florin circular thinner lower hook and clean crossbar')
    # Gamma's bottom loop is circular, visibly open even at ExtraBold.
    loop_r=170;cy=170
    gamma=combine(line([(100,740-t/2),(350,320),(600,740-t/2)],t),ring(350,cy,loop_r,loop_r,t*.78))
    put(0x194,gamma,700,'Capital gamma circular lower loop')
    barred_lambda=combine(get(0x3BB,source=baseline),line([(260,300),(440,430)],t*.8))
    # A crossed lambda has no counter. A narrow triangular pocket between
    # the crossing bar and the fork becomes unstable after TTF quantization;
    # include that pocket in the joining stroke rather than leave a pinhole.
    counterless_lambda=pathops.Path()
    for co in barred_lambda.contours:
        if co.clockwise:co.draw(counterless_lambda.getPen())
    put(0x19B,counterless_lambda,620,'Lambda stroke rebuilt longer/thicker from an unbarred lambda body; counterless junction')
    # Ezh top reversal keeps the deep diagonal turn, with a circular lower bowl.
    eh=combine(line([(80,740-t/2),(590,740-t/2),(300,470)],t),arc(335,250,250-t/2,250-t/2,95,-125,t))
    put(0x1B7,eh,670,'Capital ezh deeper upper reversal and round lower curve')
    put(0x1B8,eh.transform(-1,0,0,1,670,0),670,'Reversed capital ezh follows the deeper junction')

    # Cyrillic-specific body corrections.
    nh=combine(line([(xa,bottom),(xa,top)],t),line([(546,bottom),(546,top)],t),line([(xa,370),(546,370)],t),ring(771,265,265,265,t))
    put(0x40A,nh,1080,'Nje legs aligned on baseline, straight middle crossbar')
    darch=combine(n_arch(700,740,-155),line([(46+t/2,t/2),(46+t/2,-155+t/2)],t))
    put(0x414,combine(darch,line([(46+t/2,t/2),(654-t/2,t/2)],t)),700,'De capital uses signature n-like shoulder')
    el=s(('moveTo',(46+t/2,t/2)),('lineTo',(250,580)),('cubicTo',(292,740,368,740,410,580)),('lineTo',(614-t/2,t/2)))
    put(0x41B,el,660,'El peak gently rounded into the family style',0)
    h=combine(line([(xa,bottom),(xa,top)],t),line([(638-t/2,bottom),(638-t/2,top)],t),line([(xa,370),(638-t/2,370)],t))
    put(0x41D,h,684,'En straight horizontal crossbar')
    put(0x42F,R.transform(-1,0,0,1,620,0),620,'Ya redesigned as a consistent-weight semicircular bowl and diagonal')
    put(0x44F,r_body(530,570,220).transform(-1,0,0,1,570,0),570,'Small ya follows consistent-weight semicircular bowl and diagonal')
    # A smooth left stem joins two round, differently-sized bowls. Both
    # counters remain substantial; the upper ring has optical stroke relief.
    ve_outer=combine(ellipse(256,502,210,210),ellipse(281,235,235,235),line([(46+t/2,235),(46+t/2,502)],t))
    ve=pathops.op(ve_outer,combine(ellipse(256,502,210-t,210-t),ellipse(281,235,235-t,235-t)),pathops.PathOp.DIFFERENCE,clockwise=True)
    put(0x432,ve,562,'Cyrillic ve redrawn with round open counters and a smooth shared stem')
    em=line([(xa,t/2),(xa,530-t/2),(341,160),(636-t/2,530-t/2),(636-t/2,t/2)],t)
    put(0x43C,em,682,'Cyrillic em has a clear M structure and deeper rounded junctions')

    # Non-NFD letter variants and digraphs need explicit propagation too.
    put(0x250,a.transform(-1,0,0,-1,621,530),621,'Turned a follows the no-stub circular body')
    put(0x2C6F,A.transform(-1,0,0,-1,676,740),676,'Turned A follows the deeper A junctions')
    put(0x1E4,combine(G,line([(416,280),(808,280)],t*.76)),878,'Barred G follows the circular capital body')
    put(0x1E5,combine(g,line([(345,-5),(620,-5)],t*.76)),685,'Barred g follows the body without the upper stub')
    put(0x248,combine(J,line([(100,440),(jcx+jr+40,440)],t*.76)),590,'Barred J retains the semicircular lower return')
    put(0x249,combine(get('j'),line([(125,380),(345,380)],t*.76)),390,'Barred j retains the circular lower return')
    if 'uni0249.dotless' in font:
        put('uni0249.dotless',combine(jd,line([(125,380),(345,380)],t*.76)),390,'Dotless barred j retains the circular lower return')
    put(0x24D,combine(r,line([(40,315),(320,315)],t*.76)),480,'Stroked r follows the shoulder without a stub')
    put(0x140,combine(lp,ellipse(340,360,t*.46,t*.46)),440,'l with middle dot follows the quarter-circle foot')
    belt=combine(arc(125,360,75,75,90,270,t*.65),line([(125,285),(260,220)],t*.65))
    put(0x26C,combine(lp,belt),355,'Belted l retains the belt and gains a circular foot')
    rtail=combine(r,line([(xa,180),(xa,-90)],t),arc(xa+105,-90,105,105,180,315,t))
    put(0x27D,rtail,480,'r with tail: no top stub and a circular descending return')
    for cp,left,right,gap in [(0x1C7,'L','J',-50),(0x1C8,'L','j',-50),(0x1C9,'l','j',-70),(0x1CA,'N','J',-50),(0x1CB,'N','j',-50),(0x1CC,'n','j',-50)]:
        dx=font[name(left)].width+gap
        put(cp,combine(get(left),get(right).transform(1,0,0,1,dx,0)),dx+font[name(right)].width,'Digraph propagates revised '+left+'/'+right+' bodies',0)

    # Compatibility letters inherit the revised skeleton at their existing
    # smaller scale and position. Preserve enclosure contours verbatim rather
    # than refitting or re-quantizing their already-approved circles.
    for cp,base,enclosed in [(0x2B7,'w',False),(0x1D43,'a',False),(0x1D4D,'g',False),(0x24B6,'A',True),(0x24D0,'a',True)]:
        old=baseline[oldmap[cp]];old_shape=get(cp,source=baseline)
        enclosure=[];body=Glyph('compatibility-body')
        old_height=old_shape.bounds[3]-old_shape.bounds[1]
        for contour in old.contours:
            q=Glyph('part');q.appendContour(copy.deepcopy(contour))
            part=geometry(q).transform(1,0,-sl,1,265*sl,0)
            if enclosed and part.bounds[3]-part.bounds[1]>.8*old_height:
                enclosure.append(copy.deepcopy(contour))
            else:body.appendContour(copy.deepcopy(contour))
        bounds=geometry(body).transform(1,0,-sl,1,265*sl,0).bounds
        original=get(base,source=baseline).bounds
        scale=(bounds[3]-bounds[1])/(original[3]-original[1])
        dx=(bounds[0]+bounds[2]-scale*(original[0]+original[2]))/2
        dy=bounds[1]-scale*original[1]
        put(cp,get(base).transform(scale,0,0,scale,dx,dy),old.width,'Compatibility '+base+' inherits the revised body at its existing scale and position',0,g1_shift=.4,g1_control_shift=.4)
        for contour in enclosure:font[name(cp)].appendContour(contour)

    # Glyphs which were exact aliases of a revised body remain aliases. This
    # covers script counterparts and unencoded forms without guessing from
    # similar-looking names or bounds.
    def fingerprint(g):return (g.width,json.dumps(recording(g),sort_keys=True,separators=(',',':')))
    originals={fingerprint(baseline[n]):n for n in sorted(direct) if n in baseline}
    for old in baseline:
        if old.name in changed:continue
        base_name=originals.get(fingerprint(old))
        if base_name:
            dest=font[old.name];dest.clearContours()
            for co in font[base_name].contours:dest.appendContour(copy.deepcopy(co))
            dest.width=font[base_name].width
            changed[old.name]='Exact prior body alias of '+base_name+' retained after revision'
            direct.add(old.name)

    # NFD precompositions retain their existing detached mark contours.
    # Connected tails/horns are explicitly handed to the marks pass.
    for g in baseline:
        if g.name in direct or not g.unicodes:continue
        cp=g.unicodes[0];nfd=ud.normalize('NFD',chr(cp))
        if len(nfd)<2 or not all(ud.category(c).startswith('M') for c in nfd[1:]):continue
        bn=oldmap.get(ord(nfd[0]))
        if bn not in changed:continue
        if any(ord(c) in {0x327,0x328,0x31B} for c in nfd[1:]):connected.append(g.name);continue
        indices,detail=preserved_contours(baseline,g,oldmap)
        if detail.get('wholeGlyph'):
            manual.append({'glyph':g.name,'base':bn,'reason':detail.get('reason')});continue
        effective_base=detail.get('base',bn)
        if effective_base not in changed:effective_base=bn
        result=font[g.name];newbase=font[effective_base];delta=newbase.width-baseline[effective_base].width
        result.clearContours()
        for co in newbase.contours:result.appendContour(copy.deepcopy(co))
        for i in indices:result.appendContour(shift_contour(g.contours[i],delta/2))
        result.width=g.width+delta
        changed[g.name]='Derived body '+effective_base+'; detached accents preserved and recentered'

    # Non-decomposing R variants retain their own hooks/diagonals while their
    # body is narrowed proportionally. NFC R variants were handled above.
    factor=620/baseline[oldmap[ord('R')]].width
    for g in baseline:
        if g.name in changed or not g.unicodes:continue
        un=ud.name(chr(g.unicodes[0]),'')
        if 'LATIN CAPITAL LETTER R ' in un:
            put(g.name,get(g.name,source=baseline).transform(factor,0,0,1,0,0),g.width*factor,'Narrow capital R variant; preserve its distinguishing appendage',0)
    # Dotless j alternates should share the new circular return exactly.
    for n in list(font.keys()):
        if n.endswith('.dotless') and (n.startswith('uni0237') or n.startswith('uni01F0')):
            put(n,jd,font[n].width,'Dotless j alternate uses circular return')
    return {'coveredRequestIds':COVERED,'changedGlyphs':sorted(changed),'reasons':changed,
            'deferredConnectedDiacritics':sorted(connected),'manualCompositionReview':manual,
            'reviewedRetainedVariants':['U+029D and uni029D.dotless: distinguishing crossed-tail loop already circular','U+A7B2: distinguishing crossed-tail loop already circular','U+00F8: lowercase o bowl already circular within rounding tolerance'],
            'construction':'Nambli primitives; circular arcs and small4-unit junction fairings; no Comfortaa outlines copied'}
