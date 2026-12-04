"""Independent repertoire, normalization, metrics and outline screen for 1.005.

Curvature flags are review leads, not evidence that every flagged corner is bad.
Existing baseline flags are distinguished from newly introduced structural errors.
"""
from __future__ import annotations
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
import hashlib
import json
from pathlib import Path
import unicodedata as ud

from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from audit_visual_quality import EdgePen, audit_contours
from verify_greek_extension import drawing, shape, GREEK, GREEK_PROOFS

ADDITIONS = set(int(x, 16) for x in '''00BC 00BD 00BE 03CF 03D7 201B 2030 203C
20A1 20A7 20A3 20A4 20A6 20A9 20AB 20AD 20AE 20B1 20B2 20B5 20B8 20B9 20BA
20BC 20BD 215B 215C 215D 215E'''.split())
STRUCTURAL = {'open_contour', 'non_finite_coordinate', 'zero_area_contour',
              'zero_length_segment', 'disconnected_segments', 'flattened_proper_crossing'}


def glyph_audit(gs, name, upm):
    pen = EdgePen(gs)
    gs[name].draw(pen)
    return audit_contours(pen.contours, pen.open_contours, upm)


def check_face(task, expected_version=1.005, additions=ADDITIONS):
    old_path, new_path = map(Path, task)
    old, new = TTFont(old_path), TTFont(new_path)
    og, ng = old.getGlyphSet(), new.getGlyphSet()
    oc, nc = old.getBestCmap(), new.getBestCmap()
    oo, no = old.getGlyphOrder(), new.getGlyphOrder()
    obr, nbr = old_path.read_bytes(), new_path.read_bytes()
    errors, normalization, old_normalization, flags, unchanged = [], [], [], {}, []
    if any(nc.get(cp) != name for cp, name in oc.items()): errors.append('Old cmap mapping lost')
    if set(oo) - set(no): errors.append('Old glyph removed')
    if set(nc) - set(oc) != additions: errors.append('Unexpected new Unicode set')
    if round(new['head'].fontRevision, 3) != expected_version: errors.append('Incorrect font revision')
    for name in ('m','n'):
        if drawing(og,name)!=drawing(ng,name) or old['hmtx'][name]!=new['hmtx'][name]:
            errors.append('Signature body/spacing changed: '+name)
    for tag, keys in {'head':['unitsPerEm'], 'hhea':['ascent','descent','lineGap'],
                      'OS/2':['sTypoAscender','sTypoDescender','sTypoLineGap',
                              'usWinAscent','usWinDescent','usWeightClass']}.items():
        for key in keys:
            if getattr(old[tag],key) != getattr(new[tag],key): errors.append(f'Unexpected {tag}.{key} change')
    changed = []
    for name in no:
        out = drawing(ng, name)
        if name in og and out == drawing(og, name) and new['hmtx'][name] == old['hmtx'][name]:
            unchanged.append(name)
            continue
        changed.append(name)
        if name in set(nc[cp] for cp in additions) and not out: errors.append('Empty added glyph: '+name)
        au = glyph_audit(ng, name, new['head'].unitsPerEm)
        if au['flags']:
            previous = glyph_audit(og,name,old['head'].unitsPerEm)['flags'] if name in og else []
            flags[name] = {'flags': au['flags'], 'baselineCounts':dict(Counter(f['kind'] for f in previous))}
        glyph = new['glyf'][name]
        if hasattr(glyph,'yMax') and (glyph.yMax > new['OS/2'].usWinAscent or glyph.yMin < -new['OS/2'].usWinDescent):
            errors.append('Windows vertical metrics clip '+name)
    ntests = 0
    for cp in sorted(nc):
        s = chr(cp); nfd = ud.normalize('NFD',s)
        if nfd == s or not all(ord(c) in nc for c in nfd): continue
        lang = 'el' if 'GREEK' in ud.name(s,'') else 'uk' if 'CYRILLIC' in ud.name(s,'') else 'en'
        ntests += 1
        a, b = shape(nbr,s,lang,no), shape(nbr,nfd,lang,no)
        if a != b:
            row = {'codepoint':f'U+{cp:04X}', 'NFC':a, 'NFD':b}
            if cp in oc and all(ord(c) in oc for c in nfd) and shape(obr,s,lang,oo) != shape(obr,nfd,lang,oo):
                old_normalization.append(row)
            else: normalization.append(row)
    if normalization: errors.append('New NFC/NFD shaping discrepancies')
    for text in GREEK_PROOFS + ['Ϗϗ', '₴ ₽ € ¥ £', 'Ľ ľ ď ť Ą ą Ę ę Į į Ķ ķ Ų ų',
                                  '½ ¼ ¾ ⅛ ⅜ ⅝ ⅞ ‰ ‼', 'Україна Яя Вв Дд Нн Њњ']:
        for normalized in [text,ud.normalize('NFD',text)]:
            result=shape(nbr,normalized,'el' if any(c in GREEK for c in text) else 'uk',no)
            if any(row[0]=='.notdef' for row in result): errors.append('Missing shaped glyph: '+text)
    # These pairs have no encoded NFC form. They therefore exercise GPOS,
    # instead of silently substituting an already composed glyph.
    attachment_probes=[]
    for basechar in 'OCGRJl':
        text=basechar+'\u030D';rows=shape(nbr,text,'en',no)
        probe={'text':text,'shaping':rows}
        if len(rows)!=2 or rows[-1][0]!=nc[0x030D] or rows[-1][1]!=0:
            errors.append('Unrecomposable mark not attached correctly: '+text)
        else:
            bp=BoundsPen(ng);ng[rows[0][0]].draw(bp)
            mp=BoundsPen(ng);ng[rows[1][0]].draw(mp)
            gap=mp.bounds[1]+rows[1][4]-bp.bounds[3]-rows[0][4]
            probe['verticalInkGap']=gap
            probe['markOriginX']=rows[0][1]+rows[1][3]
            if gap<0:errors.append('Unrecomposable above mark collides: '+text)
        attachment_probes.append(probe)
    counts=Counter(f['kind'] for row in flags.values() for f in row['flags'])
    structural={n:[f for f in row['flags'] if f['kind'] in STRUCTURAL] for n,row in flags.items()}
    structural={n:items for n,items in structural.items() if items}
    report={'face':new_path.stem,'sha256':hashlib.sha256(nbr).hexdigest(),
            'encodedCharacters':len(nc),'glyphs':len(no),'addedCodepoints':[f'U+{cp:04X}' for cp in sorted(set(nc)-set(oc))],
            'changedOutlineOrMetrics':changed,'unchangedOutlineAndMetrics':unchanged,
            'normalizationComparisons':ntests,'newNormalizationDiscrepancies':normalization,
            'existingNormalizationDiscrepancies':old_normalization,'unrecomposableMarkProbes':attachment_probes,'outlineReviewCounts':dict(counts),
            'structuralReview':structural,'outlineReview':flags,'failures':errors}
    report['status']='FAIL' if errors else 'REVIEW' if structural else 'PASS'
    old.close();new.close()
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before',required=True,type=Path);p.add_argument('--after',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path);p.add_argument('--workers',type=int,default=3)
    p.add_argument('--expected-faces',type=int,default=12)
    p.add_argument('--expected-version',type=float,default=1.005)
    p.add_argument('--no-new-characters',action='store_true')
    a=p.parse_args();files=sorted(a.after.glob('Nambli-*.ttf'))
    if len(files)!=a.expected_faces:raise ValueError(f'Expected {a.expected_faces} faces, found {len(files)}')
    if a.expected_faces==12 and {p.name for p in files}!={p.name for p in a.before.glob('Nambli-*.ttf')}:
        raise ValueError('Final candidate style set differs from baseline')
    tasks=[(str(a.before/f.name),str(f)) for f in files]
    result=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        check=partial(check_face,expected_version=a.expected_version,additions=set() if a.no_new_characters else ADDITIONS)
        for future in as_completed([pool.submit(check,t) for t in tasks]):
            r=future.result();result.append(r)
            print(json.dumps({k:r[k] for k in ['face','status','encodedCharacters','glyphs','outlineReviewCounts','failures']}),flush=True)
    report={'status':'FAIL' if any(r['status']=='FAIL' for r in result) else 'REVIEW' if any(r['status']=='REVIEW' for r in result) else 'PASS',
            'scope':'Preserved repertoire, expected additions, normalization, vertical clipping and changed-outline screening. Curvature and flattened crossing leads need inspection; this is not Google Fonts acceptance.',
            'faces':sorted(result,key=lambda r:r['face'])}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    raise SystemExit(1 if report['status']=='FAIL' else 0)


if __name__=='__main__':main()
