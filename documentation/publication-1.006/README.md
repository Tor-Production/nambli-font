# Nambli 1.006 — publication update

Date: 2026-12-04. This update publishes the owner-approved 1.006 source and
TTF/WOFF2 files for the project website and continued Google Fonts design review.
It is separate from the preserved v1.0.0 tag and its 1.000 release assets;
no new release tag or 1.006 OTF build is claimed.

## Current files

- [All twelve TTF and twelve WOFF2 files, OFL and checksums](../../fonts/candidates/1.006/Nambli-1.006-review.zip).
- [Complete offline comparison ZIP](../../fonts/candidates/1.006/Nambli-1.006-Comparison.zip).
- [Individual TTFs](../../fonts/candidates/1.006/ttf) and [WOFF2 files](../../fonts/candidates/1.006/webfonts).
- [Complete editable UFO masters](../../sources/ufos) and [build instructions](../../sources/BUILDING.md).
- [Live specimen and downloads](https://torproduction.com/namblifont).
- [All changes: original 1.004 / current 1.006 / Comfortaa](../owner-refinement-1.006/review/Nambli-Corrected-Comparison.html).
- [Last three changes: 1.005 / 1.006 / Comfortaa](../owner-refinement-1.006/review/Nambli-Corrected-Comparison.html#latest).
- [Symbols unchanged from 1.004 in all twelve styles](../owner-refinement-1.006/review/Nambli-Unchanged.html).

Download the review directory with its font, data, JavaScript and CSS assets
to use the HTML comparisons locally. Both complete inventories are also saved
as CSV beside the pages. The review uses actual available Comfortaa styles;
it does not simulate Comfortaa italics or ExtraBold.

## Changes since the publicly shared 1.003 candidate

The family still has six weights from Light (300) through ExtraBold (800),
each with an italic. Every style now contains **1,073 encoded characters and
1,101 glyphs**, compared with 970 and 998 in 1.003.

- Added Modern Greek monotonic capitals, lowercase letters, accented forms
  and punctuation. Further additions include fractions, punctuation and
  currency signs. Greek forms were revised through owner visual review;
  native Greek design review remains needed, and polytonic coverage is not claimed.
- Refined circular bowls, hooks, terminals and joins across Latin, Cyrillic,
  Greek and symbols, addressing protruding connections and uneven thickness.
- Made targeted corrections to diacritic weight, curved tails and attachment
  positions, including side carons, cedillas and ogoneks. The rejected blanket
  accent-thickening experiment is not the basis of these selective corrections.
- Retained the characteristic m/n construction, original baseline/x-height
  alignment and distinct missing-glyph symbol. The added global overshoot
  experiment remains excluded from the design.
- In the final 1.006 pass, rebuilt α/ά with circular bowls and smooth returns
  to remove protruding joins. Raised ð's crossbar clear of the bowl and made it
  perpendicular to the neck in each upright/italic face; its top attachment
  follows the new ink height. η/ή retain the forms already corrected in 1.005.

The comparison baseline is explicit: relative to 1.004 there are 510 changed
encoded characters, 29 additions, 534 unchanged encoded characters and eight
changed unencoded glyphs. Relative to 1.005, only α, ά and ð change in each face;
the other 1,098 glyph outlines and advance/left bearings remain exact.

## Verification and limits

The [recorded final build](../owner-refinement-1.006/build-validation.json)
checks all 13,212 editable-source glyph instances against the compiled TTFs,
verifies lossless WOFF2 and reproduces all 24 font binaries byte for byte.
The [independent audit](../owner-refinement-1.006/independent-audit.json) covers
repertoire, canonical composition, combining-mark attachment, clipping and
structural checks on changed outlines. The [scope audit](../owner-refinement-1.006/scope-validation.json)
verifies the three final glyph changes and preservation of unrelated outlines,
metrics, cmap, layout structure and nonversion metadata.

Actual TTF raster proofs were inspected in Light, Regular and ExtraBold Italic
at large sizes. The HTML review's assets, versions, inventories and interactions
have static and DOM-stub checks; automated browser verification of the local
HTML is not claimed. These checks do not prove every curve optically perfect.

This publication has **not** had a fresh full Google Fonts package QA run.
The old sixteen stock NAM/tofu failures and historical WARN totals must not
be presented as new 1.006 results. No upstream serving rollout or acceptance
is inferred from the local tests.

## Google Fonts submission

As checked on 2026-12-04, [issue #11082](https://github.com/google/fonts/issues/11082)
is open and in the icebox following the maintainer's reopening for continued
development. The earlier [import PR #11086](https://github.com/google/fonts/pull/11086)
remains closed and unmerged. The current font files and explanation are supplied
through the existing issue; design inclusion remains subject to Google's review.

The repository continues to disclose Yurii Tor's creative direction and
AI-assisted outline programming/engineering in [provenance](../PROVENANCE.txt).
SIL OFL 1.1, the existing attribution and the absence of a Reserved Font Name
are unchanged.
