"""Portable native-TTF comparison of two Nambli publications.

This reports exact stored outline/metric changes, not a count of visually
redesigned letters. Contour simplification, new quadratic approximations,
point order and flag changes also count as native outline differences.
No construction modules, historical source paths or binary reference tables
are imported into either font. Input paths are deliberately omitted from JSON.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import unicodedata
from fontTools.ttLib import TTFont


def digest(data):
    return hashlib.sha256(data).hexdigest()


def native_outline(font, name):
    g = font["glyf"][name]
    if g.isComposite():
        components = []
        for c in g.components:
            component, transform = c.getComponentInfo()
            components.append((component, tuple(transform), int(c.flags)))
        return ("composite", tuple(components))
    if g.numberOfContours > 0:
        return ("simple", int(g.numberOfContours), tuple(map(tuple, g.coordinates)),
                tuple(map(int, g.endPtsOfContours)), tuple(map(int, g.flags)))
    return ("empty", int(g.numberOfContours))


def point_count(font):
    return sum(len(font["glyf"][n].coordinates) for n in font.getGlyphOrder()
               if font["glyf"][n].numberOfContours > 0)


def kern_pairs(font):
    result = {}
    if "kern" in font:
        for table in font["kern"].kernTables:
            for pair, value in table.kernTable.items():
                if pair in result and result[pair] != value:
                    raise ValueError("Conflicting legacy kern pair values")
                result[pair] = value
    return result


def codepoint(cp):
    return {"unicode": f"U+{cp:04X}", "name": unicodedata.name(chr(cp), "")}


def global_metrics(font):
    keys = {
        "head": ("unitsPerEm",),
        "hhea": ("ascent", "descent", "lineGap"),
        "OS/2": ("sTypoAscender", "sTypoDescender", "sTypoLineGap",
                "usWinAscent", "usWinDescent", "sxHeight", "sCapHeight", "usWeightClass"),
        "post": ("italicAngle",),
    }
    return {f"{tag}.{key}": getattr(font[tag], key, None)
            for tag, names in keys.items() for key in names}


def compare_face(before_path, after_path):
    with TTFont(before_path) as before, TTFont(after_path) as after:
        old_order = before.getGlyphOrder()
        new_order = after.getGlyphOrder()
        old_cmap = before.getBestCmap()
        new_cmap = after.getBestCmap()
        common = [n for n in old_order if n in set(new_order)]
        outlines = [n for n in common if native_outline(before, n) != native_outline(after, n)]
        metric_changes = [
            {"glyph": n, "before": list(before["hmtx"][n]), "after": list(after["hmtx"][n])}
            for n in common if before["hmtx"][n] != after["hmtx"][n]
        ]
        changed = set(outlines) | {r["glyph"] for r in metric_changes}
        changed_encoded = sorted(cp for cp, n in old_cmap.items()
                                 if cp in new_cmap and n in changed)
        changed_unencoded = sorted(changed - set(old_cmap.values()))
        old_kern = kern_pairs(before)
        new_kern = kern_pairs(after)
        kern_changes = [
            {"left": pair[0], "right": pair[1],
             "before": old_kern.get(pair), "after": new_kern.get(pair)}
            for pair in sorted(set(old_kern) | set(new_kern))
            if old_kern.get(pair) != new_kern.get(pair)
        ]
        old_global = global_metrics(before)
        new_global = global_metrics(after)
        mapping_changes = [
            {"unicode": f"U+{cp:04X}", "before": old_cmap[cp], "after": new_cmap[cp]}
            for cp in sorted(set(old_cmap) & set(new_cmap)) if old_cmap[cp] != new_cmap[cp]
        ]
        return {
            "file": after_path.name,
            "beforeVersion": f"{before['head'].fontRevision:.3f}",
            "afterVersion": f"{after['head'].fontRevision:.3f}",
            "beforeSHA256": digest(before_path.read_bytes()),
            "afterSHA256": digest(after_path.read_bytes()),
            "beforeBytes": before_path.stat().st_size,
            "afterBytes": after_path.stat().st_size,
            "beforeNativePoints": point_count(before),
            "afterNativePoints": point_count(after),
            "beforeEncodedCount": len(old_cmap),
            "afterEncodedCount": len(new_cmap),
            "beforeGlyphCount": len(old_order),
            "afterGlyphCount": len(new_order),
            "addedUnicode": [codepoint(cp) for cp in sorted(set(new_cmap) - set(old_cmap))],
            "removedUnicode": [codepoint(cp) for cp in sorted(set(old_cmap) - set(new_cmap))],
            "existingCmapChanges": mapping_changes,
            "existingGlyphOrderPreserved": [n for n in new_order if n in set(old_order)] == old_order,
            "addedGlyphs": [n for n in new_order if n not in set(old_order)],
            "removedGlyphs": [n for n in old_order if n not in set(new_order)],
            "nativeOutlineChangedGlyphs": outlines,
            "changedExistingEncodedCount": len(changed_encoded),
            "changedExistingEncoded": [f"U+{cp:04X}" for cp in changed_encoded],
            "changedUnencoded": changed_unencoded,
            "unchangedEncoded": [f"U+{cp:04X}" for cp, n in sorted(old_cmap.items())
                                 if cp in new_cmap and n not in changed],
            "unchangedGlyphCount": len(common) - len(changed),
            "metricChanges": metric_changes,
            "advanceWidthChanges": sum(r["before"][0] != r["after"][0] for r in metric_changes),
            "leftSideBearingChanges": sum(r["before"][1] != r["after"][1] for r in metric_changes),
            "beforeLegacyKernPairs": len(old_kern),
            "afterLegacyKernPairs": len(new_kern),
            "legacyKernPairChanges": kern_changes,
            "globalMetricChanges": [
                {"field": k, "before": old_global[k], "after": new_global[k]}
                for k in old_global if old_global[k] != new_global[k]
            ],
        }


def compare(before, after):
    old_files = {p.name: p for p in before.glob("Nambli-*.ttf")}
    new_files = {p.name: p for p in after.glob("Nambli-*.ttf")}
    if not old_files or set(old_files) != set(new_files):
        raise ValueError("Before/after must contain the same nonempty set of Nambli TTF filenames")
    faces = [compare_face(old_files[n], new_files[n]) for n in sorted(old_files)]
    prior_points = sum(f["beforeNativePoints"] for f in faces)
    current_points = sum(f["afterNativePoints"] for f in faces)
    prior_bytes = sum(f["beforeBytes"] for f in faces)
    current_bytes = sum(f["afterBytes"] for f in faces)
    change_sets = [set(f["changedExistingEncoded"]) for f in faces]
    added = {r["unicode"]: r for f in faces for r in f["addedUnicode"]}
    removed = {r["unicode"]: r for f in faces for r in f["removedUnicode"]}
    return {
        "status": "COMPARISON_COMPLETE",
        "scope": "Actual TTFs: native points/contours/flags, repertoire, hmtx, legacy kern pairs and global metrics.",
        "interpretation": (
            "A native-storage change is not necessarily a visual redesign. "
            "The 1.007-1.011 revisions include broad contour/node cleanup, "
            "quadratic refitting and targeted design changes. Do not describe "
            "the changed-glyph count as a count of redesigned characters."
        ),
        "notClaimed": [
            "Optical perfection or native-language design approval",
            "Full Google Fonts package/serving-subset QA or catalog acceptance",
            "Preservation of all spacing: advance widths and bearings are reported separately",
            "Reproducible builds: this comparison reads existing binaries only",
        ],
        "summary": {
            "faces": len(faces),
            "beforeVersions": sorted({f["beforeVersion"] for f in faces}),
            "afterVersions": sorted({f["afterVersion"] for f in faces}),
            "beforeEncodedCounts": sorted({f["beforeEncodedCount"] for f in faces}),
            "afterEncodedCounts": sorted({f["afterEncodedCount"] for f in faces}),
            "beforeGlyphCounts": sorted({f["beforeGlyphCount"] for f in faces}),
            "afterGlyphCounts": sorted({f["afterGlyphCount"] for f in faces}),
            "addedUnicode": [added[k] for k in sorted(added)],
            "removedUnicode": [removed[k] for k in sorted(removed)],
            "existingMappingsPreserved": all(not f["existingCmapChanges"] for f in faces),
            "existingGlyphOrderPreserved": all(f["existingGlyphOrderPreserved"] for f in faces),
            "changedExistingEncodedUnion": len(set.union(*change_sets)),
            "changedExistingEncodedAllFaces": len(set.intersection(*change_sets)),
            "changedUnencodedUnion": sorted({n for f in faces for n in f["changedUnencoded"]}),
            "beforeNativePoints": prior_points,
            "afterNativePoints": current_points,
            "nativePointReductionPercent": round(100 * (1-current_points/prior_points), 2),
            "beforeTTFBytes": prior_bytes,
            "afterTTFBytes": current_bytes,
            "TTFByteReductionPercent": round(100 * (1-current_bytes/prior_bytes), 2),
            "advanceWidthChangeRangePerFace": [min(f["advanceWidthChanges"] for f in faces),
                                               max(f["advanceWidthChanges"] for f in faces)],
            "allLegacyKernPairValuesPreserved": all(not f["legacyKernPairChanges"] for f in faces),
            "allGlobalMetricsPreserved": all(not f["globalMetricChanges"] for f in faces),
        },
        "faces": faces,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before", required=True, type=Path)
    p.add_argument("--after", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    report = compare(a.before, a.after)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
