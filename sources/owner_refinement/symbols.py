# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Owner-requested punctuation, numerals and symbols for the 1.005 candidate.

All outlines are drawn here from Nambli geometry. Other fonts were inspected
as visual references only; no third-party outline is copied by this module.
"""
from __future__ import annotations

import math
import unicodedata
from copy import deepcopy

import pathops
from fontTools.pens.basePen import BasePen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import RecordingPointPen
from fontTools.pens.recordingPen import RecordingPen, replayRecording
from fontTools.pens.areaPen import AreaPen
from primitives import ellipse, ring, path
from outline_polish import polish
from smooth_contours import repair_quantized_g1
from finalize_visual_outlines import remove_zero_length_segments, finalize_glyph, retry_glyph
from audit_visual_quality import EdgePen, audit_contours

WEIGHTS = {300:80, 400:100, 500:114, 600:123, 700:132, 800:146}
COVERED_REQUEST_IDS = ['R001','R008','R010','R011','R012','R013','R016','R017',
                       'R018','R019','R020','R021','R022','R024','R025',
                       'R074','R075','R076','R077']
FRACTIONS = {0x00BC:(1,4),0x00BD:(1,2),0x00BE:(3,4),0x215B:(1,8),
             0x215C:(3,8),0x215D:(5,8),0x215E:(7,8)}
CURRENCIES = (0x20A1,0x20A3,0x20A4,0x20A6,0x20A7,0x20A9,0x20AB,
              0x20AD,0x20AE,0x20B1,0x20B2,0x20B5,0x20B8,0x20B9,
              0x20BA,0x20BC,0x20BD)


class _CubicPen(BasePen):
    def __init__(self, out, glyphset=None): super().__init__(glyphset); self.out=out
    def _moveTo(self,p): self.out.moveTo(*p)
    def _lineTo(self,p): self.out.lineTo(*p)
    def _curveToOne(self,a,b,c): self.out.cubicTo(*a,*b,*c)
    def _qCurveToOne(self,a,b):
        p=self._getCurrentPoint()
        self._curveToOne(tuple(x+(y-x)*2/3 for x,y in zip(p,a)),
                         tuple(x+(y-x)*2/3 for x,y in zip(b,a)),b)
    def _closePath(self): self.out.close()
    def _endPath(self): raise ValueError('Unexpected open source contour')


def _union(*parts):
    out=pathops.Path()
    for part in parts:
        out=pathops.op(out,part,pathops.PathOp.UNION,clockwise=True)
    return out


def _stroke(commands,width):
    p=path(commands)
    p.stroke(width,pathops.LineCap.ROUND_CAP,pathops.LineJoin.ROUND_JOIN,4)
    p.convertConicsToQuads(.15)
    return pathops.simplify(p,clockwise=True)


def _line(points,width):
    return _stroke([('moveTo',points[0])]+[('lineTo',p) for p in points[1:]],width)


def _arc_commands(cx,cy,r,start,end):
    a=math.radians(start);b=math.radians(end)
    count=max(1,math.ceil(abs(b-a)/(math.pi/2)));step=(b-a)/count
    commands=[('moveTo',(cx+r*math.cos(a),cy+r*math.sin(a)))]
    for i in range(count):
        t=a+i*step;u=t+step;k=4/3*math.tan(step/4)
        commands.append(('cubicTo',(
            cx+r*(math.cos(t)-k*math.sin(t)),cy+r*(math.sin(t)+k*math.cos(t)),
            cx+r*(math.cos(u)+k*math.sin(u)),cy+r*(math.sin(u)-k*math.cos(u)),
            cx+r*math.cos(u),cy+r*math.sin(u))))
    return commands


def _arc(cx,cy,r,start,end,width): return _stroke(_arc_commands(cx,cy,r,start,end),width)


def _glyph(font,cp):
    return next(g for g in font if cp in g.unicodes)


def _upright(font,cp):
    g=_glyph(font,cp);p=pathops.Path();g.draw(_CubicPen(p,font))
    s=-math.tan(math.radians(font.info.italicAngle or 0))
    return p.transform(1,0,-s,1,265*s,0)


def _fit(p,x,y,w,h):
    a,b,c,d=p.bounds
    return p.transform(w/(c-a),0,0,h/(d-b),x-a*w/(c-a),y-b*h/(d-b))


def _expand(p,amount):
    if amount<=0:return p
    border=pathops.Path(p)
    border.stroke(2*amount,pathops.LineCap.ROUND_CAP,pathops.LineJoin.ROUND_JOIN,4)
    border.convertConicsToQuads(.15)
    return _union(p,border)


def _record(g):
    p=RecordingPointPen();g.drawPoints(p)
    return (g.width,tuple(g.unicodes),p.value)


def _drop_zero_area(native):
    rec=RecordingPen();native.draw(rec,None);contours=[];current=[];removed=0
    for op,args in rec.value:
        current.append((op,args))
        if op in ('closePath','endPath'):
            pen=AreaPen(None);replayRecording(current,pen)
            if abs(pen.value)>.05:contours.append(current)
            else:removed+=1
            current=[]
    if not removed:return native,0
    out=TTGlyphPen(None)
    for rec in contours:replayRecording(rec,out)
    return out.glyph(),removed


def _set(font,cp,p,width,reason,changes,added,polish_distance=4):
    existing=next((g for g in font if cp in g.unicodes),None)
    if existing is None:
        name=f'uni{cp:04X}';g=font.newGlyph(name);g.unicodes=[cp];added.append(name)
    else:g=existing;name=g.name
    before=_record(g)
    # Fair only genuine tiny junction corners, leaving deep counters and round
    # terminals intact. A large fillet would recreate the owner's complaint.
    cubic=pathops.Path();p.draw(_CubicPen(cubic))
    if polish_distance:cubic,_=polish(cubic,distance=polish_distance,minimum_angle=13)
    s=-math.tan(math.radians(font.info.italicAngle or 0))
    if s:cubic=cubic.transform(1,0,s,1,-265*s,0)
    pen=TTGlyphPen(None);cubic.draw(Cu2QuPen(pen,max_err=.18,all_quadratic=True))
    tt=pen.glyph();remove_zero_length_segments(tt)
    repair_quantized_g1(tt,maximum_shift=1.2);remove_zero_length_segments(tt)
    tt,debris_removed=_drop_zero_area(tt)
    g.clearContours();g.clearComponents();tt.drawPoints(g.getPointPen(),None)
    g.width=round(width)
    structural={'open_contour','non_finite_coordinate','zero_area_contour',
                'zero_length_segment','disconnected_segments','flattened_proper_crossing'}
    join_kinds={'curve_tangent_break','short_handle_corner','short_line_facet_between_curves'}
    def core_flags(kinds=structural):
        edge=EdgePen(font);g.draw(edge)
        return [x for x in audit_contours(edge.contours,edge.open_contours)['flags'] if x['kind'] in kinds]
    flags=core_flags(structural|join_kinds);finishing=None
    if flags:
        tt,finishing=finalize_glyph(g,maximum_deviation=3,minimum_angle=12)
        tt,_=_drop_zero_area(tt)
        g.clearContours();tt.drawPoints(g.getPointPen(),None)
        if core_flags():
            tt,retry=retry_glyph(g,italic_angle=font.info.italicAngle or 0,maximum_deviation=3,minimum_angle=12)
            tt,_=_drop_zero_area(tt)
            g.clearContours();tt.drawPoints(g.getPointPen(),None)
            finishing['retry']=retry
    remaining=core_flags() if flags else []
    if _record(g)!=before:
        changes[name]={'codepoint':f'U+{cp:04X}','reason':reason,'width':g.width}
        if debris_removed:changes[name]['zeroAreaDebrisRemoved']=debris_removed
        if finishing:changes[name]['boundedStructuralFinishing']=finishing
        if remaining:changes[name]['remainingStructuralFlags']=remaining
    return g


def _comma(t):
    """One continuous nine-shaped outline: no circle/stem overlap seam."""
    cx,cy=125,82;r=.55*t+8
    # The outer head and tail share their downward tangent. The returning inner
    # curve meets the head without the old raised nub on the right side.
    return path([
      ('moveTo',(cx-r,cy)),
      ('cubicTo',(cx-r,cy+.55228475*r,cx-.55228475*r,cy+r,cx,cy+r)),
      ('cubicTo',(cx+.55228475*r,cy+r,cx+r,cy+.55228475*r,cx+r,cy)),
      ('cubicTo',(cx+r,cy-80,cx+25,cy-150,cx-55,cy-190)),
      ('cubicTo',(cx-76,cy-200.5,cx-99,cy-168,cx-76,cy-153)),
      ('cubicTo',(cx-26,cy-120,cx-1,cy-87,cx+8,cy-r*.92)),
      ('cubicTo',(cx-r*.58,cy-r*.97,cx-r,cy-r*.42,cx-r,cy)),
      ('close',())])


def _question(t):
    r=220-t/2;cmd=_arc_commands(310,520,r,180,-65)
    endpoint=(310+r*math.cos(math.radians(-65)),520+r*math.sin(math.radians(-65)))
    dot_r=.42*t+8
    end_y=max(240,t/2+2*dot_r+max(40,.30*t))
    cmd.append(('cubicTo',(endpoint[0]-40,endpoint[1]-19,310,315,310,end_y)))
    return _union(_stroke(cmd,t),ellipse(310,dot_r,dot_r,dot_r))


def _asterisk(t):
    # Each arm is narrow at the hub and widens toward a truly round terminal.
    cx,cy=233,615;length=155;inner=max(12,t*.19);outer=max(23,t*.32)
    parts=[ellipse(cx,cy,inner*1.30,inner*1.30)]
    for degrees in (90,162,234,306,18):
        a=math.radians(degrees);u=(math.cos(a),math.sin(a));v=(-u[1],u[0])
        def pt(radius,side):return (cx+u[0]*radius+v[0]*side,cy+u[1]*radius+v[1]*side)
        start=pt(3,-inner);p1=pt(length,-outer);tip=pt(length+outer,0);p2=pt(length,outer)
        p=path([('moveTo',start),
          ('cubicTo',(*pt(length*.32,-inner),*pt(length*.78,-outer),*p1)),
          ('cubicTo',(*pt(length+outer*.552,-outer),*pt(length+outer,-outer*.552),*tip)),
          ('cubicTo',(*pt(length+outer,outer*.552),*pt(length+outer*.552,outer),*p2)),
          ('cubicTo',(*pt(length*.78,outer),*pt(length*.32,inner),*pt(3,inner))),
          ('close',())])
        parts.append(p)
    return _union(*parts)


def _section(t):
    w=t*.76;r=(740-w)/6
    middle=ring(310,370,r+w/2,r+w/2,w)
    upper=_arc(310,370+2*r,r,25,270,w)
    lower=upper.transform(-1,0,0,-1,620,740)
    return _union(middle,upper,lower)


def _round_c(t,width=800):
    return _arc(width/2,370,370-t/2,43,317,t)


def _fraction(font,numerator,denominator,t):
    # Slight optical reinforcement of the scaled digits retains small counters
    # while avoiding hairline numerators in Light.
    scale=.43
    n=_upright(font,ord(str(numerator))).transform(scale,0,0,scale,45,416.3)
    d=_upright(font,ord(str(denominator))).transform(scale,0,0,scale,440,5.5)
    n=_expand(n,5.5);d=_expand(d,5.5)
    return _union(n,d,_line([(245,35),(520,705)],max(42,t*.48)))


def apply(font,baseline):
    t=WEIGHTS[font.info.openTypeOS2WeightClass];changes={};added=[]
    def put(cp,p,w,reason,polish_distance=4):
        return _set(font,cp,p,w,reason,changes,added,polish_distance)
    def S(*cmd,w=None):return _stroke(list(cmd),t if w is None else w)
    def G(cp):return _upright(font,cp)
    def W(cp):return _glyph(font,cp).width

    # Deep but gently eased crossings. Small junction fillets are deliberate.
    hash_t=t*.78
    put(0x23,_union(_line([(150,55),(255,685)],hash_t),
                   _line([(365,55),(470,685)],hash_t),
                   _line([(65,265),(525,265)],hash_t),
                   _line([(100,485),(560,485)],hash_t)),650,
        'Deeper hash intersections with a small continuous corner radius')
    amp=S(('moveTo',(650,45)),('lineTo',(235,475)),
          ('cubicTo',(100,615,175,730,305,700)),
          ('cubicTo',(455,665,430,535,290,460)),
          ('cubicTo',(100,365,65,230,150,120)),
          ('cubicTo',(260,-20,510,25,610,300)),w=t*.88)
    put(0x26,amp,737,'Deeper ampersand branch intersections and continuous loop transitions')
    put(0x2A,_asterisk(t),466,'Five tapered arms: narrow hub, thicker round terminals',2)

    comma=_comma(t)
    put(0x2C,comma,250,'Continuous comma head-to-tail contour without a right-side seam',3)
    colon_dot=ellipse(125,400,t*.52,t*.52)
    semi=_union(comma,colon_dot)
    put(0x3B,semi,250,'Semicolon reuses the smoothly joined comma',3)
    put(0x37E,semi,250,'Greek question mark matches semicolon canonical form',3)

    # Decimal figures remain tabular (620 units).
    put(0x31,_union(_line([(175,600),(330,740-t/2),(330,t/2)],t),
                   _line([(180,t/2),(475,t/2)],t)),620,
        'Deeper numeral one shoulder with round ends')
    two=S(('moveTo',(100,540)),('cubicTo',(110,740-t/2,500,740-t/2,500,540)),
          ('cubicTo',(500,440,400,345,325,270)),('lineTo',(85+t*.16,t/2)),
          ('lineTo',(574-t/2,t/2)))
    put(0x32,two,620,'Deeper lower corner in numeral two')
    x=574-t/2;stem=x-78
    four=_union(_line([(stem,t/2),(stem,740-t/2),(46+t/2,235),(x,235)],t))
    put(0x34,four,620,'Deeper triangular counter and crossbar junctions in four')
    put(0x37,_line([(46+t/2,740-t/2),(574-t/2,740-t/2),(225,t/2)],t),620,
        'Deeper top intersection in seven')
    modified_digits={ord('1'),ord('2'),ord('4'),ord('7')}
    for original in list(baseline):
        if not original.unicodes:continue
        cp=original.unicodes[0];decomp=unicodedata.decomposition(chr(cp)).split()
        if len(decomp)!=2 or decomp[0] not in ('<super>','<sub>','<wide>'):continue
        base=int(decomp[1],16)
        if base not in modified_digits:continue
        old=G(cp);a,b,c,d=old.bounds
        put(cp,_fit(G(base),a,b,c-a,d-b),W(cp),
            f'Derived numeral inherits the revised {chr(base)} junction',2)

    dot=ellipse(125,t*.52,t*.52,t*.52)
    stem_start=max(220,1.54*t+max(40,.30*t))
    exclamation=_union(_line([(125,stem_start),(125,740-t/2)],t),dot)
    put(0x21,exclamation,250,'Exclamation stem uses exact semicircular caps',0)
    put(0xA1,exclamation.transform(-1,0,0,-1,250,530),250,
        'Inverted exclamation has true half-round caps of stem diameter',0)
    q=_question(t)
    put(0x3F,q,620,'Question bowl follows a circle and flows into its lower stem',3)
    put(0xBF,q.transform(-1,0,0,-1,620,530),620,
        'Inverted question mark shares the circular question geometry',3)
    put(0x203C,_union(exclamation,exclamation.transform(1,0,0,1,250,0)),500,
        'New double exclamation composed from the revised half-round forms',0)

    put(0xA7,_section(t),620,'Circular section-sign middle counter with two balanced open curls',3)
    outer=ring(420,370,370,370,t*.55)
    inner_c=_arc(420,370,205,42,318,t*.66)
    put(0xA9,_union(outer,inner_c),840,'True circular copyright ring and circular inner C',1)
    rp=G(ord('R'));a,b,c,d=rp.bounds;scale=400/(d-b)
    rp=rp.transform(scale,0,0,scale,420-(a+c)*scale/2,170-b*scale)
    put(0xAE,_union(outer,rp),840,'True circular registered ring with current narrowed R',1)
    put(0xAA,_fit(G(ord('a')),40,404,388,388),470,
        'Feminine ordinal uses revised Nambli a at the larger reference proportion',2)
    put(0xBA,ring(234,598,194,194,t*.73),468,
        'Matching circular masculine ordinal at the same size as feminine ordinal',1)

    # Preserve pointed direction but deepen the inside of each guillemet.
    left=_line([(235,505),(80,300),(235,95)],t*.76)
    put(0xAB,_union(left,left.transform(1,0,0,1,235,0)),590,
        'Deeper left guillemet chevrons with small smooth inner corners',3)
    right=left.transform(-1,0,0,1,315,0)
    put(0xBB,_union(right,right.transform(1,0,0,1,235,0)),590,
        'Deeper right guillemet chevrons with small smooth inner corners',3)
    put(0x2039,left,330,'Single left guillemet matches the revised pair',3)
    put(0x203A,right,330,'Single right guillemet matches the revised pair',3)
    bowl=ellipse(255,535,205,205)
    first_stem=445-t/2;second_stem=first_stem+max(145,t+65)
    pilcrow=_union(bowl,_line([(first_stem,t/2),(first_stem,740-t/2)],t),
                    _line([(second_stem,t/2),(second_stem,740-t/2)],t),
                    _line([(255,740-t/2),(second_stem,740-t/2)],t))
    put(0xB6,pilcrow,720,'Circular pilcrow bowl; two stems retain at least65 units of clearance',3)

    # Low-nine quotes have the comma direction. High-reversed-nine is a
    # horizontal reflection of that high-nine, not a low opening quote.
    quote=comma.transform(.80,0,0,.80,25,0)
    a,b,c,d=quote.bounds
    high9=quote.transform(1,0,0,1,0,740-d)
    high6=high9.transform(-1,0,0,-1,250,high9.bounds[1]+high9.bounds[3])
    low9=quote.transform(1,0,0,1,0,65-d)
    reversed9=high9.transform(-1,0,0,1,250,0)
    for cp,p,w,reason in [
        (0x2018,high6,250,'Opening high-six quotation direction'),
        (0x2019,high9,250,'Closing high-nine quotation direction'),
        (0x201A,low9,250,'Correct low-nine quote: comma direction, below baseline'),
        (0x201B,reversed9,250,'New high-reversed-nine quotation mark'),
        (0x201C,_union(high6,high6.transform(1,0,0,1,180,0)),430,'Double opening high-six quotes'),
        (0x201D,_union(high9,high9.transform(1,0,0,1,180,0)),430,'Double closing high-nine quotes'),
        (0x201E,_union(low9,low9.transform(1,0,0,1,180,0)),430,'Correct double low-nine quotes')]:
        put(cp,p,w,reason,2)

    for cp,(num,den) in FRACTIONS.items():
        put(cp,_fraction(font,num,den,t),800,f'New optically reinforced {num}/{den} fraction',2)
    percent_t=t*.62
    permille=_union(ring(170,565,120,120,percent_t),
                    ring(505,155,120,120,percent_t),ring(795,155,120,120,percent_t),
                    _line([(170,60),(535,680)],percent_t))
    put(0x2030,permille,960,'New per-mille sign with three circular counters',2)

    # Currency forms follow Unicode's character identities; reference glyph
    # outlines are not prescribed or copied. Crossbars are optically lighter
    # so repeated intersections remain readable at the darkest weight.
    bar_t=max(48,t*.64)
    C=_round_c(t,800)
    put(0x20A1,_union(C,_line([(270,-10),(400,750)],bar_t),
                     _line([(400,-10),(530,750)],bar_t)),800,'New colon sign: round C with two slanted bars',3)
    F=G(ord('F'));fw=W(ord('F'))
    put(0x20A3,_union(F,_line([(25,200),(min(335,fw-40),200)],bar_t)),fw,
        'New franc sign: Nambli F with its extra lower crossbar',3)
    lira=S(('moveTo',(515,660)),('cubicTo',(480,755,210,740,210,555)),
           ('lineTo',(210,190)),('cubicTo',(210,105,175,65,115,t/2)),
           ('lineTo',(535,t/2)))
    put(0x20A4,_union(lira,_line([(90,330),(430,330)],bar_t),
                     _line([(90,450),(430,450)],bar_t)),650,'New lira sign with circular upper curl and double bars',3)
    for cp,base in ((0x20A6,ord('N')),(0x20A9,ord('W'))):
        w=W(base);p=G(base)
        put(cp,_union(p,_line([(25,300),(w-25,300)],bar_t),
                      _line([(25,440),(w-25,440)],bar_t)),w,
            'New naira double-bar N' if cp==0x20A6 else 'New won double-bar W',3)
    # An explicit Pts construction, with ordinary full-height P and x-height ts.
    pt=t*.78
    peseta_r=(740-pt/2-390)/2
    peseta_p=_union(_line([(90,pt/2),(90,740-pt/2)],pt),
       _arc(225,390+peseta_r,peseta_r,90,-90,pt),_line([(90,740-pt/2),(225,740-pt/2)],pt),
       _line([(90,390),(225,390)],pt))
    peseta_t=_union(_line([(565,pt/2),(565,600)],pt),_line([(470,450),(670,450)],pt))
    peseta_s=_fit(G(ord('s')),720,0,340,510)
    put(0x20A7,_union(peseta_p,peseta_t,peseta_s),1140,'New peseta Pts ligature in Nambli forms',3)
    d=G(ord('d'));dw=W(ord('d'));dx=d.bounds[2]-t/2
    put(0x20AB,_union(d,_line([(dx-120,640),(dx+120,640)],bar_t),
                     _line([(65,-125),(dw-65,-125)],bar_t)),max(dw,dx+160),
        'New dong sign: crossed d with separate underline',3)
    K=G(ord('K'));kw=W(ord('K'))
    put(0x20AD,_union(K,_line([(25,355),(min(340,kw-25),355)],bar_t)),kw,
        'New kip sign: K with its central crossbar',3)
    T=G(ord('T'));tw=W(ord('T'));cx=tw/2
    put(0x20AE,_union(T,_line([(cx-130,330),(cx+130,440)],bar_t),
                     _line([(cx-130,470),(cx+130,580)],bar_t)),tw,
        'New tugrik sign: T with two oblique crossbars',3)
    P=G(ord('P'));pw=W(ord('P'))
    put(0x20B1,_union(P,_line([(20,500),(pw-20,500)],bar_t),
                     _line([(20,640),(pw-20,640)],bar_t)),pw,
        'New Philippine peso sign: P crossed twice through its bowl',3)
    GG=G(ord('G'));gw=W(ord('G'))
    put(0x20B2,_union(GG,_line([(gw/2,-20),(gw/2,760)],bar_t)),gw,
        'New guarani sign: G with a vertical bar',3)
    put(0x20B5,_union(C,_line([(400,-20),(400,760)],bar_t)),800,
        'New cedi sign: circular C with a vertical bar',3)
    tenge_t=t*.85;top=740-tenge_t/2;lower=top-tenge_t-max(45,t*.30)
    put(0x20B8,_union(_line([(80,top),(540,top)],tenge_t),
                     _line([(80,lower),(540,lower)],tenge_t),
                     _line([(310,tenge_t/2),(310,lower)],tenge_t)),620,
        'New tenge sign: two clearly separated top bars',3)
    rupee_t=t*.82
    put(0x20B9,_union(_line([(110,680),(550,680)],rupee_t),
                     _line([(110,530),(550,530)],rupee_t),
                     _arc(260,530,150,90,-90,rupee_t),
                     _line([(260,380),(535,60)],rupee_t)),640,
        'New Indian rupee with two top bars, round bowl and diagonal leg',3)
    lira_t=t*.90
    tr_commands=[('moveTo',(130,740-lira_t/2)),('lineTo',(130,260))]
    tr_commands+=_arc_commands(330,260,200,180,360)[1:]
    put(0x20BA,_union(_stroke(tr_commands,lira_t),
                     _line([(50,430),(350,550)],bar_t),
                     _line([(50,285),(350,405)],bar_t)),650,
        'New Turkish lira with circular lower return and two oblique bars',3)
    n=G(ord('n'));nw=W(ord('n'))
    put(0x20BC,_union(n,_line([(nw/2,0),(nw/2,740)],bar_t)),nw,
        'New manat sign: Nambli n arch with central ascending stroke',3)
    put(0x20BD,_union(P,_line([(25,245),(min(365,pw-30),245)],bar_t)),pw,
        'New ruble sign: P with lower crossbar',3)
    # The 1.004 glyph mistakenly faced like an S. The Ukrainian sign has the
    # mirrored-S skeleton, with the upper terminal on the left.
    hryvnia=_upright(baseline,0x20B4).transform(-1,0,0,1,_glyph(baseline,0x20B4).width,0)
    put(0x20B4,hryvnia,_glyph(baseline,0x20B4).width,
        'Correct hryvnia orientation: reversed-S skeleton with upper-left terminal',2)

    return {'module':'symbols','coveredRequestIds':COVERED_REQUEST_IDS,
            'changedGlyphs':sorted(changes),'changes':changes,'addedGlyphNames':added,
            'addedCodepoints':[f'U+{cp:04X}' for cp in sorted(
                cp for g in font if g.name in added for cp in g.unicodes)],
            'orientationChecks':{'201A':'low nine/comma','201B':'high reversed nine',
                '201D':'double high nine','201E':'double low nine','20B4':'upper-left terminal, reversed S'},
            'referenceSources':['https://www.unicode.org/charts/PDF/U2000.pdf',
                                'https://www.unicode.org/charts/PDF/U20A0.pdf',
                                'https://www.unicode.org/charts/PDF/U2150.pdf'],
            'thirdPartyOutlineCopies':False}
