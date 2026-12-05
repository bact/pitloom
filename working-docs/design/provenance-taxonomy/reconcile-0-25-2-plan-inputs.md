---
Created: 2026-12-05
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence rulings: what goes to the plan, and what the sweep answered

See also: [reconcile-0-25-2.md](reconcile-0-25-2.md) (the rulings D1 to
D11; this page was its "Left to the plan" until 2026-12-05),
[licence-sweep.md](../../implementation/licence-sweep.md) (the harness,
the baseline on `main` and every number quoted here),
[asserter-licence.md](asserter-licence.md),
[licence-relation-handoff-prompt.md](../../implementation/licenseid/licence-relation-handoff-prompt.md)
(what is asked of LicenseID).

**Status:** the thresholds, rule X and its tie are ruled by the owner
(2026-12-05). Nothing is built: the values go into the code stage of the
claim model, with its plan and the owner's go.

Evidence words as on the rulings page; "sweep" is a number of
[licence-sweep.md](../../implementation/licence-sweep.md) (`main`
ba3e4075, LicenseID 0.10.1, 434 licence files, 258 distinct), read
there and not run again for this page.

## Left to the plan

- D3: the form of the value (one word, or a level and a kind in two
  keys), the key's name and where it sits.
- D8: the three thresholds. Ruled 2026-12-05 ("The thresholds", below);
  left: the tie-break of rule X and the second condition of "matches
  nothing".
- D10 beside: whether Pitloom's gate reads `similarity` in place of
  `score`. Ruled 2026-12-05: it stays on `score`.
- D11, confirmed by the owner (2026-12-05): "the element the SBOM is
  about" is the root of every target (a wheel, an sdist, a Git or PyPI
  URL too); the dependency setting reads files already on disk and
  fetches none; a licence file of a Hub model that cannot be fetched is
  a source outcome (C1) with a `WARNING:`, and the card's licence
  stands. Accepted with it: more Hub models end with a conflict and no
  concluded licence, where the card and the file differ. What each
  route does today is in the table below.
- Which outcomes end the search for the next file
  ([asserter-licence.md](asserter-licence.md), open decision 6).

**D11: the root's licence files today** (read on d60a1473, 2026-12-05;
the wheel row also run through `read_wheel`):

| Target | Licence files read to an id | Stated and file compared | Work for D11 |
| --- | --- | --- | --- |
| a project directory (`pyproject.toml`, Poetry, setuptools), the Hatchling hook | always (`apply_in_package_license_files`) | yes | none |
| an sdist | always (the same call, `extract/project/sdist.py`) | yes | none |
| a wheel | never: the files of its `.dist-info` are opened for the copyright notice only (`extract/wheel.py`, `apply_in_package_copyright`). Run: a wheel with the MIT text and a silent `METADATA` has no licence; one that states `Apache-2.0` has no conflict | no | read them to an id |
| `embed-wheel --project-dir` | the directory's files, as a second opinion (`_embed_overlay.add_concluded_license`); the wheel's own are not | the directory against the wheel's `METADATA` | the wheel's own files |
| a Hub model | only when the card's `license` is absent or vague (`huggingface_fetch._resolve_license`) | no | always read |
| a local model file or folder | none: `extract/model_target.py` has no licence reading; the licence is what the model file's own metadata states | no | a folder: read its licence files; a single file: none (ruled 2026-12-05) |
| a Git URL | as the target it resolves to (`git_target.resolve_git_target`): a project, always; a model, none | as that target | as that target |
| a PyPI URL | as the file downloaded (`_generators_pypi.py`, read 2026-12-05): a wheel goes to `generate_wheel_sbom_with_metadata`, never; an sdist to `generate_project_sbom`, always | as that target | as that target |
| an installed environment | its packages are dependencies (`deps_installed`, `with_dist_license_files`) | no | the dependency setting |

So "always for the root" is new work for three targets (a wheel, a Hub
model, a model folder), and the wheel is the largest gap: today its
own licence file never gives it a licence.

**Ruled 2026-12-05, a local model.** A folder given as the target is
the root, and the licence files right in it are its own. A single model
file given as the target has none: a `LICENSE` beside it may belong to
something else (a folder of downloads), so it is not read. The same for
a Git URL that resolves to a model: the folder, not a file's siblings.

**Asked 2026-12-05, to say which licence file is read.** Proposed for
the plan: one `INFO:` line for each licence file read for the root,
with its path (through `quote_source`) and what it gave (an id, or no
id and why), said once per file; D8's lines for a notice, a tie and a
near miss are then cases of it and not lines beside it. For a
dependency, under the setting, the same line only with `-v`: an
environment of 150 packages would else write 150 lines or more (agreed
by the owner). The skills that quote licence lines follow.

