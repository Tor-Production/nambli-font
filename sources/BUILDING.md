# Building Nambli 1.011

The twelve UFO3 directories in `sources/ufos` are complete editable static
masters: quadratic outlines, Unicode mapping, metrics, kerning and explicit
OpenType feature source. No installed font or reference binary is needed
to build them. The pinned Python toolchain is in `requirements.txt`.

```sh
python -m pip install -r requirements.txt
python sources/build_fontmake.py
```

This produces twelve TTFs and twelve lossless WOFF2 files in `build-fonts/`,
with exact source/compiled validation. Existing output fonts are never
overwritten. For a fresh independent build, comparison and repeat-build:

```sh
python sources/build_fontmake.py --output build-verification --reference-fonts fonts/candidates/1.011/ttf --verify-reproducible
python sources/verify_publication_1_011.py
```

Use a new output directory. Expect PASS in `build-verification/build-validation.json`;
the second build is in `build-verification-repeat/`. Reference fonts are only
validation inputs. Fontmake retains quadratic curves, explicit features and
source metadata; it does not transplant compiled layout from the references.
A fixed timestamp and pinned dependencies make builds reproducible.

Current publication records: [changelog and checks](../documentation/publication-1.011/README.md).
The two portable [comparison pages](../documentation/owner-refinement-1.011/review)
show the final 1.010-to-1.011 comma selection and the complete current repertoire.
Run their interface harness with:

```sh
node sources/test_refinement_1011_review.cjs documentation/owner-refinement-1.011/review/Nambli-Changes-1.011.html documentation/owner-refinement-1.011/review/Nambli-All-Comfortaa-Courier-1.011.html
```

Expect 165 behavioral/static assertions. This is not a browser rendering test.
Courier New comes from the user's installed font; missing references are marked.

The earlier construction scripts and historical validators below are retained
for their named versions. The canonical 1.011 build uses only current UFOs;
it does not need the local experimental revision trees. Historical Google Fonts
QA numbers must not be applied to the new files. No fresh full-package 1.011
Google Fonts QA pass is claimed.

## Historical validators

The following older validator applies only to preserved 1.001 fonts against the
1.000 release; it must not be used to approve the broader later visual changes:

```sh
python sources/validate_outline_candidate.py --baseline fonts/ttf --candidate fonts/candidates/1.001/ttf --output candidate-1.001-audit.json
```

The specialized validator allows exactly eight changed glyph/face pairs and
version 1.001, with unchanged character mapping, metrics, layout and kerning.
Its automated result does not determine visual approval; the owner's approval
is recorded separately in the dated adoption report. The preserved supplementary
OTFs remain version 1.000 and are not part of the candidate build.

For 1.003, use `validate_owner_revision.py` against the preserved 1.002 TTFs,
plus the unchanged `audit_visual_quality.py`. See
`documentation/VISUAL-QUALITY-1.003.txt` for exact commands and evidence.
The older `validate_visual_candidate.py` applies only to the preserved 1.002
experiment. Its sources are archived in `fonts/candidates/1.002/sources-1.002.zip`;
extract to a separate directory when reproducing that historical build.

## Binary QA

TTF-only QA does not validate the complete Google Fonts import package or its
serving subsets. Use a temporary `nambli` directory containing the twelve TTFs
to satisfy the profile's import-layout expectations:

```sh
python sources/run_qa.py --scope binary --family nambli --executable FONTSPECTOR_EXECUTABLE --output qa-binary
```

Replace `FONTSPECTOR_EXECUTABLE` with a real platform executable. The runner
passes explicit paths, so no shell wildcard expansion is required.

## Full Google Fonts package QA

Check out the actual Google Fonts submission. The family directory must contain
all twelve TTFs, `METADATA.pb`, `OFL.txt`, `article/ARTICLE.en_us.html` and every
referenced article image. Use the unsuppressed complete googlefonts profile:

```sh
python sources/run_qa.py --scope package --family GOOGLE_FONTS_CHECKOUT/ofl/nambli --executable FONTSPECTOR_EXECUTABLE --output qa-package-stock
```

