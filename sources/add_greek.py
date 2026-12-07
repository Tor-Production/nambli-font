# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Draw a separate, editable Modern Greek design candidate from Nambli 1.003.

No Comfortaa or other third-party glyph geometry is read. Shared capitals use
Nambli's own shapes; lowercase Greek is drawn from Greek skeletons using this
family's round construction. Native Greek review is still required.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, re, shutil, unicodedata
from pathlib import Path
from collections import Counter
import pathops
from fontTools.pens.basePen import BasePen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import RecordingPointPen, RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from ufoLib2 import Font
from ufoLib2.objects import Anchor
from primitives import path, ellipse, ring
from outline_polish import polish
from smooth_contours import repair_quantized_g1
from finalize_visual_outlines import remove_zero_length_segments, finalize_glyph, retry_glyph

ROOT=Path(__file__).resolve().parent.parent
UPPER='ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ'
LOWER='αβγδεζηθικλμνξοπρςστυφχψω'
ACCENTED='ΆΈΉΊΌΎΏΪΫάέήίόύώϊϋΐΰ'
EXTRA=';΄΅·'  # Greek question mark, tonos, dialytika tonos, ano teleia.
LETTER_CPS=sorted(map(ord,UPPER+LOWER+ACCENTED))
NEW_CPS=sorted(set(map(ord,UPPER+LOWER+ACCENTED+EXTRA))|{0x0344})
WEIGHTS={300:80,400:100,500:114,600:123,700:132,800:146}
SHARED_CAPITALS=dict(zip('ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ','ABEZHIKMNOPTYX'))

class CubicPen(BasePen):
    def __init__(self,out): super().__init__(None); self.out=out
    def _moveTo(self,p): self.out.moveTo(p)
    def _lineTo(self,p): self.out.lineTo(p)
    def _curveToOne(self,a,b,c): self.out.curveTo(a,b,c)
    def _qCurveToOne(self,a,b):
        p=self._getCurrentPoint()
        self.out.curveTo(tuple(x+(y-x)*2/3 for x,y in zip(p,a)),tuple(x+(y-x)*2/3 for x,y in zip(b,a)),b)
    def _closePath(self): self.out.closePath()
    def _endPath(self): self.out.endPath()

def union(*parts):
    out=pathops.Path()
    for part in parts:
        out=pathops.op(out,part,pathops.PathOp.UNION,clockwise=True)
    return out

def stroke(commands,width):
    out=path(commands)
    out.stroke(width,pathops.LineCap.ROUND_CAP,pathops.LineJoin.ROUND_JOIN,4)
    out.convertConicsToQuads(.25)
    return pathops.simplify(out,clockwise=True)

def line(points,width):
    return stroke([('moveTo',points[0])]+[('lineTo',p) for p in points[1:]],width)

def glyph_path(glyph):
    out=pathops.Path(); glyph.draw(CubicPen(out.getPen())); return out

def transform(p,dx=0,dy=0,shear=0):
    return p.transform(1,0,shear,1,dx,dy)

def original_geometry(font):
    result={}
    for g in font:
        pen=RecordingPointPen();g.drawPoints(pen)
        result[g.name]=(g.width,tuple(g.unicodes),pen.value)
    return result

