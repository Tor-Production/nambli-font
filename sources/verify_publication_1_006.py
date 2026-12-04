"""Verify adopted source hashes, final font identity, archives and review assets."""
from pathlib import Path
import hashlib
import json
import zipfile
from fontTools.ttLib import TTFont

root=Path(__file__).resolve().parents[1]
docs=root/'documentation/publication-1.006'
adoption=json.loads((docs/'adopted-source-manifest.json').read_text(encoding='utf-8'))
sources=root/'sources/ufos'
actual={p.relative_to(sources).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources.rglob('*') if p.is_file()}
assert actual==adoption['masterFileSHA256'],'Master files differ from the validated adopted source'
fonts=root/'fonts/candidates/1.006'
hashes=json.loads((fonts/'SHA256SUMS.json').read_text(encoding='utf-8'))
build=json.loads((root/'documentation/owner-refinement-1.006/build-validation.json').read_text(encoding='utf-8'))
assert build['status']=='PASS' and build['glyphsCompared']==13212
expected={r['font']:r['sha256'] for r in build['reproducibility']['fonts']}
assert len(hashes)==len(expected)==24
for rel,checksum in hashes.items():
    p=fonts/rel
    assert hashlib.sha256(p.read_bytes()).hexdigest()==checksum==expected[p.name]
    with TTFont(p) as f:
        assert round(f['head'].fontRevision,3)==1.006
        assert len(f.getBestCmap())==1073 and len(f.getGlyphOrder())==1101
archive=fonts/'Nambli-1.006-review.zip'
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and len(z.namelist())==27
    for rel in hashes:assert z.read('Nambli-1.006/'+rel)==(fonts/rel).read_bytes()
review=root/'documentation/owner-refinement-1.006/review'
data=json.loads((review/'change-manifest.json').read_text(encoding='utf-8'))
assert data['candidate']=='1.006' and data['previousCandidate']['changedUnicode']==3
assert data['counts']=={'changed':510,'added':29,'unchanged':534,'unencodedChanged':8}
for m in data['faces']:
    if m['family']=='After':assert (review/'fonts'/m['file']).read_bytes()==(fonts/'ttf'/m['filename']).read_bytes()
with zipfile.ZipFile(fonts/'Nambli-1.006-Comparison.zip') as z:
    assert z.testzip() is None
    for p in review.rglob('*'):
        if p.is_file():assert z.read('review/'+p.relative_to(review).as_posix())==p.read_bytes()
report={'status':'PASS','sourceFiles':len(actual),'fontFiles':len(hashes),'fontVersion':'1.006','encodedCharactersPerFace':1073,'glyphsPerFace':1101,
        'archives':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in fonts.glob('*.zip')},
        'checks':['Exact adopted master file hashes','Validated binary hashes and version/repertoire','Font ZIP CRC and exact contents','Review ZIP CRC and exact contents','Review font bytes and counts']}
(docs/'publication-preflight.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report),flush=True)
