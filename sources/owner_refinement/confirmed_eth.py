# Copyright 2026 The Nambli Project Authors
# SPDX-License-Identifier: OFL-1.1
"""Confirmed R030: eth's raised bar, normal to its own curved neck.

Rebuild from Nambli's original o and original optical.py neck, without the
former low bar. Compute the crossing normal after italic shear. This pass
does not mutate its baseline or publish source files.
"""
from __future__ import annotations

import math
import re

import pathops
from fontTools.misc.roundTools import otRound
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from primitives import line, stroke
from outline_polish import polish
from finalize_visual_outlines import remove_zero_length_segments
from owner_refinement.letter_bodies import STEMS, combine, geometry, recording


def _cubic(points, u):
    a, b, c, d = [complex(*p) for p in points]
    p = (1-u)**3*a + 3*(1-u)**2*u*b + 3*(1-u)*u*u*c + u**3*d
    v = 3*((1-u)**2*(b-a) + 2*(1-u)*u*(c-b) + u*u*(d-c))
    return p, v


def apply(font, baseline):
    cmap = {cp:g.name for g in font for cp in g.unicodes}
    name = cmap[0xF0]
    nominal = STEMS[font.info.openTypeOS2WeightClass]
    shear = -math.tan(math.radians(font.info.italicAngle or 0))
    target = nominal / math.cos(math.atan(shear))
    bowl = geometry(baseline[cmap[0x6F]])
    upright_bowl = bowl.transform(1, 0, -shear, 1, 265*shear, 0)
    right = upright_bowl.bounds[2] - target/2
    neck_points = [(right,265), (right+18,484), (318,617), (169,683)]
    neck = stroke([('moveTo',neck_points[0]),
                   ('cubicTo',tuple(v for p in neck_points[1:] for v in p))],
                  112*target/132)
    unbarred = combine(upright_bowl, neck)
    if shear:
        unbarred = unbarred.transform(1,0,shear,1,-265*shear,0)
    crossing, tangent = _cubic(neck_points, .90)
    crossing = complex(crossing.real+shear*(crossing.imag-265), crossing.imag)
    tangent = complex(tangent.real+shear*tangent.imag, tangent.imag)
    normal = complex(tangent.imag,-tangent.real) / abs(tangent)
    half_length = 90.
    width = nominal*.64
    endpoints = [crossing-normal*half_length, crossing+normal*half_length]
    bar = line([(p.real,p.imag) for p in endpoints],width)
    if pathops.op(bar,bowl,pathops.PathOp.INTERSECTION).area > .01:
        raise ValueError('Raised eth bar collides with its bowl')
    result = combine(unbarred,bar)
    result,_ = polish(result,distance=3.,minimum_angle=10)
    pen = TTGlyphPen(None)
    result.draw(Cu2QuPen(pen,max_err=.15,all_quadratic=True))
    native = pen.glyph()
    for i,(x,y) in enumerate(native.coordinates):
        native.coordinates[i] = (otRound(x),otRound(y))
    remove_zero_length_segments(native)
    old = font[name]
    signature = (old.width,recording(old))
    aliases = [g.name for g in font if g.name!=name and
               g.width==signature[0] and recording(g)==signature[1]]
    previous_bounds = {}
    for n in [name,*aliases]:
        bp=BoundsPen(font);font[n].draw(bp);previous_bounds[n]=bp.bounds
    for n in [name,*aliases]:
        glyph = font[n]
        glyph.clearContours();glyph.clearComponents()
        native.drawPoints(glyph.getPointPen(),None)
    anchor_changes=[]
    for n in [name,*aliases]:
        bp=BoundsPen(font);font[n].draw(bp)
        delta_y=bp.bounds[3]-previous_bounds[n][3]
        pattern=(r'(pos base\s+'+re.escape(n)+
                 r'\s+<anchor\s+)(-?\d+)\s+(-?\d+)(>\s+mark\s+@TOP;)')
        def update_top(match):
            old_x,old_y=int(match[2]),int(match[3])
            new_y=otRound(old_y+delta_y)
            new_x=otRound(old_x+shear*(new_y-old_y))
            anchor_changes.append({'glyph':n,'class':'TOP','before':[old_x,old_y],
                'after':[new_x,new_y],'oldInkTop':previous_bounds[n][3],
                'newInkTop':bp.bounds[3],'oldGap':old_y-previous_bounds[n][3],
                'newGap':new_y-bp.bounds[3]})
            return match[1]+str(new_x)+' '+str(new_y)+match[4]
        font.features.text,count=re.subn(pattern,update_top,font.features.text)
        if n==name and count!=1:
            raise ValueError('Expected exactly one explicit eth TOP anchor')
        for anchor in font[n].anchors:
            if anchor.name in {'top','TOP'}:
                old_y=anchor.y;anchor.y=otRound(old_y+delta_y)
                anchor.x=otRound(anchor.x+shear*(anchor.y-old_y))
    return {
        'coveredRequestIds':['R030'],
        'changedGlyphs':sorted([name,*aliases]),
        'reasons':{n:'Eth bar raised above the circular bowl and perpendicular to the neck tangent in the actual roman/italic outline' for n in [name,*aliases]},
        'exactPriorAliases':aliases,
        'advanceWidthsPreserved':True,
        'otherAnchorClassesPreserved':True,
        'topAnchorChanges':anchor_changes,
        'bar':{'crossing':[crossing.real,crossing.imag],
               'endpoints':[[p.real,p.imag] for p in endpoints],
               'width':width,'neckParameter':.90,
               'perpendicularDotProduct':normal.real*tangent.real+normal.imag*tangent.imag,
               'bowlOverlapArea':0.},
        'construction':'Original Nambli o and original eth cubic neck; old crossbar omitted before the raised perpendicular bar is constructed.'
    }
