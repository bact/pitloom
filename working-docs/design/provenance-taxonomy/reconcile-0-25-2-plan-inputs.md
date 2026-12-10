---
Created: 2026-12-05
Last-Modified: 2026-12-08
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
(2026-12-05); a licence file that blocks (2026-12-07); the tie-break,
the second condition of "matches nothing" and a value that names no
licence (2026-12-08). Built since 2026-12-08 in the typed modules,
which nothing Pitloom writes reads
([licence-statements-typed.md](../../implementation/licence-statements-typed.md),
"Built 2026-12-08"): rule X, the tie-break, the block and the value
left out. Not built: the custom text and its second condition. The
wiring is the code stage of the claim model, with its plan and the
owner's go.

Evidence words as on the rulings page; "sweep" is a number of
[licence-sweep.md](../../implementation/licence-sweep.md) (`main`
ba3e4075, LicenseID 0.10.1, 434 licence files, 258 distinct), read
there and not run again for this page.

## Left to the plan

- D3: the form of the value (one word, or a level and a kind in two
  keys), the key's name and where it sits.
- D3: a value that names no licence beside one that does. Ruled
  2026-12-08 (below): it is no claim in a relation.
- D8: the three thresholds. Ruled 2026-12-05 ("The thresholds", below);
  the tie-break of rule X and the second condition of "matches
  nothing" ruled 2026-12-08 (below).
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

**Ruled 2026-12-08, a notice line with more on it.** A line goes only
when it is a copyright notice and nothing else: "Copyright 2020 Jane
Doe. Not for commercial use." stays in the text, so the file declares
none. Found by the review of the build, where the whole line was taken
out and the rest read 1.0. The test of "nothing else" errs towards
keeping the line
([licence-statements-typed.md](../../implementation/licence-statements-typed.md)).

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
LicenseID returns two rows of one score** (since read: the score, a deprecated id last, then the id's spelling).
D8a's "must keep the `FSL-1.1-ALv2` kind out" now reads: an
`FSL-1.1-ALv2` notice is not read as `Apache-2.0`, and the reverse.

**The tie-break (ruled 2026-12-08): named in the text.** Of the rows
tied at the top, a twin counted as the same text, the id is the one
whose licence the text names: the words of its name in the licence list
up to its version ("apache license", "mozilla public license") stand in
the text in that order. One row named gives that id; none or several
give no id, and the file is then one that gives no id with candidates
(the ruling of 2026-12-07, below). Measured in
[licence-sweep-thresholds.md](../../implementation/licence-sweep-thresholds.md):

| Text (after the strip) | Tied at 1.0 | Lowest `coverage` | Named in the text |
| --- | --- | --- | --- |
| the Apache header (9 real files, 4 distinct) | `Apache-2.0`, `FSL-1.1-ALv2` | `Apache-2.0` | `Apache-2.0` |
| the GPL 3 notice of "How to Apply These Terms" | `GPL-3.0-or-later`, `LGPL-3.0-or-later` | `LGPL-3.0-or-later`: wrong | `GPL-3.0-or-later` |
| the MPL 1.1 header | `MPL-1.1`, `NPL-1.1` | `NPL-1.1`: wrong | `MPL-1.1` |
| MIT fragments (the grant alone, the warranty alone) | four or five texts | `FSL-1.1-MIT`: wrong | no id |

Limits, for the plan: it is a match on normalised words; where the name
ends is cut at the first number, checked on these names only; no real
file but the Apache ones ties at the top, so the other rows are built
texts.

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
Under the gate `similarity` does not order right from wrong (certifi's
MPL notice, right, is the lowest at 0.4854), so no lower value does it.

**The second condition (ruled 2026-12-08): the file's name.** A file
that matches nothing is a custom text only when it is named as a
licence file: `LICENSE`, `LICENCE`, `COPYING` or `COPYRIGHT`, alone or
set off by `-`, `_` or `.`, at any depth. `NOTICE` is not in the list
(ruled with it): a `NOTICE` holds attribution, not terms. Any other
file that matches nothing gives no licence claim, with the `INFO:` line
of its reading; the file itself stays in the SBOM. As built, and not
yet ruled by the owner: the code takes no name with an HTML or XML
suffix as a licence file's (`LICENSE.html`, `COPYRIGHT.html`; `.md`
and `.rst` are taken), and REUSE's
`LICENSES/<id>.txt` files are not covered by this rule. Measured (the
thresholds report, 28 real files that match nothing, split by hand
into 12 licence-like and 16 prose):

