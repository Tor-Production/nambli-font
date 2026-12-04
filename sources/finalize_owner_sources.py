"""Conditionally remove quantization defects from changed 1.005 UFO outlines.

The raw candidate is immutable. This stage creates a separate editable source
set and never changes a clean glyph, alters spacing/anchors/features, or
touches a glyph outside the source revision's changedGlyphs inventory.
All contours inside a structurally repaired glyph may be recompiled, subject
to the same two-unit whole-outline bound, including detached accents.
"""
from __future__ import annotations

import argparse
import copy
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
from pathlib import Path
import time

from fontTools.misc.roundTools import otRound
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPointPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from ufoLib2 import Font

from finalize_visual_outlines import (finalize_glyph, remove_zero_length_segments,
    _crossings, _topology, _boundary_distance, _simplify, _compile)
from smooth_contours import ContourPen, _polyline, _area, draw_contours

TOLERANCES = (.25, .1, .05, .01)
MINIMUM_CONTOUR_AREA = .01  # Matches the independent 1000-UPM audit threshold.


def snapshot(folder):
    return {str(p.relative_to(folder)).replace('\\','/'):
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*')) if p.is_file()}


def record(glyph):
    pen=RecordingPointPen();glyph.drawPoints(pen)
    return glyph.width,tuple(glyph.unicodes),pen.value


def glyph_metadata(glyph):
    return copy.deepcopy((glyph.width,glyph.height,glyph.unicodes,glyph.anchors,
                          glyph.guidelines,glyph.note,glyph.lib,glyph.image))


def font_metadata(font):
    return copy.deepcopy((font.info,font.lib,font.groups,font.kerning,font.features.text))


def native(glyph,font):
    pen=TTGlyphPen(None)
    if glyph.components:
        expanded=DecomposingRecordingPen(font);glyph.draw(expanded);expanded.replay(pen)
    else:glyph.draw(pen)
    result=pen.glyph()
    quantized=0
    for i,(x,y) in enumerate(result.coordinates):
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError(f'Non-finite point in {glyph.name}')
        xy=(otRound(x),otRound(y));quantized+=xy!=(x,y)
        result.coordinates[i]=xy
    return result,quantized


def contours(glyph):
    pen=ContourPen();glyph.draw(pen,None)
    return pen.contours


def crossing_counts(outlines):
    return {str(t):len(_crossings(outlines,t)) for t in TOLERANCES}


class NativeDrawable:
    def __init__(self,glyph):self.glyph=glyph
    def draw(self,pen):self.glyph.draw(pen,None)


def repair_crossings(glyph):
    """Repair crossings found at ANY screening tolerance, not only at 0.1.

    A sub-unit loop can vanish at one flattening tolerance and reappear at a
    finer one. Boolean simplification works on the curves themselves. Every
    candidate must preserve substantial topology, stay within two font units,
    and pass every screening tolerance before acceptance.
    """
    before=contours(glyph);topology=_topology(before)
    cleaned=_simplify(before)
    trials=[]
    for error in (.1,.3,.6):
        for g1 in (False,True):
            candidate,after,repairs=_compile(cleaned,g1,quad_error=error)
            crossed=crossing_counts(after)
            topo=_topology(after)
            trial={'quadraticError':error,'quantizedG1':g1,'crossings':crossed}
            trials.append(trial)
            if any(crossed.values()) or any(topology[k]!=topo[k] for k in ('substantialPositive','substantialNegative')):
                continue
            distance=_boundary_distance(before,after)['maximum']
            trial['boundaryMovement']=distance
            if distance<=2.:
                return candidate,{'changed':True,'reason':'bounded_curve_simplification',
                    'boundaryMovement':distance,'crossingsAfter':crossed,'attempts':trials}
    # Retain the existing guarded helper as a fallback; it must still satisfy
    # the stronger all-tolerance and whole-outline checks in finish_glyph.
    candidate,report=finalize_glyph(NativeDrawable(glyph),maximum_deviation=2.,minimum_angle=181.)
    report['simplificationAttempts']=trials
    return candidate,report


def finish_glyph(glyph,font):
    if any(contour.open for contour in glyph.contours):
        raise ValueError(f'Open contour in {glyph.name}; refusing automatic closure')
    # The TrueType build canonicalizes a repeated closing on-curve point.
    # Detect it in the source BEFORE conversion, so a clean native result still
    # causes the equivalent canonical representation to be stored in the UFO.
    duplicate_closures=[]
    for index,contour in enumerate(glyph.contours):
        if len(contour.points)<2:continue
        first,last=contour.points[0],contour.points[-1]
        if first.type and last.type and (first.x,first.y)==(last.x,last.y):
            duplicate_closures.append({'contour':index,'point':[first.x,first.y],
                                       'firstType':first.type,'lastType':last.type})
    raw_contours=None
    if duplicate_closures:
        pen=ContourPen()
        expanded=DecomposingRecordingPen(font);glyph.draw(expanded);expanded.replay(pen)
        raw_contours=pen.contours
        # Keep all unrelated source points verbatim. The closing segment's
        # type belongs on the first point after removing its duplicate.
        for event in duplicate_closures:
            points=glyph.contours[event['contour']].points
            points[0].type=points[-1].type
            points.pop()
    original,quantized=native(glyph,font)
    before=contours(original)
    result=original
    zero=remove_zero_length_segments(result)
    current=contours(result)
    degenerate=[i for i,c in enumerate(current)
                if abs(_area(_polyline(c,.01,3)[0]))<MINIMUM_CONTOUR_AREA]
    # A contour with zero signed area is discarded only if it has no proper
    # crossing of its own; figure-eight crossings require topology repair.
    removable=[i for i in degenerate if not any(crossing_counts([current[i]]).values())]
    if removable:
        pen=TTGlyphPen(None)
        draw_contours([c for i,c in enumerate(current) if i not in removable],pen)
        result=pen.glyph();current=contours(result)
    before_cross=crossing_counts(current)
    if not any(before_cross.values()) and not zero['changed'] and not removable and not quantized and not duplicate_closures:
        return None
    event={'glyph':glyph.name,'integerPointsRounded':quantized,
           'zeroLengthSegmentsRemoved':len(zero['removedSegments']),
           'duplicateClosingOnCurvePointsNormalized':duplicate_closures,
           'degenerateContoursRemoved':len(removable),'crossingsBefore':before_cross}
    repair=None
    if any(before_cross.values()):
        result,repair=repair_crossings(result)
        current=contours(result)
        if repair.get('boundaryMovement',float('inf'))>2.:
            raise ValueError(f'Crossing repair exceeds 2 units for {glyph.name}')
        event['repair']=repair
    after_cross=crossing_counts(current)
    if any(after_cross.values()):
        raise ValueError(f'Remaining crossings in {glyph.name}: {after_cross}')
    if any(abs(_area(_polyline(c,.01,3)[0]))<MINIMUM_CONTOUR_AREA for c in current):
        raise ValueError(f'Remaining degenerate contour in {glyph.name}')
    original_topology=_topology(before);final_topology=_topology(current)
    if any(original_topology[k]!=final_topology[k]
           for k in ('substantialPositive','substantialNegative')):
        raise ValueError(f'Substantial contour topology changed in {glyph.name}')
    changed=bool(zero['changed'] or removable or repair or quantized or duplicate_closures)
    event['representationOnlyNormalization']=bool(duplicate_closures and not (zero['changed'] or removable or repair or quantized))
    if duplicate_closures:
        event['normalizationReason']='Redundant source closing on-curve point removed without geometric movement; source and compiled TrueType representation now agree.'
    event['crossingsAfter']=after_cross
    if changed:
        boundary=_boundary_distance(raw_contours if raw_contours is not None else before,current)
        if boundary['maximum']>2.:
            raise ValueError(f'Whole-outline movement exceeds 2 units for {glyph.name}')
        event['maximumBoundaryMovement']=boundary['maximum']
        event['beforeTopology']=original_topology;event['afterTopology']=final_topology
        if not event['representationOnlyNormalization']:
            glyph.clearContours();glyph.clearComponents()
            result.drawPoints(glyph.getPointPen(),None)
    return event if changed else None


def finish_one(task):
    source,output,revision_path,report_dir=map(Path,task)
    if output.exists():raise FileExistsError(f'Refusing to overwrite final source: {output}')
    started=time.monotonic();before_files=snapshot(source)
    revision=json.loads(revision_path.read_text(encoding='utf-8'))
    font=Font.open(source)
    changed=set(revision['changedGlyphs'])
    if changed-set(font.keys()):raise ValueError('Revision inventory names missing source glyphs')
    records={g.name:record(g) for g in font}
    glyph_meta={g.name:glyph_metadata(g) for g in font}
    font_meta=font_metadata(font)
    features=font.features.text
    events=[]
    for index,name in enumerate(sorted(changed),1):
        event=finish_glyph(font[name],font)
        if event:events.append(event)
        if index%100==0:
            print(json.dumps({'face':source.stem,'stage':'structural_screen',
                              'screened':index,'total':len(changed)}),flush=True)
    actual=sorted(n for n in records if record(font[n])!=records[n])
    if set(actual)-changed:raise ValueError('An unmodified glyph was changed')
    if font.features.text!=features:raise ValueError('Features were modified')
    output.parent.mkdir(parents=True,exist_ok=True)
    font.save(output,overwrite=False)
    saved=Font.open(output)
    if font_metadata(saved)!=font_meta or any(glyph_metadata(saved[n])!=glyph_meta[n] for n in records):
        raise ValueError('Font or glyph metadata changed during finalization')
    if any(record(saved[n])!=record(font[n]) for n in records):
        raise ValueError('Saved source geometry differs from verified native geometry')
    if any(record(saved[n])!=records[n] for n in set(records)-set(actual)):
        raise ValueError('Clean glyph did not retain its exact point representation')
    if snapshot(source)!=before_files:raise ValueError('Immutable raw source changed')
    report={'status':'PASS','face':source.stem,'source':str(source),'output':str(output),
            'inputSHA256':hashlib.sha256(json.dumps(before_files,sort_keys=True).encode()).hexdigest(),
            'inputUnchanged':True,'screenedChangedGlyphs':sorted(changed),
            'untouchedGlyphCount':len(font)-len(actual),'changedGlyphs':actual,
            'maximumAllowedBoundaryMovement':2.,'crossingTolerances':list(TOLERANCES),
            'repairs':events,'featuresUnchanged':True,'metadataUnchanged':True,
            'cleanGlyphPointRepresentationUnchanged':True,
            'outlinePreservationScope':'Clean glyphs retain exact points. All contours inside a structurally repaired glyph may be recompiled within the two-unit whole-outline bound.',
            'elapsedSeconds':round(time.monotonic()-started,2)}
    report_dir.mkdir(parents=True,exist_ok=True)
    (report_dir/(source.stem+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return {k:report[k] for k in ('status','face','changedGlyphs','elapsedSeconds')}|{'screened':len(changed)}


def main():
    root=Path(__file__).resolve().parents[1]
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=root/'sources/refinement-1.005/ufos')
    parser.add_argument('--output',type=Path,default=root/'sources/refinement-1.005/ufos-final')
    parser.add_argument('--revisions',type=Path,default=root/'documentation/owner-refinement-1.005/source-revisions')
    parser.add_argument('--reports',type=Path,default=root/'documentation/owner-refinement-1.005/source-finalization')
    parser.add_argument('--face',action='append')
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    if args.input.resolve()==args.output.resolve() or args.input.resolve() in args.output.resolve().parents:
        raise ValueError('Output must be separate from the immutable raw input tree')
    files=sorted(args.input.glob('Nambli-*.ufo'))
    if args.face:files=[f for f in files if f.stem in args.face]
    if not files:raise ValueError('No input UFO sources')
    tasks=[]
    for source in files:
        revision=args.revisions/(source.stem+'.json')
        if not revision.is_file():raise ValueError(f'Raw source not complete: {revision}')
        tasks.append((str(source),str(args.output/source.name),str(revision),str(args.reports)))
    results=[];failures=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        pending={pool.submit(finish_one,t):Path(t[0]).stem for t in tasks}
        for future in as_completed(pending):
            try:
                result=future.result();results.append(result)
                print(json.dumps(result),flush=True)
            except Exception as exc:
                failure={'face':pending[future],'error':str(exc)};failures.append(failure)
                print(json.dumps({'status':'FAIL',**failure}),flush=True)
    summary={'status':'FAIL' if failures else 'PASS','rawInputUnchanged':not failures,
             'faces':sorted(results,key=lambda x:x['face']),'failures':failures,
             'scope':'Conditional structural cleanup of changed glyphs. Clean glyphs retain exact points; all contours within repaired glyphs may be recompiled within the two-unit whole-outline bound.'}
    reports=[json.loads((args.reports/(r['face']+'.json')).read_text(encoding='utf-8')) for r in results]
    summary.update(screenedGlyphInstances=sum(len(r['screenedChangedGlyphs']) for r in reports),
                   repairedGlyphInstances=sum(len(r['repairs']) for r in reports),
                   structuralRepairGlyphInstances=sum(not e.get('representationOnlyNormalization',False) for r in reports for e in r['repairs']),
                   representationOnlyNormalizedGlyphInstances=sum(e.get('representationOnlyNormalization',False) for r in reports for e in r['repairs']),
                   maximumMeasuredBoundaryMovement=max((e['maximumBoundaryMovement'] for r in reports for e in r['repairs']),default=0.),
                   allMetadataUnchanged=all(r['metadataUnchanged'] for r in reports),
                   allCleanGlyphPointsUnchanged=all(r['cleanGlyphPointRepresentationUnchanged'] for r in reports),
                   allRawSourcesUnchanged=all(r['inputUnchanged'] for r in reports))
    args.reports.mkdir(parents=True,exist_ok=True)
    (args.reports/'finalization-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    if failures:raise SystemExit(1)


if __name__=='__main__':main()