A first look at the catalogue (`src/pitloom/messages/`, d60a1473; the
plan reads it again): ten licence codes. Three are about a file or its
reading: `license-ambiguous/notice` and `license-ambiguous/several-texts`
(`INFO:`, subject `FILE`, said once per file and text) and
`license-detection` (a file over the size cap). The others are
`license-ambiguous` (several classifiers), `license-conflict`
(`project.license` beside classifiers), `license-expression-malformed`,
`license-expression-invalid` with `/resolved`, `license-db-missing`,
`license-db-unusable` and `license-relationship-invalid`. None says
that a licence file was read and what it gave, and the two `INFO:`
lines are of the condition `ambiguous`, which a file read to one id is
not: so the line needs a code of its own, with the same subject key,
and the wording of the notice line ("not concluded without a stated
licence that agrees") changes with D8a. None of the ten names the
conflict of a stated licence with a file (PIT-18; codes of other
families were not looked at).

## The thresholds (owner, 2026-12-05)

Each reads the `similarity` of the row LicenseID ranks first by `score`,
never the row with the highest `similarity`.

| For | Ruled | What the sweep shows |
| --- | --- | --- |
| D8a, a notice that is the whole file | rule X, below | 9 real files (4 distinct) declare `Apache-2.0` |
| D8b, a near miss (no id, `INFO:` with the nearest id) | first row under the gate, `similarity` at or over 0.80 | moves no file: none lies between 0.80 and the gate; no real near miss was seen, so the value rests on what it keeps out (packaging's pointer file, wrong id, 0.7441, is the highest) |
| D8b, "matches nothing" (a custom text) | `similarity` under 0.80, or no row | 26 real files, 19 distinct; needs a second condition, below |
| D10 beside: the gate | stays 0.85 on `score` | on `similarity` it would lose nine answers, seven of them a licence text held whole under other text |

### Rule X: a notice that is the whole file (D8a)

**Ruled.** Take out the lines Pitloom finds to be copyright notices,
then read the rest. The notice is the whole file, and declares its id
(`Method: matched`), when what is left is a fragment ranked first, with
`coverage` under 0.2 and `similarity` at or over 0.99.

**Why not one value of `similarity`.** The first value accepted,
`similarity` at or over 0.90 with `coverage` under 0.2, was withdrawn
the same day. On the clean header of the Apache License's appendix
(run 2026-12-05; the sweep has twelve such rows):

| Text | `similarity` |
| --- | ---: |
| the header alone | 1.0 |
| header, then "No commercial use." | 0.9332 |
| header, then "Not for military use." | 0.9305 |
| one copyright line, then the header | 0.9247 |
| header, then "Commercial use is prohibited." | 0.9233 |
| copyright line, header, "No commercial use." | 0.9091 |
| a title, two copyright lines, then the header | 0.8904 |

`similarity` falls with the number of words added, not with what they
say: a restriction of three words passes 0.90, and a title with two
copyright lines fails. Under 0.9472 (the header, then `NC`) benign lines
and restrictions are interleaved, and no value parts them. A threshold
is to be probed on the clean template, not only on a real file that
already scores lower.

**The value, 0.99.** After the strip nothing in the corpus lies between
0.9472 and 1.0, so the data cannot tell 0.95 from 0.99; 0.99 is the
strictest value that keeps everything that passes at all. In effect the
rule admits the licence's own header, copyright lines and white space,
and nothing else.

| After the strip (sweep) | `similarity` | By rule X |
| --- | ---: | --- |
| cachecontrol (3 copies), msgpack (4), sortedcontainers, watchdog | 1.0 | `Apache-2.0` |
| tzdata `LICENSE`: a title line is left | 0.9179 | a notice, no id |
| coverage `NOTICE.txt`: the header reworded | 0.8934 | a notice, no id |
| every restriction probe | 0.9472 at most | a notice, no id |

Benign lines that still cost, and keep a file out: a title (0.9305),
"All rights reserved." on a line of its own (0.9307), a URL (0.9234), a
"This product includes software developed by" sentence (0.8847).
`coverage` under 0.2 keeps truncated texts out after the strip too
(BSD-3-Clause without its disclaimer 0.4495, MIT without its warranty
0.5118); every notice is at 0.0596 or under.

**The tie (ruled 2026-12-05).** Every text that reaches 1.0 ties with
`FSL-1.1-ALv2`, whose text holds the same header (`score` 1.0 and
`similarity` 1.0 for both; `coverage` 0.0539 against 0.149). "Ranked
first alone" would admit no Apache notice at all. Ruled: this tie is
let through, on one condition for the plan: **the row is picked by a
rule of Pitloom's own that is stable, never by the order in which
LicenseID returns two rows of one score** (that order was not looked
up). Candidates for the plan to measure: the lower `coverage` (`Apache-2.0`
here, 0.0539), or the licence whose standard header the text is, if
LicenseID can say so. The
rule is to name what it does with a tie it cannot break (no id, as D8b),
and D8a's "must keep the `FSL-1.1-ALv2` kind out" now reads: an
`FSL-1.1-ALv2` notice is not read as `Apache-2.0`, and the reverse.

For the plan:

- Pitloom has no public "text without its notice lines"; the sweep
  dropped each line equal to a notice that
  `pitloom.extract.copyright_notices.find_copyright_notices` returns.
- A line the notice finder leaves out by its place (the FSF's own notice
  heading a GNU licence) and that is spelt like a notice elsewhere would
  go too. None is in the corpus.
- The rule was tried on the Apache header only, six real notices, all
  Apache 2.0. The header of no other licence was built beyond one GPL
  "or later" notice (1.0, and its tie is its twin).
- The strip without the tie rule would lose the four real notices that
  today read as notices only because a copyright line breaks the tie:
  the two land together.
- Candidate for the hand-off to LicenseID, not yet in the prompt: return
  the words of the input that the first row leaves unmatched, so that a
  restriction can be told from a title.

### "Matches nothing" needs a second condition

By the route that would read the file (sweep):

| Route | Files | Distinct | Which |
| --- | ---: | ---: | --- |
| the project route (16 exact names at the root) | 6 | 4 | certifi, packaging and sniffio `LICENSE`; the same names in vendored copies |
| the dependency route only (any `License-File`) | 20 | 17 | 14 prose files (`AUTHORS`, `CONTRIBUTORS`, `CHANGELOG`, `CODE_OF_CONDUCT`), a `NOTICE`, vendored copies |

So by the value alone every `AUTHORS` a wheel lists as a `License-File`
would become a custom text of a dependency that states nothing else.
The plan names the second condition (by the file's name, or by what it
holds) before D8b's custom text is built. Under the gate `similarity`
does not order right from wrong (certifi's MPL notice, right, is the
lowest at 0.4854), so no lower value does it.

## Found beside the sweep, for the plan

- **Two rules for which file is a licence file** (read on d60a1473): the
  project route reads 16 exact names at the root (`pick_license_names`:
  `LICENSE`, `LICENCE`, `COPYING`, `COPYRIGHT`, with no suffix or `.txt`,
  `.rst`, `.md`); the dependency route reads every `License-File`. So
  `LICENSE-MIT` and `LICENSE-APACHE` at a project's root are not read
  today. One rule for both routes goes with ruling 8 of 2026-12-03 (the
  file-name rule).
- **A variant notice beside the whole text is not seen** (run
  2026-12-04/05, LicenseID 0.10.1): an "or later" notice alone gives
  `GPL-2.0-or-later` with `variant_stated` true; the notice with the
  whole GPL 2 text, in either order, gives `GPL-2.0-only` with
  `variant_stated` false; `detect(variant="as-written")` on a text still
  gives `-only`. So `text-variant` needs the notice read as a statement
  of its own, and Pitloom derives the bare id itself (from `resolve()`),
  until LicenseID answers ask 3 of the hand-off prompt.
- **Metadata against a file read alone** (sweep): 32 pairs in 11
  installed packages; 15 would be conflicts that are no disagreement
  about the package's own licence (2 top-level files of another licence,
  13 files of bundled parts). The dependency setting of D11 needs a rule
  for which files speak for the package.
- **A tag alone in a file** (28 characters) gives nothing today:
  Pitloom's length test comes before LicenseID's tag row (the "statement
  missed" of D8 on the rulings page, now run).

## Corrections to the case table of the rulings page

The table "The project route, case by case" was written from the
functions read. Run by the sweep, three "today" cells read otherwise;
the proposed columns stand.

| Row | The table says, today | As run |
| --- | --- | --- |
| 10 | declared `GPL-2.0`, concluded `GPL-2.0-only` | the same, and a conflict Annotation (`GPL-2.0` against `GPL-2.0-only`) |
| 3, 11, 14 | the text states its variant: `text-variant` | does not happen with a whole text (the finding above). Row 3: declared `GPL-2.0-only`, `variant-default`. Row 11: as row 10. Row 14: declared and concluded `GPL-2.0-only`, no conflict |
| 15 | not read | declared as stated, concluded `GPL-2.0-only` by `stated-twin`, a conflict Annotation: the stated exception is dropped from the conclusion |

The sweep also ran what the table does not hold: every wheel root that
states nothing ends with no licence whatever its licence file holds, and
one that states a licence keeps it alone, with no conflict (D11's
largest gap).