def draw_alphabet(font,t):
    """Upright native shapes. Coordinates keep the original 0/530/740 alignments."""
    x=46+t/2; r=574-t/2; mid=310; top=530-t/2; base=t/2
    ct=740-t/2; sl=-math.tan(math.radians(font.info.italicAngle or 0))
    designs={}; widths={}; inherited=set()
    for greek,latin in SHARED_CAPITALS.items():
        g=font[latin];designs[greek]=glyph_path(g);widths[greek]=g.width;inherited.add(greek)
    def put(ch,p,w=620): designs[ch]=p;widths[ch]=w
    def s(*commands,w=None): return stroke(list(commands),w or t)
    # Capitals whose Greek skeleton is distinct from the Latin alphabet.
    put('Γ',line([(x,base),(x,ct),(574-t/2,ct)],t))
    put('Δ',line([(x,base),(310,ct),(r,base),(x,base)],t),620)
    put('Θ',union(ring(350,370,304,370,t),line([(100+t/2,370),(600-t/2,370)],t*.9)),700)
    put('Λ',line([(x,base),(310,ct),(r,base)],t))
    put('Ξ',union(line([(x,ct),(r,ct)],t),line([(x+35,370),(r-35,370)],t*.94),line([(x,base),(r,base)],t)))
    put('Π',line([(x,base),(x,ct),(r,ct),(r,base)],t))
    put('Σ',line([(r,ct),(x,ct),(350,370),(x,base),(r,base)],t))
    put('Φ',union(ring(350,370,285,270,t),line([(350,base),(350,ct)],t*.94)),700)
    put('Ψ',union(s(('moveTo',(x,ct)),('lineTo',(x,440)),('cubicTo',(x,235,r,235,r,440)),('lineTo',(r,ct))),line([(310,base),(310,ct)],t*.94)))
    # Open-bottom horseshoe with distinct flat feet; no lowercase omega reuse.
    put('Ω',s(('moveTo',(65,base)),('lineTo',(225,base)),('cubicTo',(90,140,55,280,90,430)),('cubicTo',(120,650,200,ct,350,ct)),('cubicTo',(500,ct,580,650,610,430)),('cubicTo',(645,280,610,140,475,base)),('lineTo',(635,base))),700)
    # Lowercase: native Greek skeletons; circular bowls stay central to Nambli.
    put('α',union(ring(290,265,244,265,t),s(('moveTo',(508,top)),('cubicTo',(478,360,475,180,520,95)),('cubicTo',(535,65,552,base,590,base)))),660)
    # Beta has an ascender and a descending stem, with two unequal round counters.
    put('β',union(s(('moveTo',(x,-200+t/2)),('lineTo',(x,570)),('cubicTo',(x,740,440,740,440,575)),('cubicTo',(440,470,365,414,x,414))),s(('moveTo',(x,414)),('cubicTo',(380,440,510,370,510,220)),('cubicTo',(510,50,360,-10,x,base)))),590)
    # Gamma's branches converge into a deliberately open descending stroke.
    put('γ',s(('moveTo',(x,top)),('cubicTo',(160,top,255,300,310,90)),('cubicTo',(350,-55,310,-110,272,-160)),('moveTo',(r,top)),('cubicTo',(500,380,390,150,310,90))))
    put('δ',union(ring(310,265,264,265,t),s(('moveTo',(510,700)),('cubicTo',(440,760,220,755,200,650)),('cubicTo',(180,570,r,550,r,265)))))
    # Epsilon uses three smooth open arms; it is not Latin e with a removed bar.
    put('ε',s(('moveTo',(475,460)),('cubicTo',(400,525,125,530,110,395)),('cubicTo',(100,305,180,265,360,265)),('cubicTo',(180,265,75,215,100,125)),('cubicTo',(135,-10,410,15,500,95))),570)
    put('ζ',s(('moveTo',(x+20,top)),('lineTo',(r-35,top)),('cubicTo',(450,430,175,270,130,150)),('cubicTo',(65,-10,370,35,455,-60)),('cubicTo',(515,-130,420,-195,335,-175))),600)
    put('η',union(line([(x,base),(x,top)],t),s(('moveTo',(x,285)),('cubicTo',(x,545,r,545,r,300)),('lineTo',(r,-200+t/2)))))
    put('θ',union(ring(280,370,234,370,t),line([(80+t/2,370),(480-t/2,370)],t*.9)),560)
    put('ι',s(('moveTo',(x,top)),('lineTo',(x,150)),('cubicTo',(x,50,140,base,220,base))),300)
    kappa_y=230+(top-230)*(300-(x+25))/(r-(x+25))
    put('κ',union(line([(x,base),(x,top)],t),line([(r,top),(x+25,230)],t*.94),line([(300,kappa_y),(r,base)],t*.94)))
    put('λ',union(s(('moveTo',(x+45,ct)),('cubicTo',(210,710,280,540,350,370)),('lineTo',(r,base))),line([(x,base),(310,470)],t*.94)))
    put('μ',union(line([(x,-200+t/2),(x,top)],t),s(('moveTo',(x,260)),('cubicTo',(x,-20,r,-20,r,260)),('lineTo',(r,top)))))
    # Nu's right stroke is a curve, not a copied Latin v.
    put('ν',s(('moveTo',(x,top)),('lineTo',(300,base)),('cubicTo',(440,160,520,330,r,top))))
    put('ξ',s(('moveTo',(420,650)),('cubicTo',(340,735,130,725,115,610)),('cubicTo',(100,510,170,455,360,440)),('cubicTo',(180,445,60,370,105,250)),('cubicTo',(150,140,380,175,440,95)),('cubicTo',(520,-5,445,-115,350,-150))),560)
    put('ο',ring(310,265,264,265,t))
    put('π',union(line([(x-10,top),(r+10,top)],t),line([(x+40,top),(x+40,base)],t*.94),s(('moveTo',(r-40,top)),('lineTo',(r-40,155)),('cubicTo',(r-40,65,r-10,base,r+20,base)),w=t*.94)))
    put('ρ',union(ring(310,265,264,265,t),line([(x,-200+t/2),(x,265)],t)))
    put('ς',s(('moveTo',(490,450)),('cubicTo',(325,590,80,475,90,285)),('cubicTo',(100,95,365,105,440,-20)),('cubicTo',(500,-120,410,-205,310,-170))),570)
    put('σ',union(ring(310,265,264,265,t),line([(310,top),(610-t/2,top)],t)),660)
    put('τ',union(line([(65+t/2,top),(495-t/2,top)],t),s(('moveTo',(265,top)),('lineTo',(265,150)),('cubicTo',(265,50,320,base,425,base)))),560)
    # Upsilon is a rounded cup with a gently expanding, curved right shoulder.
    put('υ',s(('moveTo',(x,top)),('lineTo',(x,255)),('cubicTo',(x,-20,r,-20,r,255)),('cubicTo',(r,345,r-12,420,r-35,top))))
    put('φ',union(ring(350,265,285,265,t),line([(350,-200+t/2),(350,690-t/2)],t*.94)),700)
    put('χ',union(s(('moveTo',(x,top)),('cubicTo',(220,380,420,-60,r,-200+t/2)),w=t*.94),s(('moveTo',(r,top)),('cubicTo',(420,380,220,-60,x,-200+t/2)),w=t*.94)))
    put('ψ',union(s(('moveTo',(x,top)),('lineTo',(x,270)),('cubicTo',(x,20,r,20,r,270)),('lineTo',(r,top))),line([(310,-200+t/2),(310,top)],t*.94)))
    # Omega has two rounded open cups and a short central rising stroke.
    put('ω',union(s(('moveTo',(100,top)),('cubicTo',(65,400,50,160,150,80)),('cubicTo',(240,5,360,45,360,220)),('lineTo',(360,350))),s(('moveTo',(360,350)),('lineTo',(360,220)),('cubicTo',(360,45,480,5,570,80)),('cubicTo',(670,160,655,400,620,top)))),720)
    for ch in list(designs):
        if ch in inherited:continue
        p=designs[ch]
        # Fillet only newly drawn junctions. Existing source glyphs are untouched.
        cubic=pathops.Path();p.draw(CubicPen(cubic.getPen()))
        p,_=polish(cubic,distance=min(12,t*.10),minimum_angle=12)
        if sl:p=p.transform(1,0,sl,1,-265*sl,0)
        designs[ch]=p
    return designs,widths,inherited

