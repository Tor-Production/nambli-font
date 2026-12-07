# Nambli 1.006 to 1.011: cumulative comparison

This comparison uses the published 1.006 TTFs and the owner-approved final
1.011 TTFs. It covers the complete 1.007-1.011 development sequence, not merely
the last comma revision. The previous publication is recorded at commit
`6b99f40877b03375068a7379695eb35102c1639c`.

The twelve static styles remain six weights, Light through ExtraBold, with
an italic companion for each. Every final style has 1,074 encoded characters
and 1,102 glyphs, versus 1,073 and 1,101 in 1.006. The only added codepoint is
U+0252 LATIN SMALL LETTER TURNED ALPHA. No previous character is removed.
Modern Greek monotonic support was already present in 1.006; this update
refines its designs rather than introducing that script anew.

## Changelog suitable for the project and design-review update

- Simplified dense contours and refined circular forms, rounded terminals
  and stroke-to-bowl intersections throughout the family. The work includes
  targeted repairs to bumps, abrupt curvature changes and uneven connections,
  followed by inspection of compiled outlines at large magnification.
- Revised selected Latin, Greek and Cyrillic forms and their dependent
  accents and layout alternatives. Examples include ampersand and ae joins,
  the proportions and circles of several numerals and P/Q forms, hooked and
  crossed letters, Greek alpha, mu, pi and omega, and Cyrillic ve, el, en,
  ya and nje. Later passes refine these approved bodies locally rather than
  replacing the entire alphabet with a new design.
- Refined ogonek connections, hook-above curves, mark attachment and stacked
  accents. Canonical composed forms are kept consistent with their base
  letters and combining marks. U+0326 remains a comma below; Latvian g keeps
  its appropriate turned comma above.
- Adopted the owner's selected comma experiment 10 in all twelve styles.
  Its circular head, fuller curved transition, tapered tail and rounded tip
  propagate consistently to 30 comma-bearing glyphs per style: punctuation,
  quotes, modifier signs, combining marks, apostrophe-n, Latvian comma forms
  and Romanian comma-below letters.
- Retained the geometric/circular design direction and characteristic m/n
  construction. The rejected global overshoot experiment is not incorporated.
  Added U+0252 and preserved all previously encoded characters.

The revision stages were broad contour work in 1.007; further circular-body,
terminal and proportion corrections plus U+0252 in 1.008; targeted joins,
ogoneks, symbols and Greek/Cyrillic refinements in 1.009; localized ae, omega,
ya, nje, hook-above, peso and comma-family refinement in 1.010; and adoption
of the exact selected comma10 family in 1.011. Intermediate unselected comma
and ve studies are not additional released styles.

## Quantitative interpretation

See [cumulative-diff.json](cumulative-diff.json) for per-face hashes and details.
The actual native point total decreases from 1,691,780 to 939,139, a 44.49%
reduction. The twelve TTFs total 3,521,672 bytes, versus 5,415,000 bytes for
1.006, a 34.96% reduction. These are TTF totals, not WOFF2 or ZIP sizes.

In each style, 1,066 existing encoded glyphs and 27 unencoded glyphs differ
in native outlines or metrics. **That is not a count of visually redesigned
characters.** The broad cleanup changes point counts, quadratic
approximations and stored contour structure even in forms whose design
remains substantially the same. Seven spacing/control characters and the
unencoded null glyph remain exact.

Existing legacy kerning pair values are unchanged in all twelve styles.
Advance widths do change for 102-112 glyphs per style, and left bearings
also change; therefore the update does not claim that all spacing is unchanged.
The report separately records repertoire, mapping, outline storage, metrics
and kerning so these concepts are not conflated.

The final 1.010-to-1.011 audit has a narrower scope: exactly 30 comma-family
glyphs change in each style. All 408 comma contours across the twelve styles
were checked, and the ordinary comma's native boundary exactly matches the
archived selected experiment. All retained non-comma letter bodies match
their 1.010 baselines. Those narrow preservation statements must not be
applied to the full 1.006-to-1.011 comparison.

## Reproduce this comparison

The script only needs Python and FontTools from the repository's pinned
requirements. It reads the two font directories and writes one JSON report;
it neither modifies the fonts nor imports construction modules.

```sh
python documentation/publication-1.011/cumulative-diff.py --before BEFORE_TTF_DIRECTORY --after AFTER_TTF_DIRECTORY --output cumulative-diff.json
```

Use the actual twelve 1.006 and final 1.011 TTF files. The report deliberately
contains filenames and hashes, without personal absolute paths. Native point
and flag differences are recorded literally; they are not an optical-distance
test or a judgment of design quality.

## Editable-source packaging and reproduction

The canonical build input should be the twelve final editable quadratic UFO3
masters, including every GLIF, Unicode mapping, widths, kerning, feature text,
font information and library data. Adopt those complete trees into
`sources/ufos` and record their file hashes. Do not regenerate them by importing
the published TTFs or by replaying only the last comma patch.

The independent source build needs `sources/build_fontmake.py`,
`sources/validate_build.py`, `requirements.txt`, `OFL.txt` and those UFOs.
The tracked `export_ufo.py` supports optional historical import mode; it is
not required for the canonical UFO-to-font build. Revision construction
scripts, older candidate trees, Comfortaa and Courier are not build inputs.

The existing build command retains quadratic outlines and explicit feature
source, adds legacy kern and STAT from editable UFO metadata, and validates
every compiled glyph and layout table directly against the sources. Use its
`--verify-reproducible` option with a fresh output directory and the final
1.011 TTF directory as `--reference-fonts`. This performs two builds, verifies
matching SHA-256 hashes and lossless WOFF2 conversion, and keeps the input
masters and committed fonts untouched. Such a repeat-build is a separate
publication gate; this cumulative comparison does not itself perform it.

The UFO library's `com.nambli.snapshot.*` keys describe the historical binary
import, including the old 1.000 source version. They are not the current font
version or a dependency on that old binary. Current adoption and current source
hashes belong in a publication manifest. The final font information and name
records identify 1.011.

A compact publication can include current TTF/WOFF2 files, OFL and attribution,
checksums, the canonical editable UFOs and build tools, concise QA summaries,
and the requested review pages. Historical construction candidates and large
diagnostic caches are unnecessary for reproducing the current fonts. If the
comparison pages bundle Comfortaa data, retain its separate license; Courier
New remains an installed local reference rather than a redistributed font.

These local source, structure and layout checks are not a fresh full Google
Fonts package/serving-subset QA run or curatorial acceptance. Modern Greek
native design review and the previously documented inherited ExtraBoldItalic
`a + U+0326` contact are not claimed resolved by the selected-comma update.
