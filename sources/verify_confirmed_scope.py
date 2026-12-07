"""Verify that the clarified pass changes only alpha/tonos alpha/eth."""
from pathlib import Path
import copy
import hashlib
import json
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from verify_greek_extension import drawing, shape
from make_owner_refinement_review import anchor_record


def gpos_with_allowed_base_coordinates_masked(font,allowed):
    """Keep all lookup/class/routing/device data; mask only permitted XY."""
    if 'GPOS' not in font:return None
    result=copy.deepcopy(font['GPOS'])
    if result.table.LookupList:
        for lookup in result.table.LookupList.Lookup:
            for raw in lookup.SubTable:
                kind,table=lookup.LookupType,raw
                if kind==9:kind,table=raw.ExtensionLookupType,raw.ExtSubTable
                if kind!=4:continue
                for name,record in zip(table.BaseCoverage.glyphs,table.BaseArray.BaseRecord):
                    if name in allowed:
                        for anchor in record.BaseAnchor:
                            if anchor is not None:anchor.XCoordinate=anchor.YCoordinate=0
    return result.compile(font)


def stable_name_records(font):
    return sorted((n.platformID,n.platEncID,n.langID,n.nameID,n.toUnicode())
                  for n in font['name'].names if n.nameID not in (3,5))

root=Path(__file__).resolve().parents[1]
before=root/'fonts/candidates/1.005-owner/ttf'
after=root/'fonts/candidates/1.006/ttf'
reports=root/'documentation/owner-refinement-1.006'
allowed_cps={0x3b1,0x3ac,0xf0}
results=[]
paths=sorted(after.glob('Nambli-*.ttf'))
assert len(paths)==12
for path in paths:
    old_path=before/path.name
    old,new=TTFont(old_path),TTFont(path)
    oc,nc=old.getBestCmap(),new.getBestCmap()
    assert oc==nc and old.getGlyphOrder()==new.getGlyphOrder()
    allowed={nc[cp] for cp in allowed_cps}
    og,ng=old.getGlyphSet(),new.getGlyphSet()
    changed=[];unchanged=[]
    for name in new.getGlyphOrder():
        same=drawing(og,name)==drawing(ng,name) and old['hmtx'][name]==new['hmtx'][name]
        (unchanged if same else changed).append(name)
    assert set(changed)==allowed,(path.name,'unexpected changed glyphs',changed)
    oa,na=anchor_record(old_path),anchor_record(path)
    anchor_changes=sorted(n for n in set(oa)|set(na) if oa.get(n)!=na.get(n))
    assert set(anchor_changes)<=allowed,(path.name,'unrelated anchor change',anchor_changes)
    assert gpos_with_allowed_base_coordinates_masked(old,allowed)==gpos_with_allowed_base_coordinates_masked(new,allowed),(path.name,'unrelated GPOS structure or values changed')
    assert old['head'].unitsPerEm==new['head'].unitsPerEm,(path.name,'unitsPerEm')
    preserved_metrics={}
    for tag,fields in {'hhea':('ascent','descent','lineGap','caretSlopeRise','caretSlopeRun','caretOffset'),
                       'OS/2':('sTypoAscender','sTypoDescender','sTypoLineGap','usWinAscent','usWinDescent',
                               'sxHeight','sCapHeight','usWeightClass','usWidthClass','fsSelection')}.items():
        preserved_metrics[tag]={}
        for field in fields:
            value=getattr(old[tag],field,None)
            assert value==getattr(new[tag],field,None),(path.name,tag,field)
            preserved_metrics[tag][field]=value
    assert round(new['head'].fontRevision,3)==1.006,(path.name,'head version',new['head'].fontRevision)
    version_records=[n.toUnicode() for n in new['name'].names if n.nameID==5]
    unique_records=[n.toUnicode() for n in new['name'].names if n.nameID==3]
    assert version_records and all('1.006' in s for s in version_records),(path.name,'name version',version_records)
    assert unique_records and all('1.006' in s for s in unique_records),(path.name,'unique ID version',unique_records)
    assert stable_name_records(old)==stable_name_records(new),(path.name,'localized/nonversion name metadata')
    unchanged_tables=[]
    for tag in ('cmap','GSUB','GDEF','kern','STAT','meta'):
        if tag in old or tag in new:
            assert tag in old and tag in new and old[tag].compile(old)==new[tag].compile(new),(path.name,tag)
            unchanged_tables.append(tag)
    for cp in (0x3b7,0x3ae,0x3b8,0x3ad,0xa0,ord('m'),ord('n')):
        assert nc[cp] in unchanged,(path.name,f'U+{cp:04X}')
    raw=path.read_bytes();names=new.getGlyphOrder()
    assert shape(raw,'ά','el',names)==shape(raw,'α\u0301','el',names)
    eth_probes=[]
    for mark in ('\u030D','\u0301'):
        readings=[]
        for f,p,gs in ((old,old_path,og),(new,path,ng)):
            rows=shape(p.read_bytes(),'ð'+mark,'en',f.getGlyphOrder())
            assert len(rows)==2 and rows[1][1]==0,(path.name,'eth attachment',rows)
            basepen,markpen=BoundsPen(gs),BoundsPen(gs)
            gs[rows[0][0]].draw(basepen);gs[rows[1][0]].draw(markpen)
            gap=markpen.bounds[1]+rows[1][4]-basepen.bounds[3]-rows[0][4]
            readings.append({'shaping':rows,'verticalInkGap':gap})
        assert readings[1]['verticalInkGap']>=0
        assert abs(readings[1]['verticalInkGap']-readings[0]['verticalInkGap'])<=0.51,(path.name,mark,readings)
        assert [r[:3] for r in readings[0]['shaping']]==[r[:3] for r in readings[1]['shaping']]
        eth_probes.append({'text':'ð'+mark,'before':readings[0],'after':readings[1]})
    for nid in (0,1,2,4,6,8,9,11,13,14,16,17):
        assert old['name'].getDebugName(nid)==new['name'].getDebugName(nid),(path.name,nid)
    results.append({'face':path.stem,'changedGlyphs':changed,'unchangedGlyphs':len(unchanged),
        'changedAnchors':anchor_changes,'preservedTables':unchanged_tables,'ethAboveMarkChecks':eth_probes,
        'fullGposStructurePreservedExceptAllowedBaseCoordinates':True,
        'preservedGlobalMetrics':preserved_metrics,'versionNameRecords':version_records,
        'sha256':hashlib.sha256(raw).hexdigest(),'status':'PASS'})
    old.close();new.close()
report={'status':'PASS','baseline':'1.005','candidate':'1.006','faces':results,
        'allowedChangedUnicode':['U+00F0','U+03AC','U+03B1'],
        'etaAndEtaTonosPreserved':True,'allOtherOutlinesAndMetricsPreserved':True}
reports.mkdir(parents=True,exist_ok=True)
(reports/'scope-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'status':'PASS','faces':len(results),'changedGlyphsPerFace':3}),flush=True)
