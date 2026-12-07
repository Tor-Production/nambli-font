# Nambli 1.011 - publication update

2026-12-08. The owner requested publication of the reviewed 1.011 fonts on the
existing Tor Production website and GitHub, with an update to the existing
Google Fonts submission. This is a project/design-review update; historical
release v1.0.0 and its assets remain preserved.

## Files

- [12 TTF + 12 WOFF2 fonts, OFL and checksums](../../fonts/candidates/1.011/Nambli-1.011-review.zip).
- [TTFs](../../fonts/candidates/1.011/ttf), [webfonts](../../fonts/candidates/1.011/webfonts), [checksums](../../fonts/candidates/1.011/SHA256SUMS.json).
- [Current editable UFO sources](../../sources/ufos) and [build instructions](../../sources/BUILDING.md).
- [Offline comparison ZIP](../../fonts/candidates/1.011/Nambli-1.011-Comparison.zip).
- [Latest changed symbols: 1.010 / 1.011 / Comfortaa](../owner-refinement-1.011/review/Nambli-Changes-1.011.html).
- [Complete repertoire: 1.011 / Comfortaa / Courier New](../owner-refinement-1.011/review/Nambli-All-Comfortaa-Courier-1.011.html).
- [Live specimen](https://torproduction.com/namblifont).

Extract the comparison ZIP and open either HTML locally. Each page contains
its own Nambli/Comfortaa outline data. Courier New uses the installed local
font, with an explicit unavailable state. Reference licenses are included.
Comfortaa has five available upright weights; no Comfortaa italic or ExtraBold
is synthesized. The changed-only page covers the final comma pass, not every
change since the public 1.006 version.

## Changes since 1.006

The 12 styles now contain 1,074 encoded characters and 1,102 glyphs each.
All 1,073 previous codepoints remain. U+0252 LATIN SMALL LETTER TURNED ALPHA
is the sole addition. Modern Greek coverage remains monotonic.

- Cleaned and simplified outline nodes and repaired targeted line/curve joins,
  rounded terminals and small contour artifacts throughout the review rounds.
- Revised selected Latin and IPA shapes, including ligature joins, hooked
  letters, ogonek transitions and question-mark derivatives.
- Refined Greek alpha joins, mu's right terminal, pi width and the circular
  arcs of omega and omega-tonos, along with capital Omega transitions.
- Refined Cyrillic joins and proportions, including El, I, En, Ya and Nje.
- Refined punctuation and currency forms, including ampersand, peso and numero.
- Adjusted selected diacritic contours and attachment rather than applying
  blanket thickening. U+0326 remains a combining comma BELOW.
- Retained the owner's rounded design language, m/n construction and original
  baseline/x-height alignment; the rejected global overshoot is not included.

Native point counts across the twelve TTFs fall from 1,691,780 to 939,139
(44.49% fewer), and TTF bytes from 5,415,000 to 3,521,672 (34.96% smaller).
These are storage/node-cleanup measures, not a claim that every glyph was
visually redesigned. Some advance widths changed; kerning pair values remain
identical. See the [cumulative comparison report](cumulative-diff.json) and its
[reproduction notes](cumulative-notes.md).

## Final comma selection: 1.010 to 1.011

The owner selected experiment 10: the round head, right contour and rounded
tip are preserved, with a fuller, smoothly tapering tail root. The exact
selected native comma matches all twelve final fonts.

The same construction is applied to 30 encoded symbols per style:

| Group | Codepoints |
| --- | --- |
| Comma, semicolon, Greek question mark | 002C, 003B, 037E |
| Curly single/double/low/reversed quotation marks | 2018, 2019, 201A, 201B, 201C, 201D, 201E |
| Modifier comma/apostrophe signs | 02BB, 02BC, 02EE |
| Combining comma above and below | 0313, 0326 |
| N preceded by apostrophe | 0149 |
| Latvian comma-shaped forms under Unicode cedilla names | 0122, 0123, 0136, 0137, 013B, 013C, 0145, 0146, 0156, 0157 |
| Romanian comma-below letters | 0218, 0219, 021A, 021B |

The baseline inventory inspected all 13,224 glyph instances and 27,906 native
contours, including every unencoded glyph. It found 30 glyphs / 34 isolated
comma contours per face, with no missing or unexpected matches. True cedillas,
ogoneks, side carons, hook-above marks, straight quotes and guillemets are
separate designs and are not replaced merely because they look related.

Against 1.010, 360 family glyph instances change. The other 12,864 glyph
outlines and metrics remain exact. This preservation result does not describe
the broader 1.006 to 1.011 update.

## Verification and limits

The final local candidate passed exact editable-source/native-outline checks
for 13,224 glyph instances, structural/clipping checks, canonical NFC/NFD
shaping, direct comma-mark attachment and mark stacking. The final integration
audit verifies all 408 comma components and retention of the surrounding
letter bodies. Native proof images were inspected at large scale.
The HTML interface passes 165 behavioral/static assertions, including bottom
navigation, searching, zoom/pan and explicit missing-reference handling.

The publication additionally rebuilds the adopted canonical UFOs independently,
compares the results with the approved TTFs, verifies WOFF2 round trips and
repeat-build identities, and verifies download archives. The executed reports
accompany this publication; the commands below reproduce the publication gates.

```sh
python -m pip install -r requirements.txt
python sources/build_fontmake.py --output build-verification --reference-fonts fonts/candidates/1.011/ttf --verify-reproducible
python sources/verify_publication_1_011.py
node sources/test_refinement_1011_review.cjs documentation/owner-refinement-1.011/review/Nambli-Changes-1.011.html documentation/owner-refinement-1.011/review/Nambli-All-Comfortaa-Courier-1.011.html
python -m unittest discover -s sources -p test_run_qa.py -v
```

Use Python 3.12, Node.js 22+ and fresh build output directories. The historical
QA-runner tests check scope/exit handling; they do not run full Google Fonts QA.
Automated browser visual inspection is not claimed. Generic curvature flags
remain review leads rather than a guarantee that every curve is optically
perfect. An inherited ExtraBoldItalic a + combining-comma-below contact remains
documented; this comma pass preserves unrelated base attachment positions.

There has been no fresh full Google Fonts package QA run for 1.011. The old
16 stock failures and WARN totals belong to their dated packages/tools. No
upstream serving rollout or curatorial acceptance is inferred from local tests.
Native Greek design review is still needed, and polytonic coverage is not claimed.

## Submission and provenance

[Google Fonts issue #11082](https://github.com/google/fonts/issues/11082) is
open in the icebox as checked on 2026-12-08. The old import PR #11086 remains
closed and unmerged. This update continues in the existing issue as requested
by the maintainers. Design acceptance remains their decision.

SIL OFL 1.1, attribution and the absence of a Reserved Font Name remain unchanged.
The [provenance statement](../PROVENANCE.txt) continues to disclose Yurii Tor's
creative direction and AI-assisted outline programming/engineering. Comfortaa
is a visual comparison reference; its outlines are not imported into Nambli.