def write_shape(font,name,cp,p,width,exact=False):
    g=font.newGlyph(name);g.unicodes=[cp];g.width=width
    native=TTGlyphPen(None);p.draw(Cu2QuPen(native,max_err=.35,all_quadratic=True));tt=native.glyph()
    if not exact: repair_quantized_g1(tt,maximum_shift=2.)
    remove_zero_length_segments(tt)
    # Fresh design paths are already tangent-filleted before quantization.
    points=RecordingPointPen();tt.drawPoints(points,None);points.replay(g.getPointPen())
    return g

def finish_greek(font,codepoints=None):
    """Bounded final contour repair after integer conversion, new glyphs only."""
    from audit_visual_quality import EdgePen,audit_contours
    reports=[]
    for cp in NEW_CPS if codepoints is None else codepoints:
        ch=chr(cp)
        if ch in SHARED_CAPITALS or cp in (0x037e,0x0387,0x0384):continue
        g=font[f'uni{cp:04X}'];p=EdgePen(None);g.draw(p)
        before=audit_contours(p.contours,p.open_contours)
        target=[x for x in before['flags'] if x['kind'] in ('curve_tangent_break','short_handle_corner','short_line_facet_between_curves','flattened_proper_crossing')]
        if not target:continue
        tt,report=finalize_glyph(g,minimum_angle=8.)
        class Drawable:
            def draw(self,pen):tt.draw(pen,None)
        if report.get('remainingCrossings') or report.get('remainingJoins'):
            tt,retry=retry_glyph(Drawable(),italic_angle=font.info.italicAngle or 0,minimum_angle=8.)
            report['retry']=retry
        pointpen=RecordingPointPen();tt.drawPoints(pointpen,None)
        g.clearContours();pointpen.replay(g.getPointPen())
        p=EdgePen(None);g.draw(p);after=audit_contours(p.contours,p.open_contours)
        reports.append({'glyph':g.name,'before':dict(Counter(x['kind'] for x in before['flags'])),'after':dict(Counter(x['kind'] for x in after['flags'])),'repair':report})
    return reports

