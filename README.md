# Nambli

Nambli is a rounded display font family with Latin, Cyrillic and Modern Greek coverage,
developed under the creative direction of **Yurii Tor**, with AI-assisted
outline programming and engineering.

![Nambli family specimen](documentation/specimen.png)

Six weights — Light, Regular, Medium, SemiBold, Bold and ExtraBold — each have
an italic companion. The family is intended for branding, headings and short
text. The current font version is **1.006**, with **1,073 encoded characters
and 1,101 glyphs per style**. Its twelve TTFs and twelve WOFF2 files are offered
under SIL OFL 1.1. Greek coverage is Modern Greek monotonic; polytonic coverage
and native Greek design approval are not claimed.

## Current fonts — 1.006

Download the [1.006 package](fonts/candidates/1.006/Nambli-1.006-review.zip)
(twelve TTFs, twelve WOFF2 files, OFL and SHA-256 checksums), or inspect the
[individual TTFs](fonts/candidates/1.006/ttf) and
[WOFF2 files](fonts/candidates/1.006/webfonts). Install the TTFs for desktop use;
use WOFF2 for self-hosted websites. The [live specimen and downloads](https://torproduction.com/namblifont)
are hosted on Tor Production's existing website.

Since the previously shared 1.003 candidate, the family adds Modern Greek,
fractions, punctuation and currency symbols, with further work on circular
bowls, joins, hooks, terminals, diacritic weight and attachment. The original
`m`/`n` construction and baseline/x-height alignment are retained. The rejected
global overshoot experiment is not included. The final 1.006 pass removes
protruding joins in α/ά and raises the crossbar of ð clear of its bowl in every
weight and italic.

Complete current editable masters are in [`sources/ufos`](sources/ufos).
See the [publication record and changelog](documentation/publication-1.006/README.md),
[verified build record](documentation/owner-refinement-1.006/STATUS.md),
[before/after comparison](documentation/owner-refinement-1.006/review/Nambli-Corrected-Comparison.html)
and [unchanged-symbol inventory](documentation/owner-refinement-1.006/review/Nambli-Unchanged.html).
The comparison includes Comfortaa as a visual reference and supports all twelve
Nambli styles; download the review directory to open its HTML with its assets.

Version 1.006 is the current project/website update, not a new Google Fonts
catalog release. The existing **v1.0.0** tag and release assets remain preserved
with font version 1.000. The legacy `fonts/ttf`, `fonts/webfonts` and
supplementary `fonts/otf` directories also remain historical 1.000 files;
use `fonts/candidates/1.006` for the current fonts. No 1.006 OTF build is offered.

## Preserved design history

The [1.003 visual revision](documentation/VISUAL-QUALITY-1.003.txt) and its
[review package](fonts/candidates/1.003/Nambli-1.003-review.zip) preserve the
earlier contour smoothing, distinct missing-glyph symbol and selective
side-caron corrections. Its historical statement that the website was unchanged
describes that publication's date. The rejected 1.002 overshoot experiment and
editable-source ZIP remain in `fonts/candidates/1.002`.

## Previously approved candidate — 1.001

The owner approved the eight contour changes on 2026-10-08. Those editable
sources are preserved at commit `0d5deb9`; the version **1.001** TTFs and WOFF2 files are
isolated in `fonts/candidates/1.001/ttf` and `fonts/candidates/1.001/webfonts`.
The existing `fonts/ttf`, `fonts/webfonts` and supplementary `fonts/otf`
retain released version 1.000. No 1.001 OTF build or public release is claimed.

The owner also reports submitting the Google Fonts designer profile form.
Catalog publication is pending. See the [adoption record](documentation/google-fonts-qa/2026-10-08/adoption-1.001/REPORT.md)
for build, package QA and remaining upstream work.

## License and attribution

The font software and original project sources are offered under the
[SIL Open Font License 1.1](OFL.txt), without a Reserved Font Name.
Commercial design use, embedding, modification and redistribution are allowed
under the license. The font may not be sold by itself; bundling with other
software is permitted. This does not license unrelated Nambli branding assets.
Yurii Tor is listed in [AUTHORS.txt](AUTHORS.txt).

See [provenance](documentation/PROVENANCE.txt) for the role of AI tools and
the human contribution. No government registration or judicial determination
of authorship is claimed by this repository.

## Source and build

The twelve editable UFO3 masters in `sources/ufos` include the complete current 1.006
outlines, metrics, Unicode mapping, kerning and OpenType feature source. Build
them with the pinned Fontmake toolchain:

Install Python and the packages in `requirements.txt`, then run:

```sh
python -m pip install -r requirements.txt
python sources/build_fontmake.py
```

The build writes TTF and WOFF2 files into `build-fonts/`, validates them against
their editable sources, and leaves committed font files untouched. See
[building and validation instructions](sources/BUILDING.md) for the repeat-build
check and the distinction between the current production pipeline and historical
construction scripts. The latter remain in `sources/`, with the historical
master in `sources/master`.

## Google Fonts status

**Not yet included in Google Fonts.** The family was submitted in
[google/fonts#11082](https://github.com/google/fonts/issues/11082). Yurii Tor's
Individual CLA was verified on 2026-10-07. Submission and a signed CLA do not
establish curatorial acceptance.

As checked on **2026-12-04**, issue #11082 is open and has been placed in the
icebox after the maintainer reopened it for continued development. The earlier
[import PR #11086](https://github.com/google/fonts/pull/11086) remains closed
and unmerged. Updates belong in the existing submission issue until the team
invites an import. The repository's current 1.006 source/build checks do not
constitute a new full Google Fonts package QA pass or resolve historical
serving-subset findings. See [Google Fonts status](documentation/GOOGLE-FONTS-STATUS.txt)
for the current status followed by dated historical evidence.