The runner rejects missing inputs or a metadata/font-list mismatch; passes
article images explicitly; preserves raw JSON, stdout/stderr and native exit
status; records before/after SHA-256; and requires `googlefonts/tofu` to execute
without SKIP. It exits nonzero on any FAIL/ERROR/FATAL, unsuccessful native run,
missing report, skipped tofu, or changed input. Reuse of an output directory is
rejected. WARN/SKIP interpretation and Google acceptance remain separate.

Use `--mode offline` for a separately named run when network access is absent.
Network-related skips are then explicit. An offline run is not network QA.

Fontspector 1.8.0 was the baseline and latest stable CLI verified on 2026-10-07;
this is a dated historical observation, not a current-version claim. The old
1.000/1.001 package failed stock serving checks. The historical 1.006 publication did not
have a fresh full Google Fonts package run; do not apply the historical counts
to the new binaries. The closed Google import PR still contains 1.001 and is
not a current 1.011 test input. Local experiments must
use `--tool-kind patched-candidate` and a separately built executable/output;
they do not establish an upstream fix or service rollout. See
`documentation/google-fonts-qa/2026-10-07/REPORT.md` for the exact versions,
patches and results.

Run the scope/exit-code regression tests:

```sh
python -m unittest discover -s sources -p test_run_qa.py -v
```

These tests also cover absent/skipped tofu, native failure with a superficially
green report, changed inputs, article asset inputs, and output immutability.
On restricted hosts set `NAMBLI_QA_TMPDIR` to a writable scratch directory.

The subset/browser experiments and their limits are reproducible with
`sources/qa_subsets.py` and `sources/run_browser_qa.cjs`; see the dated report.
They use actual WOFF2 assets and compare glyph names/positions rather than
numeric glyph IDs across renumbered subsets. Firefox and Safari/iOS are not
claimed as tested when unavailable.

## Historical 1.000 review against v0.7.4

Run this section from a separate checkout of the preserved `v1.0.0` tag.
Its scope-specific validators are not applicable to the current 1.011 UFOs.

Extract the public v0.7.4 archive to a separate directory and locate its TTF
folder. Use that folder as the baseline (replace `BASELINE_TTF_DIRECTORY`):

```sh
python sources/verify_previous_release.py --baseline BASELINE_TTF_DIRECTORY --candidate fonts/ttf --report previous-release-comparison.json
python sources/make_review.py --baseline BASELINE_TTF_DIRECTORY --fonts fonts/ttf --output review-output
```

The comparison permits only the documented design repairs to `@`, `ɬ`, `Ɬ` and `į`;
every previous character mapping and metric must remain identical. It compares
exact curve geometry while ignoring redundant zero segments and contour start
rotation. The review page lists every new or changed outline, including
unencoded layout alternatives, with all twelve styles and language examples.

To compare the historical 1.000 refinement with its previously saved candidate, pass its
TTF directory as the baseline and add `--refinement --baseline-label previous-candidate
--filename Nambli-Refinement-Review.html`. This includes only changed shapes,
including unencoded alternatives. The committed refinement proof uses the
candidate from commit `671f777` as its baseline.

Check the refined font's actual language substitutions, combining-mark
stacking, loop contours and matching TTF/OTF feature tables with:

```sh
python sources/validate_refinement.py --fonts fonts/ttf --otfs fonts/otf --ufos sources/ufos --report refinement-language-check.json
```

Expect PASS for 216 shaping probes and 60 counter-topology checks across the
twelve faces. This check uses the same pinned Python requirements as the build.

## Historical construction sources

`build_family.py`, `master/`, and the earlier Python construction scripts retain
the development history. They are not the production entry point for this new
candidate and do not recreate all later language and layout additions by
themselves. The UFOs are the complete current editable masters.
Historical construction dependencies are retained in `requirements-design.txt`.

Supplementary CFF/OTF candidates were prepared through the construction
pipeline. The independently rebuilt and repeat-verified production formats in
this change are TTF and WOFF2. OTF conversion from the UFOs remains separate
follow-up work before claiming the same reproducible-build coverage for OTF.
