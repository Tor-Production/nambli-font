"""Exact before/after/Comfortaa atlas and a verified unchanged-glyph inventory."""
from __future__ import annotations
import argparse
import csv
import hashlib
import html
import json
from pathlib import Path
import shutil
import unicodedata as ud

from fontTools.ttLib import TTFont
from make_comfortaa_comparison import read_font, script_for


def dump(path, value, prefix=''):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(prefix+json.dumps(value,ensure_ascii=False,separators=(',',':'))+
                    (';' if prefix else '\n'),encoding='utf-8')


def anchor_record(path):
    """Semantic attachment positions per glyph, independent of lookup indices."""
    f=TTFont(path); result={}
    def save(name,kind,anchors):
        values=[None if a is None else [a.XCoordinate,a.YCoordinate] for a in anchors]
        result.setdefault(name,[]).append([kind,values])
    if 'GPOS' in f and f['GPOS'].table.LookupList:
        for lookup in f['GPOS'].table.LookupList.Lookup:
            for raw in lookup.SubTable:
                typ=lookup.LookupType; table=raw
                if typ==9:typ=raw.ExtensionLookupType;table=raw.ExtSubTable
                if typ==4:
                    for name,rec in zip(table.MarkCoverage.glyphs,table.MarkArray.MarkRecord):
                        save(name,'mark',[rec.MarkAnchor])
                    for name,rec in zip(table.BaseCoverage.glyphs,table.BaseArray.BaseRecord):
                        save(name,'base',rec.BaseAnchor)
                elif typ==6:
                    for name,rec in zip(table.Mark1Coverage.glyphs,table.Mark1Array.MarkRecord):
                        save(name,'mark1',[rec.MarkAnchor])
                    for name,rec in zip(table.Mark2Coverage.glyphs,table.Mark2Array.Mark2Record):
                        save(name,'mark2',rec.Mark2Anchor)
    f.close()
    return {n:sorted(v,key=lambda x:json.dumps(x,sort_keys=True)) for n,v in result.items()}


def reason_map(report_dir):
    result={}
    for path in sorted(report_dir.glob('Nambli-*.json')):
        data=json.loads(path.read_text(encoding='utf-8'))
        per={}
        for module,detail in data.get('modules',{}).items():
            for name in detail.get('actualChangedGlyphs',[]):per.setdefault(name,[]).append(module)
        result[path.stem]=per
    return result


def changed(old,new,oldanchors,newanchors):
    if old is None and new is None:return 'unchanged'
    if old is None:return 'added'
    if new is None:return 'removed'
    if any(old.get(k)!=new.get(k) for k in ('d','p','e','b')):return 'outline'
    if any(old.get(k)!=new.get(k) for k in ('w','lsb')):return 'metrics'
    if oldanchors!=newanchors:return 'positioning'
    return 'unchanged'


