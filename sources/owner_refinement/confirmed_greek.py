"""Confirmed owner corrections to Greek alpha; all other Greek forms preserved."""
from __future__ import annotations

import re
import unicodedata as ud
import pathops

from primitives import ellipse,line
from owner_refinement.greek_marks import Editor,_arc,_union,_bounds,_record
from finalize_owner_sources import finish_glyph


def apply(font,baseline):
    before={g.name:_record(g) for g in font}
    e=Editor(font,baseline)
    # The approved Latin a supplies the circular design language. Greek alpha
    # keeps its own rightward return, drawn as a true quarter circle, without
    # the former upper stub or independently overlapping curved right stroke.
    t=e.t;cx=310.;cy=265.;outer=265.;radius=110.
    stem_x=cx+outer-t/2
    return_y=t/2+radius
    tail=_union(line([(stem_x,cy),(stem_x,return_y)],t),
                _arc(stem_x+radius,return_y,radius,180,270,t))
    alpha=_union(ellipse(cx,cy,outer,outer),tail)
    alpha=pathops.op(alpha,ellipse(cx,cy,outer-t,outer-t),
                     pathops.PathOp.DIFFERENCE,clockwise=True)
    width=round(cx+outer+radius+46)
    e.set(0x3b1,alpha,'Greek alpha uses a circular bowl and tangent circular quarter-return; upper and lower overlap bumps removed',width,True)
    base=e.name(0x3b1)
    oldbase=e.name(0x3b1,old=True)
    oldtop=_bounds(e.p(oldbase,old=True))[3]
    newtop=_bounds(e.p(base))[3]
    top=e.old_anchor(oldbase,'TOP')[1]+newtop-oldtop
    center=e.center(e.p(base))
    targets=[]
    # Actual canonical alpha derivatives only; do not reinterpret epsilon,
    # theta, Latin alpha, or a visually similar letter as Greek alpha.
    for cp,name in sorted(e.cmap.items()):
        sequence=ud.normalize('NFD',chr(cp))
        if len(sequence)>1 and sequence[0]=='α':
            parts=[e.p(base)];level=top
            for mark in sequence[1:]:
                mn=e.name(ord(mark))
                if mn not in font:raise ValueError(f'Missing canonical mark {mn}')
                parts.append(e.p(mn).transform(1,0,0,1,center,level))
                level+=e.markanchors.get((mn,'TOP'),(0,170))[1]
            e.set(cp,_union(*parts),'Canonical Greek alpha derivative inherits corrected body; existing accent geometry retained',width)
            targets.append(name)
    # General decomposed accent placement follows the corrected circular bowl.
    x=round(center+e.sl*(top-265));y=round(top)
    pattern=r'pos base\s+'+re.escape(base)+r'\s+<anchor\s+-?\d+\s+-?\d+>\s+mark\s+@TOP;'
    features,count=re.subn(pattern,f'pos base {base} <anchor {x} {y}> mark @TOP;',font.features.text)
    if not count:raise ValueError('Greek alpha TOP anchor missing')
    font.features.text=features
    affected=[base]+targets
    structural=[]
    for name in affected:
        event=finish_glyph(font[name],font)
        if event:structural.append(event)
    actual=sorted(g.name for g in font if _record(g)!=before[g.name])
    if set(actual)-set(affected):raise ValueError('Unrelated Greek glyph changed')
    preserved={f'U+{cp:04X}':_record(font[e.name(cp)])==_record(baseline[e.oldmap[cp]])
               for cp in (0x3b7,0x3ae,0x3b8,0x3ad)}
    if not all(preserved.values()):raise ValueError('Confirmed unaffected Greek forms changed')
    return {'module':'confirmed_greek','coveredRequestIds':['R004','R005'],
            'confirmation':{'alpha':'U+03AC','eta':'U+03B7'},
            'changedGlyphs':actual,'actions':e.evidence,
            'preservedGreekForms':preserved,
            'etaRequestStatus':'Already corrected in 1.005; eta and eta with tonos verified unchanged',
            'alphaTopAnchor':[x,y],'structuralRepairs':structural,
            'noAddedOvershoot':True,'unrelatedGlyphsUnchanged':True}
