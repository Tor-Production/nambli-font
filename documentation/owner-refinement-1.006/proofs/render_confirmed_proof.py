"""Rasterize the actual packaged 1.005 and final-built 1.006 TTFs, all 12 faces."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

from PIL import Image,ImageDraw,ImageFont,features,__version__ as pillow_version
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'sources'))
from verify_greek_extension import drawing

CHARS=['α','ά','ð','η','ή']


def proof(before,after,output):
    old,new=TTFont(before),TTFont(after)
    assert round(old['head'].fontRevision,3)==1.005
    assert round(new['head'].fontRevision,3)==1.006
    cmap0,cmap1=old.getBestCmap(),new.getBestCmap()
    gs0,gs1=old.getGlyphSet(),new.getGlyphSet()
    status={char:drawing(gs0,cmap0[ord(char)])!=drawing(gs1,cmap1[ord(char)])
            or old['hmtx'][cmap0[ord(char)]]!=new['hmtx'][cmap1[ord(char)]] for char in CHARS}
    assert not status['η'] and not status['ή']
    image=Image.new('RGB',(2100,1120),'#ffffff');draw=ImageDraw.Draw(image)
    label=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',27)
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',21)
    title=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',35)
    draw.text((28,24),after.stem.replace('Nambli-','Nambli · '),font=title,fill='#30283d')
    draw.text((28,75),'Actual TrueType outlines · identical size, baseline and ink colour',font=small,fill='#685f79')
    left=180;column=380
    for i,char in enumerate(CHARS):
        x=left+i*column
        draw.text((x+28,118),f'{char}  U+{ord(char):04X}',font=label,fill='#30283d')
        draw.text((x+28,156),'Changed' if status[char] else 'Unchanged',font=small,fill='#6750c8' if status[char] else '#507a67')
        draw.line((x,195,x,1030),fill='#e8e3f0',width=1)
    for row,(path,version,baseline) in enumerate(((before,'BEFORE\n1.005',490),(after,'AFTER\n1.006',950))):
        font=ImageFont.truetype(str(path),420)
        draw.multiline_text((26,baseline-235),version,font=label,spacing=14,fill='#6750c8' if row else '#685f79')
        draw.line((left,baseline,left+5*column,baseline),fill='#efedf3',width=1)
        for i,char in enumerate(CHARS):
            draw.text((left+i*column+28,baseline),char,font=font,anchor='ls',fill='#30283d')
    draw.line((0,600,2100,600),fill='#ddd5eb',width=2)
    draw.text((28,1070),'η / ή are retained from 1.005. No simulated slant or synthetic weight is used.',font=small,fill='#685f79')
    target=output/(after.stem+'-Comparison.png');image.save(target)
    metadata={'face':after.stem,'before':str(before),'after':str(after),'png':str(target),
              'beforeSHA256':hashlib.sha256(before.read_bytes()).hexdigest(),
              'afterSHA256':hashlib.sha256(after.read_bytes()).hexdigest(),
              'fontSizePixels':420,'changedCharacters':[c for c in CHARS if status[c]],
              'etaAndEtaTonosUnchanged':True}
    old.close();new.close()
    return metadata


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before',type=Path,default=ROOT/'fonts/candidates/1.005-owner/ttf')
    parser.add_argument('--after',type=Path,default=ROOT/'fonts/candidates/1.006/ttf')
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args()
    paths=sorted(args.after.glob('Nambli-*.ttf'))
    assert len(paths)==12,'Wait for the complete final twelve-face build before rendering.'
    assert {p.name for p in paths}=={p.name for p in args.before.glob('Nambli-*.ttf')}
    args.output.mkdir(parents=True,exist_ok=True)
    rows=[proof(args.before/p.name,p,args.output) for p in paths]
    details=[]
    for style in ('Light','ExtraBoldItalic'):
        source=args.after/f'Nambli-{style}.ttf'
        font=ImageFont.truetype(str(source),1200)
        label=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',26)
        for char in ('α','ð'):
            image=Image.new('RGB',(1100,1180),'white');draw=ImageDraw.Draw(image)
            draw.text((24,24),f'Nambli {style} · 1.006 · U+{ord(char):04X} · 1200 px',font=label,fill='#685f79')
            draw.text((80,1080),char,font=font,anchor='ls',fill='#30283d')
            target=args.output/f'{style}-U{ord(char):04X}-1200px.png';image.save(target)
            details.append({'face':style,'character':char,'fontSizePixels':1200,'png':str(target),
                            'afterSHA256':hashlib.sha256(source.read_bytes()).hexdigest()})
    manifest={'status':'PASS','faces':len(rows),'rasterizer':'Pillow / FreeType',
              'pillowVersion':pillow_version,'freeTypeVersion':features.version_module('freetype2'),
              'characters':CHARS,'proofs':rows,'detailProofs':details}
    (args.output/'proof-manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    (args.output/'PROOFS.md').write_text('# Nambli 1.005 / 1.006\n\nActual TTF raster proofs at 420 px.\n\n'+
        '\n'.join(f'- [{r["face"]}]({r["png"]})' for r in rows)+'\n',encoding='utf-8')
    print(json.dumps({'status':'PASS','faces':len(rows),'output':str(args.output)}))


if __name__=='__main__':main()
