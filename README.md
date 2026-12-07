# Nambli

Nambli is a rounded display font family for branding, headings and short text,
with Latin, Cyrillic and Modern Greek monotonic coverage. Yurii Tor directs the
design and reviews the forms; outline programming and engineering are AI-assisted.

![Nambli family specimen](documentation/specimen.png)

## Current fonts - 1.011

Six weights from Light (300) to ExtraBold (800), each with an italic, provide
**12 static styles**. Each style contains **1,074 encoded characters and 1,102 glyphs**.

- [Download all 12 TTFs and 12 WOFF2 files, OFL and checksums](fonts/candidates/1.011/Nambli-1.011-review.zip).
- [Individual TTF files](fonts/candidates/1.011/ttf) and [webfonts](fonts/candidates/1.011/webfonts).
- [Live specimen and downloads](https://torproduction.com/namblifont).
- [Complete editable UFO masters](sources/ufos) and [reproducible build instructions](sources/BUILDING.md).
- [Changelog and verification](documentation/publication-1.011/README.md).
- [Download both offline comparison pages](fonts/candidates/1.011/Nambli-1.011-Comparison.zip).

Since the previously published 1.006, the outlines have received further node
cleanup and targeted revisions to bowls, intersections, terminals, hooks,
Greek and Cyrillic forms, punctuation and selected diacritics. U+0252 LATIN
SMALL LETTER TURNED ALPHA is added. Widths and some attachment positions were
adjusted where the revised shapes required it; existing kerning pair values
are retained. The characteristic rounded m/n construction and original
baseline/x-height alignment remain, without the rejected global overshoot.

The final 1.011 pass adopts the owner's selected comma variant 10, with a
fuller tail root, across 30 comma-family symbols in all twelve styles:
punctuation, curly quotes, modifiers, combining marks, and Latvian/Romanian
letter forms. This 30-symbol comparison is specifically 1.010 to 1.011.

The two self-contained review pages show (1) those latest changes against
1.010 and Comfortaa; (2) the full 1.011 repertoire against Comfortaa and local
Courier New. They retain up to 12800% vector zoom, nodes, outlines, overlays,
and bottom navigation. Missing reference glyphs are explicitly identified.
Comfortaa is a comparison reference, not an imported source of Nambli outlines.

This is a project/website update for continued design review. The preserved
v1.0.0 tag and release assets still contain font version 1.000. Historical
`fonts/ttf`, `fonts/webfonts` and supplementary `fonts/otf` are not the current
1.011 distribution. No 1.011 OTF or new release tag is offered.

## Build and verification

Install the pinned Python dependencies in `requirements.txt`, then run:

```sh
python sources/build_fontmake.py --output build-verification --reference-fonts fonts/candidates/1.011/ttf --verify-reproducible
python sources/verify_publication_1_011.py
```

Use a fresh output directory. The editable UFOs are the complete build input;
reference TTFs are used only for validation. Recorded checks cover exact
source/native outlines, metadata/layout, repertoire, shaping, mark positioning,
lossless WOFF2, repeated builds, package contents and the comparison interface.
See the publication record for executed results and their limits.

## Google Fonts status

**Nambli is not included in Google Fonts.** As checked on 2026-12-08,
[submission #11082](https://github.com/google/fonts/issues/11082) is open in
the icebox following the maintainer's reopening for continued development.
The old [import PR #11086](https://github.com/google/fonts/pull/11086) is closed
and unmerged. Updates continue in the existing submission issue.

Local 1.011 validation is not a fresh full Google Fonts package QA pass,
resolution of the historical NAM/tofu serving findings, or design acceptance.
Native Greek design review remains needed; polytonic coverage is not claimed.
[Status and dated historical evidence](documentation/GOOGLE-FONTS-STATUS.txt).

## License and attribution

The font software and original sources are available under
[SIL OFL 1.1](OFL.txt), without a Reserved Font Name.
[AUTHORS.txt](AUTHORS.txt) identifies Yurii Tor. The
[provenance statement](documentation/PROVENANCE.txt) describes AI assistance,
human design direction, dependencies and the scope of the font license.
Unrelated Nambli branding and the separate application are outside this package.

## Preserved design history

- [1.006 publication](documentation/publication-1.006/README.md): Modern Greek
  monotonic coverage and the earlier owner-reviewed refinements.
- [1.003 design review](documentation/VISUAL-QUALITY-1.003.txt): contour
  smoothing, a distinct missing-glyph symbol and selective side-caron changes.
- [1.001 adoption and QA record](documentation/google-fonts-qa/2026-10-08/adoption-1.001/REPORT.md).
- [Original v1.0.0 release](https://github.com/Tor-Production/nambli-font/releases/tag/v1.0.0).

Historical reports describe their dated versions. Their FAIL/WARN totals do
not apply automatically to 1.011.
