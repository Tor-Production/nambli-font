"""Check the delivered atlas references, inventories and real-font identities."""
import csv
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from fontTools.ttLib import TTFont

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--review-dir',type=Path,default=root/'documentation/owner-refinement-1.005/review')
args=parser.parse_args()
folder=args.review_dir
data=json.loads((folder/'change-manifest.json').read_text(encoding='utf-8'))
assert len(data['pairs'])==12 and len(data['faces'])==29
records={r['key']:r for r in data['records']};assert len(records)==len(data['records'])
csv_sets={}
for kind in ('Changed','Unchanged'):
    with (folder/f'Nambli-{kind}.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    csv_sets[kind]={r['Unicode_or_glyph'] for r in rows}
    assert len(csv_sets[kind])==len(rows)
assert not csv_sets['Changed'] & csv_sets['Unchanged']
assert csv_sets['Changed'] | csv_sets['Unchanged']==set(records)
assert csv_sets['Unchanged']=={k for k,v in records.items() if all(x['status']=='unchanged' for x in v['faces'].values())}
assert all(len(r['faces'])==12 for r in records.values())
for status in ('added','changed','unchanged'):
    assert sum(r['status']==status for r in records.values() if r['cp'] is not None)==data['counts'][status]
assert len({(p['weight'],p['italic']) for p in data['pairs']})==12
assert data.get('archiveName',f'Nambli-{data["candidate"]}-Review.zip')==f'Nambli-{data["candidate"]}-Review.zip'
previous=data.get('previousCandidate')
if previous:
    assert len(previous['faces'])==12
    assert {(m['weight'],m['italic']) for m in previous['faces']}=={(p['weight'],p['italic']) for p in data['pairs']}
    for r in records.values():
        assert all(x['latestStatus'] in {'unchanged','outline','metrics','positioning','added','removed'} for x in r['faces'].values())
        assert r['latestChanged']==any(x['latestStatus']!='unchanged' for x in r['faces'].values())
    assert previous['changedUnicode']==sum(r['latestChanged'] for r in records.values() if r['cp'] is not None)
    assert previous['changedUnencoded']==sum(r['latestChanged'] for r in records.values() if r['cp'] is None)
font_checks=[]
for meta in data['faces']+(previous['faces'] if previous else []):
    path=folder/'fonts'/meta['file'];assert path.is_file()
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['sha256']
    font=TTFont(path)
    expected=float(data['baseline']) if meta['family']=='Before' else float(data['candidate']) if meta['family']=='After' else float(previous['version']) if meta['family']=='Previous' else float(re.search(r'\d+\.\d+',meta['version']).group())
    assert round(font['head'].fontRevision,3)==expected,(meta['id'],font['head'].fontRevision)
    if meta['family']=='Comfortaa':assert not meta['italic'] and 300<=meta['weight']<=700
    assert len(font.getBestCmap())==meta['encodedCharacters']
    assert {str(cp):name for cp,name in font.getBestCmap().items()}==meta['cmap']
    js=(folder/'data'/(meta['id']+'.js')).read_text(encoding='utf-8')
    prefix='window.REVISION_GLYPHS['+json.dumps(meta['id'])+']='
    glyphs=json.loads(js.split(prefix,1)[1].rstrip(';\n'))
    assert set(glyphs)==set(font.getGlyphOrder())
    assert all(glyphs[n]['w']==font['hmtx'][n][0] for n in glyphs)
    font_checks.append(meta['id']);font.close()

class References(HTMLParser):
    def __init__(self):super().__init__();self.references=[];self.ids=[]
    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        if 'id' in values:self.ids.append(values['id'])
        for name in ('src','href'):
            if name in values:self.references.append(values[name])

for file in ('Nambli-Corrected-Comparison.html','Nambli-Unchanged.html'):
    text=(folder/file).read_text(encoding='utf-8');p=References();p.feed(text)
    assert len(p.ids)==len(set(p.ids)), 'Duplicate element ids'
    assert not any(token in text for token in ('__MODE__','__FONT_STYLES__','__BASELINE_VERSION__','__CANDIDATE_VERSION__'))
    assert f'<title>Nambli {data["candidate"]} — перевірка правок</title>' in text
    assert f'Nambli · {data["baseline"]} → {data["candidate"]}' in text
    for href in p.references+re.findall(r"url\('([^']+)'\)",text):
        if href.startswith(('https:','http:','#')):continue
        assert (folder/href).is_file(),(file,href)
    assert all(i in p.ids for i in ('face','peer','scope','grid','inspector','canvas','requirements'))
report={'status':'PASS','faceFilesVerified':font_checks,'glyphRecords':len(records),
        'changedCSVRows':len(csv_sets['Changed']),'unchangedCSVRows':len(csv_sets['Unchanged']),
        'baseline':data['baseline'],'candidate':data['candidate'],
        'previousCandidate':previous['version'] if previous else None,
        'latestChangedUnicode':previous['changedUnicode'] if previous else None,
        'counts':data['counts'],'requestSummary':data['requests'].get('summary'),
        'browserScope':'Static asset, metadata and inventory verification; interactive DOM-stub checks are reported separately.'}
(folder.parent/'review-assets-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report),flush=True)
