"""Build separate editable 1.005 masters from the immutable 1.004 candidate."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import importlib
import json
from pathlib import Path
import re
import time

from fontTools.pens.recordingPen import RecordingPointPen
from fontTools.misc.roundTools import otRound
from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges
from ufoLib2 import Font

MODULES = ('letter_bodies', 'greek_marks', 'symbols')


def record(g):
    p = RecordingPointPen()
    g.drawPoints(p)
    return (g.width, tuple(g.unicodes), p.value)


def snapshot(folder):
    return {str(p.relative_to(folder)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*')) if p.is_file()}


def complete_metadata(font, original_names):
    new_names = sorted(set(font.keys()) - set(original_names))
    # All requested additions are spacing letters, punctuation, currency, or fractions.
    if new_names:
        pattern = r'(GlyphClassDef\s*\[)([^\]]*)(\]\s*,)'
        match = re.search(pattern, font.features.text)
        if not match:
            raise ValueError('Explicit GDEF base class not found')
        bases = match.group(2).split()
        bases.extend(n for n in new_names if n not in bases)
        font.features.text = (font.features.text[:match.start(2)] + ' '.join(bases)
                              + font.features.text[match.end(2):])
    order = list(font.lib.get('public.glyphOrder', original_names))
    font.lib['public.glyphOrder'] = order + [n for n in new_names if n not in order]
    font.info.versionMajor = 1
    font.info.versionMinor = 5
    for key in ('openTypeNameVersion', 'openTypeNameUniqueID'):
        old = getattr(font.info, key, None)
        if old:
            setattr(font.info, key, old.replace('1.004', '1.005'))
    for row in font.info.openTypeNameRecords or []:
        if row.nameID in (3, 5):
            row.string = row.string.replace('1.004', '1.005')
    cps = {cp for g in font for cp in g.unicodes}
    font.info.openTypeOS2UnicodeRanges = sorted(set(font.info.openTypeOS2UnicodeRanges or [])
                                             | set(intersectUnicodeRanges(cps)))
    return new_names


def revise_one(task):
    source, output, report_dir, selected_modules = task
    source, output, report_dir = Path(source), Path(output), Path(report_dir)
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite editable candidate: {output}')
    started = time.monotonic()
    baseline = Font.open(source)
    font = Font.open(source)
    old = {g.name: record(g) for g in baseline}
    evidence = {}
    for key in selected_modules:
        mod = importlib.import_module('owner_refinement.' + key)
        before = {g.name: record(g) for g in font}
        details = mod.apply(font, baseline)
        actual = sorted(g.name for g in font if g.name not in before or record(g) != before[g.name])
        evidence[key] = {'actualChangedGlyphs': actual, 'details': details}
    # Recentered detached marks can acquire half-unit coordinates. Store the
    # exact integer geometry that the TrueType compiler will emit, rather than
    # leaving hidden source-to-binary rounding to a later build step.
    quantized = {}
    for glyph in font:
        count = 0
        for contour in glyph.contours:
            for point in contour.points:
                x, y = otRound(point.x), otRound(point.y)
                count += (x, y) != (point.x, point.y)
                point.x, point.y = x, y
        if count: quantized[glyph.name] = count
    new_names = complete_metadata(font, list(old))
    removed = sorted(set(old) - set(font.keys()))
    if removed:
        raise ValueError(f'Original glyphs removed: {removed}')
    old_cmap = {cp: g.name for g in baseline for cp in g.unicodes}
    new_cmap = {cp: g.name for g in font for cp in g.unicodes}
    if any(new_cmap.get(cp) != name for cp, name in old_cmap.items()):
        raise ValueError('An existing Unicode mapping was removed or redirected')
    changed = sorted(g.name for g in font if g.name not in old or record(g) != old[g.name])
    unchanged = sorted(n for n in old if record(font[n]) == old[n])
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output, overwrite=False)
    report = {'face': source.stem, 'baseline': '1.004', 'candidate': '1.005',
              'modules': evidence, 'integerQuantizationPoints':quantized, 'newGlyphs': new_names, 'changedGlyphs': changed,
              'unchangedGlyphs': unchanged, 'encodedCharacters': len(new_cmap),
              'totalGlyphs': len(font), 'elapsedSeconds': round(time.monotonic()-started, 2)}
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / (source.stem+'.json')).write_text(
        json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return {k: report[k] for k in ('face','encodedCharacters','totalGlyphs','elapsedSeconds')} | {
        'changed': len(changed), 'unchanged': len(unchanged), 'added': len(new_names)}


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, default=root/'sources/greek/ufos')
    p.add_argument('--output', type=Path, default=root/'sources/refinement-1.005/ufos')
    p.add_argument('--reports', type=Path, default=root/'documentation/owner-refinement-1.005/source-revisions')
    p.add_argument('--face', action='append')
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--module', choices=MODULES, action='append')
    a = p.parse_args()
    files = sorted(a.input.glob('Nambli-*.ufo'))
    if a.face:
        files = [f for f in files if f.stem in a.face]
    if not files:
        raise ValueError('No input masters')
    before = snapshot(a.input)
    tasks = [(str(f),str(a.output/f.name),str(a.reports),a.module or MODULES) for f in files]
    results = []
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for future in as_completed([pool.submit(revise_one,t) for t in tasks]):
            result = future.result()
            results.append(result)
            print(json.dumps(result), flush=True)
    after = snapshot(a.input)
    assert before == after, 'The immutable 1.004 baseline was changed'
    summary = {'status':'PASS', 'baselineSHA256': hashlib.sha256(
        json.dumps(before,sort_keys=True).encode()).hexdigest(), 'baselineUnchanged':True,
        'faces': sorted(results,key=lambda x:x['face'])}
    (a.reports/'source-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()