def build(a):
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'fonts').mkdir(exist_ok=True)
    metas=[];data={};anchors={};face_sources={}
    for family,directory in [('Before',a.before),('After',a.after),('Comfortaa',a.comfortaa/'static')]:
        paths=sorted(directory.glob('Nambli-*.ttf' if family!='Comfortaa' else '*.ttf'))
        for path in paths:
            meta,glyphs=read_font(path,family)
            f=TTFont(path)
            for name,g in glyphs.items():g['lsb']=f['hmtx'][name][1]
            f.close()
            key=meta['id'];meta['file']=key+'-'+path.name
            shutil.copy2(path,a.output/'fonts'/meta['file'])
            metas.append(meta);data[key]=glyphs;anchors[key]=anchor_record(path)
            for name,g in glyphs.items():g['a']=anchors[key].get(name,[])
            face_sources[key]=path
            dump(a.output/'data'/(key+'.js'),glyphs,
                 'window.REVISION_GLYPHS=window.REVISION_GLYPHS||{};window.REVISION_GLYPHS['+json.dumps(key)+']=')
    before=sorted([m for m in metas if m['family']=='Before'],key=lambda m:(m['weight'],m['italic']))
    after=sorted([m for m in metas if m['family']=='After'],key=lambda m:(m['weight'],m['italic']))
    comfortaa=sorted([m for m in metas if m['family']=='Comfortaa'],key=lambda m:m['weight'])
    assert len(before)==len(after)==12 and len(comfortaa)==5
    previous={};previous_meta=[];previous_version=None
    if a.previous_candidate:
        for path in sorted(a.previous_candidate.glob('Nambli-*.ttf')):
            meta,glyphs=read_font(path,'Previous')
            with TTFont(path) as f:
                for name,g in glyphs.items():g['lsb']=f['hmtx'][name][1]
                meta['revision']=f'{f["head"].fontRevision:.3f}'
            key=(meta['weight'],meta['italic'])
            assert key not in previous, f'Duplicate previous face: {key}'
            attachment=anchor_record(path)
            meta['file']=meta['id']+'-'+path.name
            shutil.copy2(path,a.output/'fonts'/meta['file'])
            for name,g in glyphs.items():g['a']=attachment.get(name,[])
            dump(a.output/'data'/(meta['id']+'.js'),glyphs,
                 'window.REVISION_GLYPHS=window.REVISION_GLYPHS||{};window.REVISION_GLYPHS['+json.dumps(meta['id'])+']=')
            previous[key]=(meta,glyphs,attachment);previous_meta.append(meta)
        expected={(m['weight'],m['italic']) for m in after}
        assert set(previous)==expected, 'Previous candidate must contain the same twelve styles'
        versions={m['revision'] for m in previous_meta}
        assert len(versions)==1, f'Mixed previous candidate versions: {versions}'
        previous_version=next(iter(versions))
    pairs=[]
    for n in after:
        old=next(m for m in before if (m['weight'],m['italic'])==(n['weight'],n['italic']))
        pairs.append({'id':n['id'],'before':old['id'],'after':n['id'],'weight':n['weight'],
                      'italic':n['italic'],'style':n['style']})
    cps=sorted(set().union(*(set(map(int,m['cmap'])) for m in before+after)))
    unencoded=sorted(set().union(*(set(m['unencoded']) for m in before+after)))
    reasons=reason_map(a.reports)
    records=[]
    for cp,name in [(cp,None) for cp in cps]+[(None,n) for n in unencoded]:
        row={'key':f'U+{cp:04X}' if cp is not None else 'glyph:'+name,
             'cp':cp,'glyph':name,'character':chr(cp) if cp is not None else '',
             'name':ud.name(chr(cp),'UNNAMED') if cp is not None else name,
             'script':script_for(cp) if cp is not None else 'Внутрішні гліфи',
             'faces':{}}
        for pair in pairs:
            bm=next(m for m in before if m['id']==pair['before'])
            nm=next(m for m in after if m['id']==pair['after'])
            bn=bm['cmap'].get(str(cp)) if cp is not None else name
            nn=nm['cmap'].get(str(cp)) if cp is not None else name
            bg=data[bm['id']].get(bn);ng=data[nm['id']].get(nn)
            state=changed(bg,ng,anchors[bm['id']].get(bn,[]),anchors[nm['id']].get(nn,[]))
            row['faces'][pair['id']]={'status':state,'before':bn,'after':nn,
                'modules':reasons.get(face_sources[nm['id']].stem,{}).get(nn,[])}
            if previous:
                pm,pg,pa=previous[(pair['weight'],pair['italic'])]
                pn=pm['cmap'].get(str(cp)) if cp is not None else name
                row['faces'][pair['id']]['previous']=pn
                row['faces'][pair['id']]['latestStatus']=changed(pg.get(pn),ng,pa.get(pn,[]),anchors[nm['id']].get(nn,[]))
        states=[x['status'] for x in row['faces'].values()]
        row['status']='unchanged' if all(s=='unchanged' for s in states) else ('added' if all(s=='added' for s in states) else 'changed')
        if previous:row['latestChanged']=any(x['latestStatus']!='unchanged' for x in row['faces'].values())
        records.append(row)
    counts={k:sum(r['status']==k for r in records if r['cp'] is not None) for k in ('changed','added','unchanged')}
    counts['unencodedChanged']=sum(r['status']!='unchanged' for r in records if r['cp'] is None)
    matrix=json.loads(a.matrix.read_text(encoding='utf-8')) if a.matrix.exists() else {}
    index={'date':'2026-12-04','baseline':a.baseline_version,'candidate':a.candidate_version,
           'title':f'Nambli {a.candidate_version} — перевірка правок',
           'archiveName':f'Nambli-{a.candidate_version}-Review.zip','faces':metas,'pairs':pairs,
           'comfortaa':comfortaa,'records':records,'counts':counts,'requests':matrix,
           'definition':'Unchanged means exact compiled outline, advance/left bearing, and mark/base attachment positions in all twelve faces. Contextual alternates without Unicode are listed separately.','browserVerification':'Static checks and actual-font raster inspection only; local-file browser automation was denied by tool policy.'}
    if previous:
        index['previousCandidate']={'version':previous_version,'faces':previous_meta,
          'changedUnicode':sum(r['latestChanged'] for r in records if r['cp'] is not None),
          'changedUnencoded':sum(r['latestChanged'] for r in records if r['cp'] is None),
          'definition':'Exact compiled outline, advance/left bearing, and mark/base attachment difference from the previous candidate, independently of the original baseline partition.'}
    dump(a.output/'change-manifest.json',index)
    dump(a.output/'data'/'index.js',index,'window.REVISION_INDEX=')
    css='\n'.join("@font-face{font-family:'"+m['id']+"';src:url('fonts/"+m['file']+"');font-synthesis:none;}" for m in metas+previous_meta)
    template=(Path(__file__).parent/'owner_refinement/review_template.html').read_text(encoding='utf-8')
    for mode,file in [('changed','Nambli-Corrected-Comparison.html'),('unchanged','Nambli-Unchanged.html')]:
        page=template.replace('__MODE__',mode).replace('__FONT_STYLES__',css)
        page=page.replace('__BASELINE_VERSION__',html.escape(a.baseline_version)).replace('__CANDIDATE_VERSION__',html.escape(a.candidate_version))
        (a.output/file).write_text(page,encoding='utf-8')
    for file in ('review.css','review.js'):
        shutil.copy2(Path(__file__).parent/'owner_refinement'/file,a.output/file)
    for family,path in [('Nambli',a.after.parent/'OFL.txt'),('Comfortaa',a.comfortaa/'OFL.txt')]:
        shutil.copy2(path,a.output/'fonts'/(family+'-OFL.txt'))
    for status,file in [('unchanged','Nambli-Unchanged.csv'),('changed','Nambli-Changed.csv')]:
        with (a.output/file).open('w',encoding='utf-8-sig',newline='') as out:
            writer=csv.writer(out);header=['Unicode_or_glyph','character','name','status','changed_styles','unchanged_styles']
            if previous:header+=['previous_candidate','latest_changed_styles']
            writer.writerow(header)
            for r in records:
                if (r['status']=='unchanged') != (status=='unchanged'):continue
                modified=[p['style'] for p in pairs if r['faces'][p['id']]['status']!='unchanged']
                same=[p['style'] for p in pairs if r['faces'][p['id']]['status']=='unchanged']
                values=[r['key'],r['character'],r['name'],r['status'],'; '.join(modified),'; '.join(same)]
                if previous:values+=[previous_version,'; '.join(p['style'] for p in pairs if r['faces'][p['id']]['latestStatus']!='unchanged')]
                writer.writerow(values)
    print(json.dumps({'output':str(a.output),'counts':counts,'faces':len(metas)}),flush=True)


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before',type=Path,default=root/'fonts/candidates/1.004-greek/ttf')
    p.add_argument('--baseline-version',default='1.004')
    p.add_argument('--candidate-version',default='1.005')
    p.add_argument('--previous-candidate',type=Path,help='Optional previous candidate TTF directory, used only for the latest-changes annotation/filter')
    p.add_argument('--after',type=Path,default=root/'fonts/candidates/1.005-owner/ttf')
    p.add_argument('--comfortaa',type=Path,default=Path('Comfortaa'))
    p.add_argument('--reports',type=Path,default=root/'documentation/owner-refinement-1.005/source-revisions')
    p.add_argument('--matrix',type=Path,default=root/'documentation/owner-refinement-1.005/request-matrix.json')
    p.add_argument('--output',type=Path,default=root/'documentation/owner-refinement-1.005/review')
    build(p.parse_args())
