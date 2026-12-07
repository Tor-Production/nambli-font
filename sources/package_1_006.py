"""Package published 1.006 binaries and the complete offline comparison."""
from pathlib import Path
import json
import zipfile

root=Path(__file__).resolve().parents[1]
fonts=root/'fonts/candidates/1.006'
readme='''Nambli 1.006 — 2026-12-04

Twelve styles: Light, Regular, Medium, SemiBold, Bold, ExtraBold and their italics.
Each style contains 1,073 encoded characters and 1,101 glyphs.
Desktop fonts: ttf/. Self-hosted web fonts: webfonts/.
License: SIL Open Font License 1.1 (OFL.txt). Font checksums: SHA256SUMS.json.

Compared with 1.003, this version adds Modern Greek monotonic coverage,
fractions, punctuation and currency symbols, and refines bowls, joins,
terminals, selective diacritics and their positioning. The distinctive m/n
and original baseline/x-height alignment are retained.
The final pass corrects alpha/alpha-tonos joins and raises eth's crossbar.
Native Greek design review remains needed. Polytonic coverage is not claimed.

Current editable UFO masters: sources/ufos in the project repository.
Build instructions: sources/BUILDING.md.
Changelog and verification: documentation/publication-1.006/README.md.
Repository: https://github.com/Tor-Production/nambli-font
Live specimen: https://torproduction.com/namblifont

The separate Nambli-1.006-Comparison.zip contains the offline before/after
and Comfortaa comparison, including the unchanged-character inventory.
Nambli has not been accepted into Google Fonts. The existing submission is
open and on hold; this package does not claim a new full Google Fonts QA pass.
'''
(fonts/'README.txt').write_text(readme,encoding='utf-8',newline='\n')
if (fonts/'README-uk.txt').exists():(fonts/'README-uk.txt').unlink()

def archive(path,entries):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(entries):
            info=zipfile.ZipInfo(name,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16;z.writestr(info,data)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None

paths=[p for p in fonts.rglob('*') if p.is_file() and p.suffix in {'.ttf','.woff2'}]
assert len(paths)==24
paths += [fonts/n for n in ('OFL.txt','README.txt','SHA256SUMS.json')]
archive(fonts/'Nambli-1.006-review.zip',[('Nambli-1.006/'+p.relative_to(fonts).as_posix(),p.read_bytes()) for p in paths])
review=root/'documentation/owner-refinement-1.006/review'
entries=[('review/'+p.relative_to(review).as_posix(),p.read_bytes()) for p in review.rglob('*') if p.is_file()]
entries.append(('README.txt',b'Open review/Nambli-Corrected-Comparison.html for 1.004 / 1.006 / Comfortaa. Select the latest-changes filter for 1.005 / 1.006. Open Nambli-Unchanged.html for the unchanged inventory. Keep all adjacent files together. Both font licenses are in review/fonts/.\n'))
archive(fonts/'Nambli-1.006-Comparison.zip',entries)
print(json.dumps({'status':'PASS','fontFiles':24,'comparisonFiles':len(entries)}))
