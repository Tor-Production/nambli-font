"""Apply the owner's three clarified requests to preserved 1.005 masters."""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import importlib
import json
from pathlib import Path
import time
from fontTools.misc.roundTools import otRound
from ufoLib2 import Font
from build_owner_refinement import record, snapshot

MODULES=('confirmed_greek','confirmed_eth')


def revise(task):
    source,output,reports=map(Path,task)
    if output.exists():raise FileExistsError(f'Refusing to overwrite {output}')
    started=time.monotonic()
    baseline=Font.open(source);font=Font.open(source)
    original={g.name:record(g) for g in baseline};modules={}
    for key in MODULES:
        before={g.name:record(g) for g in font}
        details=importlib.import_module('owner_refinement.'+key).apply(font,baseline)
        actual=sorted(g.name for g in font if g.name not in before or record(g)!=before[g.name])
        modules[key]={'actualChangedGlyphs':actual,'details':details}
    for g in font:
        for contour in g.contours:
            for point in contour.points:point.x,point.y=otRound(point.x),otRound(point.y)
    assert set(font.keys())==set(original),'Unexpected added/removed glyph'
    assert {cp:g.name for g in baseline for cp in g.unicodes}=={cp:g.name for g in font for cp in g.unicodes}
    # These shapes were already fixed or intentionally preserved.
    cmap={cp:g.name for g in font for cp in g.unicodes}
    for cp in (ord('m'),ord('n'),0x3b7,0x3ae,0x3b8,0x3ad,0xa0):
        assert record(font[cmap[cp]])==original[cmap[cp]],f'Unexpected change U+{cp:04X}'
    font.info.versionMajor=1;font.info.versionMinor=6
    for key in ('openTypeNameVersion','openTypeNameUniqueID'):
        old=getattr(font.info,key,None)
        if old:setattr(font.info,key,old.replace('1.005','1.006'))
    for row in font.info.openTypeNameRecords or []:
        if row.nameID in (3,5):row.string=row.string.replace('1.005','1.006')
    changed=sorted(n for n in original if record(font[n])!=original[n])
    unchanged=sorted(set(original)-set(changed))
    output.parent.mkdir(parents=True,exist_ok=True);font.save(output,overwrite=False)
    report={'face':source.stem,'baseline':'1.005','candidate':'1.006','modules':modules,
            'newGlyphs':[],'changedGlyphs':changed,'unchangedGlyphs':unchanged,
            'encodedCharacters':len(cmap),'totalGlyphs':len(font),
            'elapsedSeconds':round(time.monotonic()-started,2)}
    reports.mkdir(parents=True,exist_ok=True)
    (reports/(source.stem+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return {k:report[k] for k in ('face','changedGlyphs','elapsedSeconds')}


def main():
    root=Path(__file__).resolve().parents[1];p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=root/'sources/refinement-1.005/ufos-final')
    p.add_argument('--output',type=Path,default=root/'sources/refinement-1.006/ufos')
    p.add_argument('--reports',type=Path,default=root/'documentation/owner-refinement-1.006/source-revisions')
    p.add_argument('--face',action='append');p.add_argument('--workers',type=int,default=3)
    a=p.parse_args();files=sorted(a.input.glob('Nambli-*.ufo'))
    if a.face:files=[f for f in files if f.stem in a.face]
    assert len(files)==(len(a.face) if a.face else 12)
    before=snapshot(a.input);results=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        tasks=[(str(f),str(a.output/f.name),str(a.reports)) for f in files]
        for future in as_completed([pool.submit(revise,t) for t in tasks]):
            result=future.result();results.append(result);print(json.dumps(result),flush=True)
    assert snapshot(a.input)==before,'Immutable 1.005 source was changed'
    summary={'status':'PASS','baselineUnchanged':True,'baselineSHA256':hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
             'faces':sorted(results,key=lambda r:r['face'])}
    (a.reports/'source-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