| Second condition | Licence-like kept, of 12 | Prose kept, of 16 |
| --- | ---: | ---: |
| the name, with `NOTICE` | 12 | 0 |
| the name, as ruled | 11 (cyclonedx-python-lib's `NOTICE` gives no claim) | 0 |
| LicenseID gives any row | all (counted as 5 distinct) | 0; of the built texts it loses 2 of 6 custom and keeps a README |
| holds a licence word | all (5 distinct) | 4 |
| the project route alone | 3 | 0 |

Accepted with it: a custom licence in a file of another name (`EULA`,
`TERMS.txt`) listed as a `License-File` gives no claim (none in the
corpus). For the plan: one name rule for both routes (ruling 8 of
2026-12-03, and the first item of "Found beside the sweep").

### A licence file that points to another licence blocks (owner, 2026-12-07)

Asked after the review of the typed modules
([licence-statements-typed.md](../../implementation/licence-statements-typed.md),
decisions 5 and 6), where a notice under the threshold, or a tie, that
names another licence "gives nothing and the other statements decide".
Run on `main` a205682d, `MIT` stated:

| `LICENSE` holds | Its reading | Concluded as built |
| --- | --- | --- |
| a copyright line, then the Apache header | notice, declares `Apache-2.0` (0.9247) | none: `differs` |
| the Apache header, then a restriction | notice, no id (0.8875) | `MIT`, `sole-statement` |
| the clean Apache header | tie, `Apache-2.0` and `FSL-1.1-ALv2` | `MIT`, `sole-statement` |

One line of text turned a conflict into a confident `MIT`, and a
notice that differs in the variant or the exception blocked while one
of another licence did not.

**Ruled.** A licence file of the element that gives no id (a notice
under the threshold, a tie, a near miss) and whose every candidate
conflicts with the licence the other statements would conclude blocks
the conclusion: nothing is concluded, and the reason names the file.
The declared licence stands as stated; D8's `INFO:` line for the file
is unchanged. A file that names no candidate at all (no match, not
read) blocks nothing.

Ruled with it on 2026-12-08, after the review of the build: the same
holds for any statement of the element that declares none and names
candidates, not a file only (a long `License` value that is an Apache
header with a restriction); and the candidates are held against the
statement the others conclude by, so a vaguer statement that agrees
with a candidate does not lift the block.

For the plan: the reason's spelling; whether the blocked case writes a
conflict record or only the reason (the file declares no id, so there
is no second value to record); a tie of which one candidate agrees
still settles by `stated-tie`.

### A value that names no licence is no claim in a relation (owner, 2026-12-08)

By D3 a statement that names no SPDX licence (the classifier
`BSD License`, `Public Domain`, `PSFL`, `Expat license`) relates as
`unknown` to every other, and `unknown` is a conflict. LicenseID 0.10.1
has no family data, so `BSD License` cannot be held against
`BSD-3-Clause`. Measured on the typed modules
([licence-statements-typed-digest.md](../../implementation/licence-statements-typed-digest.md)):
41 of 164 real distributions conclude nothing, 28 of them by such a
value alone.

**Ruled.** A value that names no licence is left out of the relations:
it neither agrees nor conflicts. It is still recorded as declared, as
read, and an `INFO:` line says that it was left out and why. Of the 28,
16 then conclude by the statements that agree and 12 have one statement
left, which the sole-statement rule decides as for any other element.

Accepted with it: `BSD License` beside an MIT text is a contradiction
that is not seen until LicenseID has family data. With that data the
value becomes a statement at the family level: beside `BSD-3-Clause` it
is `silent` at the member and corroborates; beside `MIT` it `differs`
and blocks. A value of no family stays under this ruling.

For the plan: a test that pins `BSD License` beside `MIT` as left out,
so that the change is seen on the LicenseID upgrade that brings
families, and a before/after sweep on that upgrade; the ask for family
data goes into the hand-off prompt; how many of the 28 would turn into
a conflict was not measured.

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