def set_version(font):
    font.info.versionMajor=1;font.info.versionMinor=4
    for key in ('openTypeNameVersion','openTypeNameUniqueID'):
        old=getattr(font.info,key,None)
        if old:setattr(font.info,key,old.replace('1.003','1.004'))
    for row in font.info.openTypeNameRecords or []:
        if row.nameID in (3,5):row.string=row.string.replace('1.003','1.004')
    # New Greek script/codepage support; keep old bits exactly.
    font.info.openTypeOS2UnicodeRanges=sorted(set(font.info.openTypeOS2UnicodeRanges or [])|{7})
    font.info.openTypeOS2CodePageRanges=sorted(set(font.info.openTypeOS2CodePageRanges or [])|{3})
    meta=font.lib.get('public.openTypeMeta',{})
    for tag in ('dlng','slng'):
        if tag in meta: meta[tag]=list(dict.fromkeys(list(meta[tag])+['Grek']))

def prepare_face(src,dest):
    font=Font.open(src);original=original_geometry(font)
    cmap={cp:g.name for g in font for cp in g.unicodes}
    assert not (set(NEW_CPS)&set(cmap)), 'Baseline already contains Greek target'
    t=WEIGHTS[font.info.openTypeOS2WeightClass]
    shapes,widths,inherited=draw_alphabet(font,t)
    for ch in UPPER+LOWER:
        name=f'uni{ord(ch):04X}'
        if ch in inherited:
            g=copy.deepcopy(font[SHARED_CAPITALS[ch]])
            g.unicodes=[ord(ch)];font.layers.defaultLayer.insertGlyph(g,name=name)
        else:write_shape(font,name,ord(ch),shapes[ch],widths[ch])
    # Assemble accents from the existing Nambli acute/dialytika, without changing
    # any Latin or Cyrillic accent. Greek capitals carry tonos to their left.
    acute=glyph_path(font['uni0301']);dia=glyph_path(font['uni0308'])
    sl=-math.tan(math.radians(font.info.italicAngle or 0))
    def shift(p,dx,dy):return transform(p,dx+sl*dy,dy)
    for ch in ACCENTED:
        nfd=unicodedata.normalize('NFD',ch);basech=nfd[0];marks=nfd[1:]
        baseglyph=font[f'uni{ord(basech):04X}'];bp=glyph_path(baseglyph);width=baseglyph.width
        if basech in UPPER and marks=='\u0301':
            bp=transform(bp,180,0);width+=180;parts=[bp,shift(acute,80-265*sl,580)]
        else:
            center=width/2-265*sl;parts=[bp]
            if '\u0308' in marks:parts.append(shift(dia,center,550 if basech in LOWER else 760))
            if '\u0301' in marks:parts.append(shift(acute,center,720 if '\u0308' in marks else 550))
        write_shape(font,f'uni{ord(ch):04X}',ord(ch),union(*parts),width,exact=True)
    # Unicode canonical equivalence: punctuation equals its common counterpart.
    for cp,source in ((0x037e,'uni003B'),(0x0387,'uni00B7'),(0x0384,'uni00B4')):
        g=copy.deepcopy(font[source]);g.unicodes=[cp];font.layers.defaultLayer.insertGlyph(g,name=f'uni{cp:04X}')
    combined=union(dia,shift(acute,0,170))
    write_shape(font,'uni0344',0x344,combined,0,exact=True)
    write_shape(font,'uni0385',0x385,shift(combined,200-265*sl,555),400,exact=True)
    # Add new bases to the existing explicit GDEF list, retaining all old classes.
    newnames=[f'uni{cp:04X}' for cp in NEW_CPS if cp!=0x344]
    fea=font.features.text.replace('languagesystem DFLT dflt;','languagesystem DFLT dflt;\nlanguagesystem grek dflt;\nlanguagesystem grek ELL;')
    fea=fea.replace('], , [',' '+' '.join(newnames)+'], , [',1)
    fea=fea.replace('], ; } GDEF;',' uni0344], ; } GDEF;',1)
    # Longest decompositions first. HarfBuzz normally also recomposes encoded NFC.
    rules=[]
    for ch in sorted(ACCENTED,key=lambda c:-len(unicodedata.normalize('NFD',c))):
        nfd=unicodedata.normalize('NFD',ch)
        rules.append('sub '+' '.join(f'uni{ord(c):04X}' for c in nfd)+' by '+f'uni{ord(ch):04X};')
    rules+=['sub uni03B9 uni0344 by uni0390;','sub uni03C5 uni0344 by uni03B0;']
    fea=fea.replace('feature ccmp {','feature ccmp {\n'+'\n'.join(rules)+'\n',1)
    # Generic acute/dialytika fallback positioning on unaccented Greek.
    mark_rules=[]
    for ch in UPPER+LOWER:
        w=widths[ch];y=760 if ch in UPPER else 550
        x=round(w/2+sl*(y-265))
        mark_rules.append(f'pos base uni{ord(ch):04X} <anchor {x} {y}> mark @TOP;')
    fea += '\nfeature mark {\n'+'\n'.join(mark_rules)+'\n} mark;\n'
    font.features.text=fea
    order=list(font.lib.get('public.glyphOrder',list(original)))
    font.lib['public.glyphOrder']=order+[f'uni{cp:04X}' for cp in NEW_CPS]
    set_version(font)
    for name,before in original.items():
        g=font[name];pen=RecordingPointPen();g.drawPoints(pen)
        assert (g.width,tuple(g.unicodes),pen.value)==before,(src.stem,name,'existing glyph modified')
    font.save(dest,overwrite=False)
    return {'face':src.stem,'existingGlyphsUnchanged':len(original),'addedCodepoints':len(NEW_CPS),'addedLetters':len(LETTER_CPS),'totalGlyphs':len(font),'totalEncoded':len(cmap)+len(NEW_CPS),'version':'1.004','italicAngle':font.info.italicAngle}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'sources/ufos')
    p.add_argument('--output',type=Path,default=ROOT/'sources/greek/ufos')
    p.add_argument('--reports',type=Path,default=ROOT/'documentation/greek-1.004')
    p.add_argument('--face',action='append')
    p.add_argument('--finish-existing',action='store_true',help='Apply bounded integer contour finishing to the separately generated Greek masters')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);a.reports.mkdir(parents=True,exist_ok=True)
    if a.finish_existing:
        import tempfile
        scratch=a.output.parent/'.tmp-save';scratch.mkdir(exist_ok=True,parents=True)
        tempfile.tempdir=str(scratch.resolve())
    inputs=sorted((a.output if a.finish_existing else a.source).glob('Nambli-*.ufo'))
    if a.face:inputs=[f for f in inputs if f.stem in a.face]
    results=[]
    for src in inputs:
        dest=a.output/src.name
        if a.finish_existing:
            font=Font.open(src);result=finish_greek(font);font.save(src,overwrite=True)
            (a.reports/(src.stem+'-finishing.json')).write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
            print(src.stem+': bounded finishing '+str(len(result))+' new glyphs',flush=True)
            continue
        if dest.exists():raise FileExistsError(dest)
        result=prepare_face(src,dest);results.append(result);print(json.dumps(result),flush=True)
    if a.finish_existing:return
    report={'status':'DRAWN_FOR_NATIVE_REVIEW','scope':'Modern Greek monotonic; not polytonic Greek','newCodepoints':[f'U+{c:04X}' for c in NEW_CPS],'letterCodepoints':[f'U+{c:04X}' for c in LETTER_CPS],'faces':results,'outlineSource':'Original Nambli drawings and Nambli-owned shared capital outlines; no Comfortaa outlines','requiresNativeGreekReview':True}
    (a.reports/'construction.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
