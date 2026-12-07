"""Independently check an additive Greek candidate against the approved font files."""
import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont


GREEK = ('ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ'
         'αβγδεζηθικλμνξοπρστυφχψως'
         'ΆΈΉΊΌΎΏάέήίόύώΪΫϊϋΐΰ')
LEGACY_PROOFS = {
    'en': ['minimum nnn nonon abdo @', 'AVATAR office ffi fi fl', 'café naïve a\u0301 o\u0308'],
    'uk': ['Україна Єдність Ґанок Яя вв', 'Й ї є ґ Щ щ 0123456789'],
    'tr': ['İstanbul Iğdır ışıltı', 'I İ ı i i\u0307'],
    'sk': ['Ľ ľ ď ť Ľubľana', 'L\u030c l\u030c d\u030c t\u030c'],
}
GREEK_PROOFS = ['Ελληνικά', 'Καλημέρα κόσμε', 'Αθήνα και Κύπρος',
                'αβγδεζηθικλμνξοπρστυφχψωςω', 'Μαΐου αϋπνία',
                'ΕΛΛΗΝΙΚΑ ΑΘΗΝΑ ΜΑΪΟΥ', 'άέήίόύώ ΐΰ ΪΫ', 'Τι κάνεις;']


def drawing(glyphset, name):
    pen = DecomposingRecordingPen(glyphset)
    glyphset[name].draw(pen)
    return pen.value


def shape(raw, text, lang, names):
    font = hb.Font(hb.Face(raw))
    hb.ot_font_set_funcs(font)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    buf.language = lang
    hb.shape(font, buf)
    return [(names[i.codepoint], p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def validate(before_dir, after_dir):
    required = set(map(ord, GREEK))
    assert len(required) == 69
    result = {'scope': 'Existing compiled glyph preservation and basic Modern Greek coverage/shaping; not native-language design approval or full Google Fonts QA.',
              'requiredGreekLetters': len(required), 'faces': [], 'failures': []}
    before_files = sorted(before_dir.glob('Nambli-*.ttf'))
    after_files = sorted(after_dir.glob('Nambli-*.ttf'))
    if len(before_files) != 12 or {p.name for p in before_files} != {p.name for p in after_files}:
        raise ValueError('Expected exactly the same twelve style filenames')
    for old_path in before_files:
        new_path = after_dir / old_path.name
        before, after = TTFont(old_path), TTFont(new_path)
        old_names, new_names = before.getGlyphOrder(), after.getGlyphOrder()
        old_set, new_set = before.getGlyphSet(), after.getGlyphSet()
        old_map, new_map = before.getBestCmap(), after.getBestCmap()
        errors = []
        for cp, name in old_map.items():
            if new_map.get(cp) != name:
                errors.append(f'Old cmap changed: U+{cp:04X}')
        for name in old_names:
            if name not in new_set:
                errors.append(f'Missing old glyph: {name}')
                continue
            if drawing(old_set, name) != drawing(new_set, name):
                errors.append(f'Old outline changed: {name}')
            if before['hmtx'][name] != after['hmtx'][name]:
                errors.append(f'Old metrics changed: {name}')
        for table, fields in {'head': ['unitsPerEm'], 'hhea': ['ascent','descent','lineGap'],
                              'OS/2': ['sTypoAscender','sTypoDescender','sTypoLineGap',
                                       'usWinAscent','usWinDescent','usWeightClass']}.items():
            for field in fields:
                if getattr(before[table],field) != getattr(after[table],field):
                    errors.append(f'Metric changed: {table}.{field}')
        if round(after['head'].fontRevision, 3) != 1.004:
            errors.append('Expected font version 1.004')
        missing = sorted(required - new_map.keys())
        if missing:
            errors.append('Missing required Greek: ' + ', '.join(f'U+{cp:04X}' for cp in missing))
        for cp in sorted(required & new_map.keys()):
            if not drawing(new_set, new_map[cp]):
                errors.append(f'Empty Greek letter: U+{cp:04X}')
        if required <= new_map.keys() and drawing(new_set,new_map[0x3c2]) == drawing(new_set,new_map[0x3c3]):
            errors.append('Final sigma and sigma must have distinct outlines')
        old_raw, new_raw = old_path.read_bytes(), new_path.read_bytes()
        legacy = 0
        for lang, samples in LEGACY_PROOFS.items():
            for text in samples:
                a = shape(old_raw,text,lang,old_names)
                b = shape(new_raw,text,lang,new_names)
                legacy += 1
                if a != b:
                    errors.append(f'Legacy shaping changed ({lang}): {text}')
        normalizations = 0
        for text in list(GREEK) + GREEK_PROOFS:
            a = shape(new_raw,unicodedata.normalize('NFC',text),'el',new_names)
            b = shape(new_raw,unicodedata.normalize('NFD',text),'el',new_names)
            normalizations += 1
            if a != b:
                errors.append(f'Greek normalization differs: {text}')
            if any(row[0] == '.notdef' for row in a + b):
                errors.append(f'Missing glyph in Greek proof: {text}')
        face = {'face': old_path.stem, 'sha256': hashlib.sha256(new_raw).hexdigest(),
                'originalGlyphsCompared': len(old_names), 'originalCmapCompared': len(old_map),
                'newGlyphs': len(new_names), 'newEncodedCharacters': len(new_map),
                'addedCodepoints': [f'U+{cp:04X}' for cp in sorted(new_map.keys() - old_map.keys())],
                'legacyShapingComparisons': legacy, 'greekNormalizationComparisons': normalizations,
                'missingGreek': [f'U+{cp:04X}' for cp in missing],
                'failures': errors, 'status': 'FAIL' if errors else 'PASS'}
        result['faces'].append(face)
        result['failures'].extend(f'{old_path.stem}: {e}' for e in errors)
        before.close()
        after.close()
    result['status'] = 'FAIL' if result['failures'] else 'PASS'
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, type=Path)
    parser.add_argument('--after', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    report = validate(args.before, args.after)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'faces': len(report['faces']), 'failures': report['failures']}, ensure_ascii=False))
    raise SystemExit(0 if report['status'] == 'PASS' else 1)
