"""Verify the portable 1.011 publication, canonical sources and optional rebuild.

Run from any directory with the repository's requirements.txt installed.
No historical baseline directory or local development path is required.
"""
from __future__ import annotations
import argparse,hashlib,json,os,zipfile
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from fontTools.ttLib import TTFont

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def inventory(root):return {p.relative_to(root).as_posix():digest(p) for p in root.rglob('*') if p.is_file()}
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def source_face(task):
    from validate_build import validate_ufo_sources
    fonts,ufo=map(Path,task)
    return validate_ufo_sources(fonts,[ufo])['results'][0]
def lossless(ttf,woff):
    with TTFont(ttf,recalcTimestamp=False) as a,TTFont(woff,recalcTimestamp=False) as b:
        assert a.getGlyphOrder()==b.getGlyphOrder() and a.getBestCmap()==b.getBestCmap()
        assert a['hmtx'].metrics==b['hmtx'].metrics
        for name in a.getGlyphOrder():
            ca,ea,fa=a['glyf'][name].getCoordinates(a['glyf']);cb,eb,fb=b['glyf'][name].getCoordinates(b['glyf'])
            assert list(ca)==list(cb) and list(ea)==list(eb) and list(fa)==list(fb),(ttf.name,name,'WOFF2 outline')
        for tag in set(a.keys())-{'GlyphOrder','head','glyf','loca'}:
            assert a[tag].compile(a)==b[tag].compile(b),(ttf.name,tag,'WOFF2 table')

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    cli.add_argument('--rebuilt-fonts',type=Path,help='Optional fresh build_fontmake.py output containing both TTF and WOFF2 files')
    cli.add_argument('--workers',type=int,default=min(6,os.cpu_count() or 1))
    cli.add_argument('--report',type=Path)
    args=cli.parse_args();root=args.root.resolve();docs=root/'documentation/publication-1.011';fonts=root/'fonts/candidates/1.011'
    adoption=read(docs/'adopted-source-manifest.json');actual=inventory(root/'sources/ufos')
    assert actual==adoption['masterFileSHA256'],'Canonical source snapshot mismatch'
    hashes=read(fonts/'SHA256SUMS.json');assert len(hashes)==24
    assert {p.relative_to(fonts).as_posix() for p in fonts.rglob('*') if p.suffix in ('.ttf','.woff2')}==set(hashes)
    reproduction=read(docs/'independent-build-validation.json')
    assert reproduction['status']==reproduction['reproducibility']['status']=='PASS'
    records={row['font']:row for row in reproduction['reproducibility']['fonts']};assert set(records)==set(hashes)
    for rel,checksum in hashes.items():
        p=fonts/rel;assert digest(p)==checksum==records[rel]['sha256']==records[rel]['repeatSHA256'],rel
        if args.rebuilt_fonts:assert digest(args.rebuilt_fonts/p.name)==checksum,(rel,'fresh build mismatch')
        with TTFont(p,recalcTimestamp=False) as f:
            assert round(f['head'].fontRevision,3)==1.011,(rel,'version')
            assert all('1.011' in n.toUnicode() for n in f['name'].names if n.nameID==5),(rel,'name version')
            assert len(f.getBestCmap())==1074 and len(f.getGlyphOrder())==1102,(rel,'repertoire')
        if p.suffix=='.ttf':
            assert checksum==adoption['referenceTTFSHA256'][p.name],(rel,'approved identity')
            lossless(p,fonts/'webfonts'/p.with_suffix('.woff2').name)
    ufos=sorted((root/'sources/ufos').glob('Nambli-*.ufo'));assert len(ufos)==12
    results=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(source_face,(str(fonts/'ttf'),str(ufo))) for ufo in ufos]):
            result=future.result();results.append(result);print(result['face'],'canonical source identity PASS',flush=True)
    assert len(results)==12 and sum(r['glyphs'] for r in results)==13224
    assert (fonts/'OFL.txt').read_bytes()==(root/'OFL.txt').read_bytes()
    entries={f'Nambli-1.011/{rel}':(fonts/rel).read_bytes() for rel in hashes}
    entries.update({f'Nambli-1.011/{n}':(fonts/n).read_bytes() for n in ('OFL.txt','README.txt','SHA256SUMS.json')})
    with zipfile.ZipFile(fonts/'Nambli-1.011-review.zip') as z:
        assert z.testzip() is None and set(z.namelist())==set(entries)
        assert all(z.read(name)==data for name,data in entries.items())
        assert all(i.date_time==(2026,12,8,0,0,0) for i in z.infolist())
    review=root/'documentation/owner-refinement-1.011/review';reviewhashes=read(docs/'review-assets.json')['files']
    assert inventory(review)==reviewhashes,'Review asset mismatch'
    with zipfile.ZipFile(fonts/'Nambli-1.011-Comparison.zip') as z:
        assert z.testzip() is None and set(z.namelist())=={'review/'+n for n in reviewhashes}|{'README.txt'}
        assert all(z.read('review/'+n)==(review/n).read_bytes() for n in reviewhashes)
        assert all(i.date_time==(2026,12,8,0,0,0) for i in z.infolist())
    proofhashes=read(docs/'native-proof-assets.json')['files']
    assert inventory(root/'documentation/owner-refinement-1.011/final-proofs')==proofhashes
    report={'status':'PASS','version':'1.011','sourceFiles':len(actual),'fontFiles':24,'faces':12,
        'glyphsCompared':13224,'encodedCharactersPerFace':1074,'glyphsPerFace':1102,
        'approvedTTFIdentity':'12 exact SHA-256 matches','losslessWOFF2':'12 coordinate/flag/metric/cmap/table comparisons passed',
        'independentBuildEvidence':'24 exact reproduced binary hashes','freshRebuildSupplied':bool(args.rebuilt_fonts),
        'archives':{p.name:digest(p) for p in fonts.glob('*.zip')},'reviewFiles':len(reviewhashes),'nativeProofImages':len(proofhashes),
        'checks':['Exact canonical UFO file manifest','Approved TTF identity and version/repertoire','Independent 24-file reproducibility manifest','Lossless WOFF2 glyphs and tables','All 13224 glyphs/layout/metadata against canonical sources','Deterministic ZIP CRC, membership and bytes','Approved standalone review and native proof identities']}
    target=args.report or docs/'publication-preflight.json';target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
