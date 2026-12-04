"""Require staged sources, fonts and exported review bytes to match validation."""
from pathlib import Path
import hashlib,json,subprocess

root=Path(__file__).resolve().parents[1]
docs=root/'documentation/publication-1.006'
adopt=json.loads((docs/'adopted-source-manifest.json').read_text(encoding='utf-8'))
expected={'sources/ufos/'+p:h for p,h in adopt['masterFileSHA256'].items()}
for folder in (root/'fonts/candidates/1.006',root/'documentation/owner-refinement-1.006/review'):
    for p in folder.rglob('*'):
        if p.is_file() and (p.suffix in {'.ttf','.woff2','.zip'} or 'review' in p.relative_to(root).parts):
            expected[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
index=subprocess.check_output(['git','ls-files','-s','-z'],cwd=root).split(b'\0')
entries={}
for line in index:
    if not line:continue
    header,name=line.split(b'\t',1);mode,sha,stage=header.split()
    path=name.decode('utf-8')
    if path in expected:
        assert stage==b'0';entries[path]=sha.decode()
assert set(entries)==set(expected),'Required publication paths are not all staged'
paths=sorted(entries)
result=subprocess.run(['git','cat-file','--batch'],input=('\n'.join(entries[p] for p in paths)+'\n').encode(),cwd=root,capture_output=True,check=True)
raw=result.stdout;offset=0
for path in paths:
    end=raw.index(b'\n',offset);sha,kind,size=raw[offset:end].split();size=int(size);offset=end+1
    content=raw[offset:offset+size];offset+=size+1
    assert kind==b'blob' and hashlib.sha256(content).hexdigest()==expected[path],path
report={'status':'PASS','verifiedGitBlobs':len(paths),'masterFiles':len(adopt['masterFileSHA256']),
        'scope':'Exact staged bytes: validated source masters, current font binaries and archives, and every exported comparison file.'}
(docs/'git-index-preflight.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(report),flush=True)
