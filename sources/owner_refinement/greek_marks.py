# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Owner's 1.005 Greek and mark revisions, applied to an in-memory UFO.

Only this module's requested glyphs and their actual canonical derivatives
are written. All bodies are read from the current font, after letter_bodies.
No outlines from Comfortaa are used. Coordinates below are upright; italic
masters are unsheared for construction and sheared once on output.
"""
from __future__ import annotations

import copy
import math
import re
import unicodedata as ud

import pathops
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPointPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from primitives import ellipse, line, path, ring, stroke
from outline_polish import polish
from smooth_contours import repair_quantized_g1, ContourPen, _polyline
from finalize_visual_outlines import remove_zero_length_segments, finalize_glyph, _crossings

STEMS = {300: 80, 400: 100, 500: 114, 600: 123, 700: 132, 800: 146}
COVERED = ['R003','R005','R006','R007','R009','R023','R029','R031',
           'R038','R039','R040','R041','R043','R047','R048','R051',
           'R052','R053','R058','R060','R061','R062','R064','R065','R066']


class CubicPen(BasePen):
    def __init__(self, out):
        super().__init__(None); self.out = out
    def _moveTo(self,p): self.out.moveTo(p)
    def _lineTo(self,p): self.out.lineTo(p)
    def _curveToOne(self,a,b,c): self.out.curveTo(a,b,c)
    def _qCurveToOne(self,a,b):
        p=self._getCurrentPoint()
        self.out.curveTo(tuple(x+(y-x)*2/3 for x,y in zip(p,a)),
                         tuple(x+(y-x)*2/3 for x,y in zip(b,a)), b)
    def _closePath(self): self.out.closePath()
    def _endPath(self): self.out.endPath()


def _union(*items):
    out=pathops.Path()
    for p in items:
        out=pathops.op(out,p,pathops.PathOp.UNION,clockwise=True)
    return out


def _arc(cx,cy,r,start,end,width):
    """Round-ended constant-width circular arc, not an elliptical curl."""
    steps=max(1,math.ceil(abs(end-start)/90))
    a=math.radians(start); delta=math.radians(end-start)/steps
    ops=[('moveTo',(cx+r*math.cos(a),cy+r*math.sin(a)))]
    for _ in range(steps):
        b=a+delta; k=4/3*math.tan(delta/4)
        ops.append(('cubicTo',(cx+r*(math.cos(a)-k*math.sin(a)),
                               cy+r*(math.sin(a)+k*math.cos(a)),
                               cx+r*(math.cos(b)+k*math.sin(b)),
                               cy+r*(math.sin(b)-k*math.cos(b)),
                               cx+r*math.cos(b),cy+r*math.sin(b))))
        a=b
    return stroke(ops,width)


def _bounds(p):
    b=BoundsPen(None);p.draw(b)
    return b.bounds or (0,0,0,0)


def _rect(x0,y0,x1,y1):
    return path([('moveTo',(x0,y0)),('lineTo',(x1,y0)),('lineTo',(x1,y1)),
                 ('lineTo',(x0,y1)),('close',())])


def _record(g):
    p=RecordingPointPen();g.drawPoints(p)
    return (g.width, tuple(g.unicodes), p.value)


class Editor:
    def __init__(self,font,baseline):
        self.font=font; self.baseline=baseline
        self.t=STEMS[font.info.openTypeOS2WeightClass]
        self.sl=math.tan(math.radians(-(font.info.italicAngle or 0)))
        self.cmap={cp:g.name for g in font for cp in g.unicodes}
        self.oldmap={cp:g.name for g in baseline for cp in g.unicodes}
        self.evidence=[]
        self.structural_repairs=[]
        self.anchor_updates={}
        self.baseanchors=self._read_anchors(baseline.features.text,'base')
        self.markanchors=self._read_anchors(baseline.features.text,'mark')

    @staticmethod
    def _read_anchors(text,kind):
        values={}
        rx=r'pos '+kind+r'\s+(\S+)\s+<anchor\s+(-?\d+)\s+(-?\d+)>\s+mark\s+@(\w+);'
        for n,x,y,cl in re.findall(rx,text): values[(n,cl)]=(int(x),int(y))
        return values

    def name(self,key,old=False):
        if isinstance(key,int):return (self.oldmap if old else self.cmap).get(key,f'uni{key:04X}')
        return key

    def p(self,key,old=False):
        f=self.baseline if old else self.font
        n=self.name(key,old);out=pathops.Path();f[n].draw(CubicPen(out.getPen()))
        return out.transform(1,0,-self.sl,1,265*self.sl,0) if self.sl else out

    def set(self,key,p,reason,width=None,polish_join=False):
        n=self.name(key)
        new=n not in self.font
        g=self.font.newGlyph(n) if new else self.font[n]
        previous=None if new else _record(g)
        if isinstance(key,int):
            g.unicodes=[key];self.cmap[key]=n
        p=pathops.simplify(p,clockwise=True)
        if polish_join:
            p,_=polish(p,distance=min(7,self.t*.065),minimum_angle=18)
        if self.sl:p=p.transform(1,0,self.sl,1,-265*self.sl,0)
        pen=TTGlyphPen(None);p.draw(Cu2QuPen(pen,max_err=.20,all_quadratic=True));native=pen.glyph()
        for i,xy in enumerate(native.coordinates):native.coordinates[i]=(round(xy[0]),round(xy[1]))
        repair_quantized_g1(native,maximum_shift=2.)
        remove_zero_length_segments(native)
        # Recomposition may expose sub-unit integer-quantization loops at an
        # existing join. Check every newly constructed outline, and repair
        # only if the actual delivered outline contains a crossing. Do not
        # round all their original body corners for a detached mark change.
        check=ContourPen();native.draw(check,None)
        if _crossings(check.contours,.1):
            class NativeDrawable:
                def draw(self,pen):native.draw(pen,None)
            fixed,report=finalize_glyph(NativeDrawable(),maximum_deviation=2.,minimum_angle=181.)
            verification=ContourPen();fixed.draw(verification,None)
            fine={str(tol):len(_crossings(verification.contours,tol)) for tol in (.25,.1,.05,.01)}
            if any(fine.values()) or report.get('boundaryMovement',float('inf'))>2.:
                raise ValueError(f'Bounded micro-loop repair failed for {n}')
            native=fixed
            self.structural_repairs.append({'glyph':n,'maximumBoundaryMovement':report['boundaryMovement'],
                                            'crossingsAfter':fine})
        g.clearContours();g.clearComponents();native.drawPoints(g.getPointPen(),None)
        if width is not None:g.width=round(width)
        if new and width is None:g.width=620
        if previous!=_record(g):self.evidence.append({'glyph':n,'codepoints':[f'U+{c:04X}' for c in g.unicodes],'reason':reason})
        return n

    def center(self,p):
        """Center above upper ink, so a hooked iota is not advance-centered."""
        b=_bounds(p)
        band=pathops.op(p,_rect(b[0]-5,b[3]-max(35,self.t*.9),b[2]+5,b[3]-self.t*.15),pathops.PathOp.INTERSECTION)
        bb=_bounds(band) if len(band) else b
        return (bb[0]+bb[2])/2

    def anchor(self,name,cl,x,y):
        self.anchor_updates[(name,cl)]=(round(x+self.sl*(y-265)),round(y))

    def old_anchor(self,name,cl):
        a=self.baseanchors.get((name,cl))
        if a:return a[0]-self.sl*(a[1]-265),a[1]
        b=_bounds(self.p(name,old=True))
        return ((b[0]+b[2])/2,b[3]+28) if cl=='TOP' else ((b[0]+b[2])/2,0)

    def ogonek_root(self,p):
        """Attach at the actual lower-right contour tangent, not bbox bottom.

        The 120-degree circular mark starts down-left. Its cap is embedded
        within the body by half the mark width, so it cannot form a side bump.
        """
        b=_bounds(p);cx=(b[0]+b[2])/2;target=complex(-math.sqrt(3)/2,-.5)
        pen=ContourPen();p.draw(pen);choices=[]
        for contour in pen.contours:
            pts=_polyline(contour,.15,3)[0]
            for a,z in zip(pts,pts[1:]):
                d=z-a
                if abs(d)<.01:continue
                d/=abs(d)
                if d.real>0:d=-d
                mid=(a+z)/2
                if mid.real<cx or mid.imag>b[1]+max(170,self.t*1.5):continue
                angular=abs(d-target)
                score=angular*20+(b[2]-mid.real)/max(1,b[2]-b[0])*.5+(mid.imag-b[1])/max(1,b[3]-b[1])*.6
                choices.append((score,mid,d))
        if not choices:return b[2]-self.t*.7,b[1]+self.t*.15
        _,point,d=min(choices,key=lambda v:v[0])
        # The normal pointing up-left lies inside a lower-right outer boundary.
        normal=complex(d.imag,-d.real)
        point+=normal*(self.t*.70/2)
        return point.real,point.imag


def _extend_n(e):
    # Keep the n shoulder. Replace the right terminal below the straight part
    # rather than moving a subset of cubic controls (which creates a facet).
    p=e.p('n');b=_bounds(p);center=(b[0]+b[2])/2
    p=pathops.op(p,_rect(center,-500,b[2]+100,180),pathops.PathOp.DIFFERENCE)
    right=e.font['n'].width-46-e.t/2
    p=_union(p,line([(right,270),(right,-200+e.t/2)],e.t))
    e.set(0x3b7,p,'Greek eta uses the original Nambli n shoulder with a smooth extended right descender',e.font['n'].width,True)


def _greek(e):
    t=e.t
    _extend_n(e)
    # Read the revised Cyrillic body produced by the preceding module.
    beta=e.p(0x432);b=_bounds(beta);x=b[0]+t/2
    beta=_union(beta,line([(x,360),(x,-200+t/2)],t))
    e.set(0x3b2,beta,'Greek beta adopts revised Cyrillic ve bowls with a Greek descending left stem',e.font[e.name(0x432)].width,True)
    # Omega: the same broad, round n shoulder, then circular lower returns.
    cx=370.;r=(740-t)/2;cy=370.
    bowl=_arc(cx,cy,r,228,-48,t)
    # Curved legs reach the baseline tangentially; feet have true round caps.
    lp=(cx+r*math.cos(math.radians(228)),cy+r*math.sin(math.radians(228)))
    rp=(cx+r*math.cos(math.radians(-48)),cy+r*math.sin(math.radians(-48)))
    d=43
    left=stroke([('moveTo',lp),('cubicTo',(lp[0]+d*.743,lp[1]-d*.669,215,t/2,245,t/2))],t)
    right=stroke([('moveTo',rp),('cubicTo',(rp[0]-d*.743,rp[1]-d*.669,525,t/2,495,t/2))],t)
    omega=_union(bowl,left,right,line([(70,t/2),(245,t/2)],t),line([(495,t/2),(670,t/2)],t))
    e.set(0x3a9,omega,'Capital omega rebuilt from circular shoulders and smooth circular returns with rounded feet',740,True)
    rr=155.;base=t/2;yc=base+rr
    a=_union(line([(75,530-t/2),(75,yc)],t),_arc(230,yc,rr,180,360,t),line([(385,yc),(385,350)],t))
    b=_union(line([(385,350),(385,yc)],t),_arc(540,yc,rr,180,360,t),line([(695,yc),(695,530-t/2)],t))
    e.set(0x3c9,_union(a,b),'Lowercase omega has two genuinely circular lower cups and one shared middle stem',770,True)
    for cp,greek in ((0xa7b6,0x3a9),(0xa7b7,0x3c9)):
        if e.name(cp) in e.font:
            e.set(cp,e.p(greek),'Latin omega follows the revised corresponding omega body',e.font[e.name(greek)].width)
    # Pi retains a horizontal overhang at both sides, explicitly including right.
    x=46+t/2;r=574-t/2;top=530-t/2
    pi=_union(line([(x-30,top),(r+50,top)],t),line([(x+20,top),(x+20,t/2)],t),
              stroke([('moveTo',(r-20,top)),('lineTo',(r-20,150)),('cubicTo',(r-20,80,r+10,t/2,r+50,t/2))],t))
    e.set(0x3c0,pi,'Greek pi restores a visible right-hand top overhang',680,True)
    # Xi includes the horizontal top ledge, not an unmarked epsilon-like curl.
    xi=stroke([('moveTo',(90,700)),('lineTo',(445,700)),
               ('cubicTo',(300,700,110,645,110,555)),
               ('cubicTo',(110,475,205,440,355,440)),
               ('cubicTo',(190,440,95,355,110,255)),
               ('cubicTo',(135,145,390,165,450,70)),
               ('cubicTo',(510,-25,440,-150,335,-150))],t)
    e.set(0x3be,xi,'Greek xi restores its distinct horizontal top stroke with round transitions',570,True)
    # The lower branch begins on the upper centerline, never on a nearby cap.
    kx=46+t/2; kr=574-t/2; ky=530-t/2; kj=230; bx=300
    by=kj+(ky-kj)*(bx-(kx+20))/(kr-(kx+20))
    kappa=_union(line([(kx,t/2),(kx,ky)],t),line([(kx+20,kj),(kr,ky)],t*.94),
                 line([(bx,by),(kr,t/2)],t*.94))
    e.set(0x3ba,kappa,'Greek kappa lower branch starts exactly on upper diagonal, with a deeper clean crotch',620,True)
    for cp,h,w in ((0x3cf,740,660),(0x3d7,530,620)):
        x=46+t/2;top=h-t/2;right=w-80-t/2;j=h*.48
        stem=line([(x,t/2),(x,top)],t)
        upper=line([(x+20,j),(right,top)],t*.94)
        bx=x+170;by=j+(top-j)*(bx-(x+20))/(right-(x+20))
        lower=stroke([('moveTo',(bx,by)),('lineTo',(right-35,65)),
                      ('cubicTo',(right+35,-50,right-55,-180,right-175,-180))],t*.94)
        e.set(cp,_union(stem,upper,lower),'New Greek Kai: own Nambli k structure with circular descending return; Unicode 03CF/03D7',w,True)


def _marks(e):
    t=e.t
    # Lower cedilla loop is a circular arc; the small upper connector remains
    # legible as a cedilla rather than converting every language to comma-below.
    cw=t*.76;cr=max(65,cw*.95)
    cedilla=_union(line([(0,12),(-28,-42),(14,-42)],cw),_arc(14,-42-cr,cr,90,-135,cw))
    e.set(0x327,cedilla,'Cedilla gains a circular lower loop and proportional stroke',0,True)
    ow=t*.70;orr=max(85,t*.86);a=math.radians(120)
    ogonek=_arc(-orr*math.cos(a),-orr*math.sin(a),orr,120,330,ow)
    e.set(0x328,ogonek,'Ogonek rebuilt as a substantial circular crescent with a connected root',0)
    comma_w=t*.64;rr=max(63,t*.56)
    comma=_union(ellipse(11,-70,t*.39,t*.39),_arc(11-rr,-81,rr,0,-90,comma_w))
    e.set(0x326,comma,'Comma below is longer, thicker and follows a circular arc',0,True)
    # Genuine side-caron shape: short, round curl, not a full-width V or apostrophe.
    sw=t*.63;sr=max(63,t*.53)
    side=_arc(-sr,100,sr,-80,30,sw)
    e.set('uni030C.alt',side,'Side caron given a circular curl and readable weight',0)
    # Horn is shared with canonically composed Vietnamese forms.
    hw=t*.76;hr=max(80,t*.65)
    horn=_arc(0,hr,hr,-90,80,hw)
    e.set(0x31b,horn,'Horn rebuilt as a thicker circular curl',0)
    # Combining diaeresis itself retains its approved circles, centered on zero.
    dia=e.p(0x308);b=_bounds(dia);mid=(b[0]+b[2])/2
    if abs(mid)>.01:e.set(0x308,dia.transform(1,0,0,1,-mid,0),'Diaeresis pair centered on its attachment anchor',0)
    # Spacing forms use the exact new combining mark and current advance center.
    for cp,mark,y in ((0xb8,0x327,0),(0x2db,0x328,0)):
        if e.name(cp) in e.font:
            g=e.font[e.name(cp)];e.set(cp,e.p(mark).transform(1,0,0,1,g.width/2,y),'Spacing mark mirrors revised circular combining mark',g.width)


def _cap_hook(e,base):
    p=e.p(base);b=_bounds(p);x=b[0]+e.t/2;top=b[3]-e.t/2
    rr=max(68,e.t*.56)
    hook=_arc(x-rr,top-35,rr,0,150,e.t*.82)
    return _union(p,hook)


def _hooks(e):
    t=e.t
    for cp,base in ((0x181,'B'),(0x18a,'D')):
        e.set(cp,_cap_hook(e,base),'Attached upper hook made circular and thicker while retaining current base',e.font[base].width+70,True)
    for cp,base,height in ((0x187,'C',740),(0x188,'c',530)):
        b=_bounds(e.p(base));cx=(b[0]+b[2])/2;cy=height/2
        if base=='C':cx=416
        rr=(height-t)/2;ang=math.radians(70)
        end=(cx+rr*math.cos(ang),cy+rr*math.sin(ang))
        hr=max(70,t*.60)
        hp=(end[0]+hr*math.cos(ang),end[1]+hr*math.sin(ang))
        crescent=_arc(cx,cy,rr,70,318,t)
        hook=_arc(hp[0],hp[1],hr,250,500,t*.76)
        e.set(cp,_union(crescent,hook),'C hook is circular and tangent to the C crescent at its shared terminal',max(e.font[base].width,round(_bounds(hook)[2]+45)),True)
    # Corresponding hooked G forms retain their revised circular/no-nub bodies.
    rr=(740-t)/2;aa=math.radians(70);hr=max(70,t*.60)
    end=(416+rr*math.cos(aa),370+rr*math.sin(aa))
    hcenter=(end[0]+hr*math.cos(aa),end[1]+hr*math.sin(aa))
    ghook=_arc(hcenter[0],hcenter[1],hr,250,500,t*.76)
    gbody=_union(_arc(416,370,rr,70,360,t),line([(416,370),(416+rr,370)],t))
    e.set(0x193,_union(gbody,ghook),'Hooked capital G shares the circular G and a tangent circular upper hook',832,True)
    smallg=e.p('g');gb=_bounds(smallg);cx=(gb[0]+gb[2])/2;rr=(530-t)/2
    gp=(cx+rr*math.cos(math.radians(42)),265+rr*math.sin(math.radians(42)))
    e.set(0x260,_union(smallg,e.p(0x31b).transform(1,0,0,1,*gp)),
          'Hooked small g inherits the revised no-nub g and circular upper hook',max(e.font['g'].width,gp[0]+160),True)
    # N with left hook: no abnormally heavy blot at the descending return.
    n=e.p('N');b=_bounds(n);x=b[0]+t/2;rr=max(70,t*.60)
    desc=_union(line([(x,150),(x,-60)],t*.78),_arc(x-rr,-60,rr,0,-115,t*.78))
    e.set(0x19d,_union(n,desc),'N left hook reduced to a proportional circular descending return',e.font['N'].width+40,True)
    # Y hooks are slimmer than the body and grow from the upper terminal.
    for cp,base,top in ((0x1b3,'Y',740),(0x1b4,'y',530)):
        p=e.p(base);b=_bounds(p);rr=max(55,t*.46)
        hook=_arc(b[2]-t*.5-rr,top-t*.5,rr,0,150,t*.60)
        e.set(cp,_union(p,hook),'Y upper hook slimmed to a circular curl',e.font[base].width,True)


def _base_name(e,first,marks,dotless=False):
    cp=ord(first);n=e.name(cp)
    if first=='i' and (dotless or any(ud.combining(c)==230 for c in marks)):
        return 'idotless.alt' if 'idotless.alt' in e.font else e.name(0x131)
    if first=='j' and (dotless or any(ud.combining(c)==230 for c in marks)):return e.name(0x237)
    if first=='і' and (dotless or any(ud.combining(c)==230 for c in marks)) and 'uni0456.dotless' in e.font:return 'uni0456.dotless'
    return n


def _compose(e,cp,target=None,dotless=False):
    seq=ud.normalize('NFD',chr(cp));basechar=seq[0];marks=seq[1:]
    if len(seq)<2:return
    base=_base_name(e,basechar,marks,dotless)
    if base not in e.font:return
    p=e.p(base);b=_bounds(p)
    if 0x391<=ord(basechar)<=0x3a9 and marks=='\u0301':
        acute=e.p(0x301).transform(1,0,0,1,80,580)
        e.set(target or cp,_union(p.transform(1,0,0,1,180,0),acute),
              'Greek capital retains left-hand tonos and uses revised current base',e.font[base].width+180,True)
        composed=e.name(target or cp)
        e.anchor(composed,'TOP',e.center(p)+180,b[3]+28)
        e.anchor(base,'TOP',e.center(p),b[3]+28)
        return
    old_base=_base_name(e,basechar,marks,dotless)
    if old_base not in e.baseline:old_base=e.oldmap.get(ord(basechar),base)
    oldb=_bounds(e.p(old_base,old=True)) if old_base in e.baseline else b
    center=e.center(p);top= e.old_anchor(old_base,'TOP')[1]+b[3]-oldb[3]
    if basechar=='L' and '\u0301' in marks:center=b[0]+e.t*1.05
    if basechar=='l' and '\u0301' in marks:center=e.center(p)+e.t*.65
    parts=[p]; width=e.font[base].width
    top_level=top
    for markchar in marks:
        mark=ord(markchar);mn=e.name(mark)
        if mn not in e.font:continue
        mp=e.p(mn)
        if mark in (0x328,0x327,0x326):
            if mark==0x328:
                x,y=e.ogonek_root(p)
                e.anchor(base,'OGONEK',x,y)
            elif mark==0x327 and basechar in 'GKLNRgklnr':
                if basechar=='g':
                    # Latvian g uses a comma ABOVE, not a cedilla below.
                    x=center;y=b[3]+240
                    mp=e.p(0x326).transform(-1,0,0,-1,0,-230)
                else:x=(b[0]+b[2])/2;y=b[1];mp=e.p(0x326)
                e.anchor(base,'BOTTOM',x,y)
            else:
                x=(b[0]+b[2])/2;y=b[1]+(e.t*.12 if mark==0x327 else 0)
                e.anchor(base,'BOTTOM',x,y)
            parts.append(mp.transform(1,0,0,1,x,y))
        elif mark==0x31b:
            if basechar in 'Oo':
                r=(b[3]-b[1]-e.t)/2;cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2
                x=cx+r*math.cos(math.radians(42));y=cy+r*math.sin(math.radians(42))
            else:
                x=b[2]-e.t/2;y=b[3]-e.t*.55
            parts.append(mp.transform(1,0,0,1,x,y));e.anchor(base,'HORN',x,y)
            width=max(width,_bounds(parts[-1])[2]+45)
        elif ud.combining(markchar)==230:
            parts.append(mp.transform(1,0,0,1,center,top_level))
            ma=e.markanchors.get((mn,'TOP'),(0,170))
            top_level+=ma[1]
            # Greek double marks use the existing owner-approved vertical gap.
            if mark==0x308 and ord(basechar) in (0x3b9,0x3c5):top_level=top+170
            e.anchor(base,'TOP',center,top)
        else:
            ax,ay=e.old_anchor(old_base,'BOTTOM');ax=(b[0]+b[2])/2
            parts.append(mp.transform(1,0,0,1,ax,ay+b[1]-oldb[1]))
    target=target or cp
    e.set(target,_union(*parts),'Recomposed from current base with revised mark geometry/position; canonical decomposition '+seq,width,True)


def _recompose(e):
    targets=[]
    for cp in sorted(e.cmap):
        seq=ud.normalize('NFD',chr(cp))
        if len(seq)>1 and any(ord(m) in {0x308,0x327,0x326,0x328,0x31b} for m in seq[1:]):targets.append(cp)
        elif cp in {0x386,0x38c,0x38e,0x38f,0x3ae,0x3ce,0x139,0x13a}:targets.append(cp)
    for cp in targets:_compose(e,cp)
    for n in list(e.font.keys()):
        match=re.match(r'uni([0-9A-Fa-f]{4})\.dotless$',n)
        if match and int(match.group(1),16) in targets:
            _compose(e,int(match.group(1),16),target=n,dotless=True)
    for basechar,cp in (('L',0x13d),('l',0x13e),('d',0x10f),('t',0x165)):
        p=e.p(basechar);b=_bounds(p);mp=e.p('uni030C.alt')
        mb=_bounds(mp);upper=b[3]
        # Side-carons sit beside the upper stem, not over its ink.
        stem_center=e.center(p)
        x=stem_center+e.t*.75-mb[0]+(18 if basechar=='L' else 10)
        y=upper-mb[3]+e.t*.22
        # Respect the whole nearby outline, including t's right crossbar.
        # Comparing only the stem let the heavy side-caron merge with that bar.
        nearby=pathops.op(p,_rect(b[0]-100,y+mb[1]-24,b[2]+100,y+mb[3]+24),
                          pathops.PathOp.INTERSECTION)
        if len(nearby):x=max(x,_bounds(nearby)[2]+24-mb[0])
        e.set(cp,_union(p,mp.transform(1,0,0,1,x,y)),'Side caron replaced by circular, readable curl beside the upper stem',max(e.font[basechar].width,x+mb[2]+30))
        e.anchor(basechar,'NAMBLI_SIDECARON',x,y)
    # L/l acute were recomposed explicitly above; ʻn gets a thicker apostrophe.
    if e.name(0x149) in e.font:
        n=e.p('n');old=e.p(0x149,old=True);ob=_bounds(old);nb=_bounds(n)
        # Use a real circular comma shape above and left of n, retaining spacing.
        comma=e.p(0x326).transform(-1,0,0,-1,0,0)
        cb=_bounds(comma);dx=nb[0]-cb[2]-24;dy=530-cb[1]
        p=_union(n,comma.transform(1,0,0,1,dx,dy));left=_bounds(p)[0]
        p=p.transform(1,0,0,1,46-left,0)
        e.set(0x149,p,'Apostrophe before n is thicker, circular and clearly separated',e.font['n'].width+max(0,46-left))
    # Combined Greek spacing/combining dialytika-tonos retains its vertical gap.
    if e.name(0x344) in e.font:
        dia=e.p(0x308);acute=e.p(0x301).transform(1,0,0,1,0,170)
        combined=_union(dia,acute)
        e.set(0x344,combined,'Combined dialytika-tonos centered on the diaeresis attachment anchor',0)
        if e.name(0x385) in e.font:e.set(0x385,combined.transform(1,0,0,1,200,555),'Spacing dialytika-tonos uses the centered pair',400)


def _features(e):
    text=e.font.features.text
    # Core-body derivatives preserve their detached marks at deltaAdvance/2.
    # Apply the SAME absolute delta to their generic anchors, including arbitrary
    # combining sequences without a precomposed character. No accumulated shift.
    updates={};bounds_cache={}
    for (name,cl),(ox,oy) in e.baseanchors.items():
        if name not in e.font or name not in e.baseline:continue
        if name not in bounds_cache:bounds_cache[name]=(_bounds(e.p(name,old=True)),_bounds(e.p(name)))
        before,after=bounds_cache[name]
        dx=(e.font[name].width-e.baseline[name].width)/2
        dy=after[3]-before[3] if cl in {'TOP','HORN','NAMBLI_SIDECARON'} else after[1]-before[1]
        if abs(dx)>.01 or abs(dy)>.01:
            updates[(name,cl)]=(round(ox+dx+e.sl*dy),round(oy+dy))
    updates.update(e.anchor_updates)
    # These asymmetric bodies must attach arbitrary top marks to the upper
    # stem, not to their advance-width midpoint. L/l acute has a deliberate
    # exception in its canonical glyph, served by the existing ccmp mapping.
    for name in ('J','L','l'):
        if name not in e.font:continue
        old=updates.get((name,'TOP'),e.baseanchors.get((name,'TOP')))
        if old:
            y=old[1]
            updates[(name,'TOP')]=(round(e.center(e.p(name))+e.sl*(y-265)),y)
    additions=[]
    for (name,cl),(x,y) in updates.items():
        # Construct separately to avoid a backreference followed by digits.
        rx=r'pos base\s+'+re.escape(name)+r'\s+<anchor\s+-?\d+\s+-?\d+>\s+mark\s+@'+re.escape(cl)+r';'
        replacement=f'pos base {name} <anchor {x} {y}> mark @{cl};'
        text,count=re.subn(rx,lambda m:replacement,text)
        if not count:additions.append(replacement)
    if additions:text+='\nfeature mark {\n'+'\n'.join(additions)+'\n} mark;\n'
    e.font.features.text=text
    e.anchor_updates=updates


def apply(font,baseline):
    e=Editor(font,baseline)
    _greek(e)
    _marks(e)
    _hooks(e)
    _recompose(e)
    _features(e)
    return {'module':'greek_marks','coveredRequestIds':COVERED,
            'changedGlyphs':sorted({r['glyph'] for r in e.evidence}),
            'actions':e.evidence,'anchorUpdates':len(e.anchor_updates),
            'structuralRepairs':e.structural_repairs,
            'addedCodepoints':['U+03CF','U+03D7'],
            'pendingClarifications':['U+03AD described as alpha','U+03B8 described as eta'],
            'references':['https://www.unicode.org/charts/PDF/U0370.pdf']}
