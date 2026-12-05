---
Created: 2026-12-04
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reconciling 0.25.2 with the claim model: the rulings of 2026-12-04

See also: [handover-0-25-2.md](handover-0-25-2.md) (the nine points this
page answers), [README.md](README.md) (the claim model and the keys),
[asserter-licence.md](asserter-licence.md) (the licence relationships and
the rulings of 2026-11-16 to 2026-11-23),
[asserter-licence-points.md](asserter-licence-points.md),
[conflict.md](conflict.md) (the selection rules), [change.md](change.md),
[method.md](method.md), [basis.md](basis.md),
[licence-variant-evidence.md](../licence-variant-evidence.md) (option G),
[licence-families-handoff.md](../../implementation/licenseid/licence-families-handoff.md)
(the relation between two licences, asked of LicenseID),
[licenseid-0-10-1-adoption.md](../licenseid-0-10-1-adoption.md).

**Status:** ruled by the owner on 2026-12-04, D1 to D11, one by one
("The rulings", near the end); where a section above that one says
"proposed", the ruling took it unless the table says otherwise (D8, D9
and D11 differ). Nothing is built. The page reads the code of `main`
d60a1473 (release 0.25.2, LicenseID 0.10.1) against the claim model; its
second version took in an independent review (ten findings), its third
the owner's direction (next section). The code stage starts only after a
plan of its own and the owner's go.

Evidence words: "read" (the function was opened on d60a1473), "hand-over"
(said by [handover-0-25-2.md](handover-0-25-2.md), not read again), "run"
(with what).

## The owner's direction (2026-12-04)

1. **When Pitloom can conclude a licence confidently, it concludes it and
   records it in the SBOM.** By default, not on request.
2. **Declared is what was stated, in its canonical spelling, and nothing
   more.** A package that states `GPLv2` declares `GPL-2.0`, with no
   `-only` and no `-or-later`.
3. **Concluded may differ from declared.** A strong signal from another
   supporting source, or a conservative convention chosen by a setting,
   turns it into `GPL-2.0-or-later` or `GPL-2.0-only`. This is option G
   of 2026-11-19 ("declared as read, concluded only on evidence").
4. **Two licences can agree at several levels**: exactly; in the family
   but not in the details; in the core licence but not in an exception
   (`WITH`). The provenance design is to carry that, with the licence
   families asked of LicenseID.

Run for item 2 (LicenseID 0.10.1, 2026-12-04): `resolve("GPLv2")` and
`resolve("GPL-2.0")` both give `GPL-2.0`, category `assumed_only`;
`GPLv2 or later` gives `GPL-2.0-or-later`. LicenseID 0.10.1 has no
`in_family`, `family_of` or `relation`; `BSD License` and `Apache
Software License` are `unresolved`.

## The clash in one sentence

0.25.2 answers "why is this the licence?" with one key, `Rule`, on every
licence read from a file, declared or concluded. The claim model keeps
`Rule` for a selection and says that agreement writes no rule
([conflict.md](conflict.md), "What is recorded", items 3 and 5); ruling 2
of 2026-12-03 puts a `Rule` on a concluded licence. So the rule ids move
from the declared claim to the conclusion, where one is made.

## The seven rule ids on the facets

On the declared side `Asserter: originator` and `Basis: declared` hold
for all seven: the file is the originator's (ruled 2026-11-16, form A of
2026-11-21).

| 0.25.2 `Rule` | What decided (read: `_license_text_match._one_text`, `_decide`; `_license.license_from_candidates`) | The declared claim | As the rule of a conclusion |
| --- | --- | --- | --- |
| `stated-in-file` | the file's whole text is one id or expression; a `CITATION.cff` or `codemeta.json` `license` | `Method: read` (the default) | no: `sole-statement` |
| `single-text` | one whole text, no twin | `Method: matched`, `Technique: license-text`, `Tool` | no: `sole-statement` or `statements-agree` |
| `variant-default` | twins share the text, nothing picks: LicenseID's default | `matched`; the bare id, no variant (option G) | yes: the convention picked the variant |
| `text-variant` | the text states its own variant | `matched`; the variant is the originator's words | yes, when it narrows a bare stated id |
| `stated-twin` | twins share the text; the stated id is one of them | the file supports both twins | yes: the stated id narrows the text |
| `stated-agrees` | only a notice or fragment; a stated id agrees | the file is a notice, with its coverage | yes |
| `stated-tie` | two texts ranked first; the stated id is one of them | the file holds both texts | yes |

What the file alone supports (both twins, a notice, one of two texts) is
recorded with the match on the file's source, where the quality of a
match is quoted anyway (ruled 2026-11-20). The user-facing page
(`docs/licence-decision-rules.md`) keeps its rows. Rule 10 of the README
(a released term is never renamed) starts with the first release that
writes the new vocabulary, so 0.25.2's ids may still move once (D2).

## How two licence statements relate

A relation between two statements about one element, after each is read
to its canonical form. It decides whether there is a conflict and
whether Pitloom may conclude.

The hand-off's words `narrowing` and `widening` each held two senses
(owner, 2026-12-04): a family against its member, where one side says
less, and `-only` against `-or-later`, where both sides are specific
and say different things. **Proposed instead:** a licence statement has
four levels, family, member (the version), variant and exception; the
relation names the first level at which two statements part, and how.

- **`silent`:** one side says nothing at that level; the other adds a
  detail and nothing against it.
- **`differs`:** both sides say something at that level, and not the
  same.

| First level that parts | `silent` | `differs` |
| --- | --- | --- |
| family | - | `Apache Software License`, the MIT text |
| member | `BSD License`, the BSD-3-Clause text | `BSD-2-Clause`, the BSD-3-Clause text |
| variant | `GPL-2.0`, a text with an "or later" notice; `LGPL-3.0-or-later`, the bare LGPL 3 text | `LGPL-3.0-only`, a text with an "or later" notice |
| exception | `BSD License`, a text with an exception | `GPL-2.0-only`, `GPL-2.0-only WITH Classpath-exception-2.0` |
| none | `same`: equal after normalisation (`MIT`, the MIT text) | |

`unknown` stands apart: the family of one side is not known.

Two rules follow, one line each:

- **Conflict:** `differs` at any level is a conflict record, which names
  the level; `unknown` is one too. `silent` and `same` are none: `same`
  is agreement, recorded once; `silent` is recorded as the relation.
- **Conclusion:** from `same`, that licence; from `silent`, the more
  specific side; from `differs` or `unknown`, nothing (for the variant
  level this is the ruling of 2026-11-23).

A full SPDX id with no `WITH` states that there is no exception, so
against the same id `WITH` one it `differs` (D4); only a name that is
not an SPDX id (a classifier, a free text) can be `silent` there. An
expression of several terms is compared term by term (D6).

**Mapping to SKOS (loose).** With the stated value as subject: `same`
is `skos:exactMatch`; `silent` is `skos:narrowMatch` when the subject is
the silent side and `skos:broadMatch` when the object is; `differs` has
no mapping property (`skos:relatedMatch` at most, where the family
agrees), since SKOS relates concepts and does not say that two
statements conflict. `skos:closeMatch` has no use here: the twins of
one text are not close in meaning. By SKOS's convention the mapping
properties link concepts of two schemes (a classifier and an SPDX id);
within the SPDX list the like terms are `skos:broader` and
`skos:narrower`. The record of a relation (subject, predicate, object,
how it was found) has the shape of an SSSOM mapping.

The family and member levels are LicenseID's to define, and Pitloom
keeps no table of families (the hand-off's rule). What Pitloom can tell
today without it: `same`; the variant level, from the twins of one text
(`same_text`), a text that states its variant (`variant_stated`) and a
bare deprecated id (`assumed_only`, `deprecated_ambiguous`); the
exception level, from the `WITH` operand of the expression. The form of
the value (one word such as `variant-differs`, or a level and a kind
in two keys), the key's name (`Relation`, as the hand-off suggests) and
whether it sits on the second source or on the conflict record are the
plan's (D3).

## When Pitloom concludes

**Proposed.** Pitloom writes `hasConcludedLicense` by default, for the
main package and for a dependency alike, when one of these rules gives
one licence; the rule is the `Rule` of the conclusion. The claim is
`Asserter: sbom-tool`, `Method: synthesized` (composed from the
originator's statements), `Basis: inferred` ([basis.md](basis.md),
rule 5). A value the SBOM author supplies (`license_concluded=`, #570)
is `sbom-author` and wins.

| `Rule` | Confident because | Concluded |
| --- | --- | --- |
| `sole-statement` | one declared licence, one source, with its variant where it has one | that licence |
| `statements-agree` | several sources, relation `same` | that licence |
| `stated-twin`, `stated-agrees`, `stated-tie` | a stated id narrows what the file alone supports | the stated id |
| `text-variant` | the text's own words narrow a bare stated id, or a bare text | the text's variant |
| `narrowed` (with LicenseID's families) | the metadata names a family and is `silent` on the member; a file gives it | the file's id |
| `variant-default` | a convention, by a setting: nothing states the variant | the bare id with the variant of the setting (D1) |

No conclusion, said once per element at `INFO:` with the reason:
a relation that `differs` at any level, or `unknown`; a file of
several texts; a notice no stated id agrees with; a tie nothing breaks.
A setting switches every conclusion off, for an author who wants only
what the sources say.

`variant-default` is the one rule that rests on no evidence. It is kept
apart by its name, and its conclusion is the only place a guessed
variant appears: never in a declared licence.

## The project route, case by case

S is the licence the manifest states; F is the file's reading. "Today"
is read from `apply_in_package_license` and `build_license_elements`:
with S stated, the file's reading is the concluded licence, and a
conflict Annotation is written when the two values differ.

| # | Stated | File | Today | Proposed declared | Proposed concluded |
| --- | --- | --- | --- | --- | --- |
| 1 | none | one whole text | declared F, `Rule: single-text` | F | F, `sole-statement` |
| 2 | none | twins, no variant in the text | declared F (`-only`), `Rule: variant-default` | the bare id (`GPL-2.0`) | by the setting: `GPL-2.0-only`, `variant-default` |
| 3 | none | the text states its variant | declared F, `Rule: text-variant` | F, with its variant | F, `sole-statement` |
| 4 | none | an id line, `CITATION.cff`, `codemeta.json` | declared, `Rule: stated-in-file` | the value | the value, `sole-statement` |
| 5 | none or S | a notice no stated id agrees with | no licence from it, one `INFO:`; the next file is read | D8 | none from it |
| 6 | none or S | a tie nothing breaks; a first row under the gate | no licence from it, nothing said; the next file is read | D8 | none from it |
| 7 | any | several texts | none, one `INFO:`; the search ends | none, until the file-name rule (ruling 8 of 2026-12-03) | none |
| 8 | S | one whole text of S | declared S, concluded S | S, two sources | S, `statements-agree` |
| 9 | S, with its variant | twins, a notice or a tie that S settles | declared S, concluded S with the rule | S, two sources | S, with that rule |
| 10 | `GPL-2.0` (written `GPLv2`) | the bare GPL 2 text | declared `GPL-2.0`, concluded `GPL-2.0-only` (not run) | `GPL-2.0`, two sources | by the setting: `GPL-2.0-only`, `variant-default` |
| 11 | `GPL-2.0` | the text with an "or later" notice | declared `GPL-2.0`, concluded `GPL-2.0-or-later`, `text-variant` (not run) | `GPL-2.0` and `GPL-2.0-or-later`, variant `silent`, no conflict | `GPL-2.0-or-later`, `text-variant` |
| 12 | S | one whole text, or an id line, of another licence | declared S, concluded F, a conflict Annotation | S and F, a conflict record, family or member `differs` | none |
| 13 | S | twins of another licence | declared S, concluded F (`-only`), a conflict Annotation | S and the bare id of F, a conflict record, family or member `differs` | none |
| 14 | S (`-only`, spelled out) | the text states `-or-later` | declared S, concluded F (`text-variant`), a conflict Annotation | S and F, variant `differs`, `incompatible` | none |
| 15 | S | the text of S with an exception, or S `WITH` an exception against the plain text | not read for this page | both, a conflict record, exception `differs` | none (D4) |
| 16 | S, an expression (`MIT OR Apache-2.0`) | one whole text of one of its ids | declared S, concluded F, a conflict Annotation (the values differ) | S; the file corroborates one term (D6) | S, `statements-agree`, when each file corroborates a term |

Rows 10 and 11 are the owner's example. What changes against today:
the declared licence loses a guessed variant (rows 2, 10, 13); rows 12
to 16 lose a concluded licence that was only the other statement; rows
1, 3 and 4 gain one; every conclusion names its rule.

## Dependencies and the Hub

Read: the dependency route reads a distribution's licence files only
when its Core Metadata names no SPDX licence
(`_deps_license_files.license_from_dist_files`), with the classifiers'
expression as stated; the Hub route reads them only when the card's
`license` is absent or vague (`huggingface_fetch._resolve_license`),
with nothing stated. So a stated id and a file are never compared
there, and most dependencies conclude by `sole-statement`.

- **A concluded licence for a dependency** follows from the direction,
  and gives BSI TR-03183-2 its distribution licence (hand-over). It
  reverses ruling 6 of 2026-12-03 ("the dependency route stays as #569
  built it, for now") and the line of option G "a dependency's licence
  is never concluded" (D5).
- **A family name beside a file** (`License: Apache Software License`,
  an Apache notice or text in the files): member `silent`, once LicenseID
  has families; until then as today (two declared, or the files'
  licence).
- **An agreeing `License` header folded into the file's id (D7).**
  Proposed: ruling 1 of 2026-12-03 read strictly. A header that holds a
  licence body is read on its own; when its id equals the file's, there
  is one declared licence with two sources (`same`), and nothing is
  folded. `Normalized-From` on that route goes. To measure first:
  headers that read as the file's licence only with the classifiers as
  a hint.
- **Reading files beside a stated id** finds a `silent` relation or a
  conflict, as the project route does. Ruled (D11): always for the
  element the SBOM is about, a Hub model included; for a dependency
  only when a setting asks.

## The other points of the hand-over

**`{file = ...}` in `project.license`.** Proposed: the claim is the
manifest's, `Location: project.license.file`, `Method: matched`,
`Basis: declared`; the same file found again as a licence file is a
second source of it. A choice of the plan.

**Outcomes that give no licence (D8).** Two rulings meet. 2026-11-20
(the gate, item 3): a file that does not pass, where no other statement
names a licence, is declared as a custom text
(`LicenseRef-loom-text-...`), a notice or a pointer included; beside a
statement it is recorded as a licence file with no id. 2026-12-03,
rulings 4 and 5: a notice no stated id agrees with gives nothing and is
said at `INFO:`. Neither half of 2026-11-20 is built. Ruled (D8a, D8b):
the file is always recorded as a licence file; a notice that is the
whole file declares its id; a notice beside other text, a tie and a near
miss give no id and no custom text, each said once per file at `INFO:`
(a tie as `license-ambiguous/tie`, the ids sorted; a near miss with the
nearest id); the custom text stays for a file that matches nothing. A
file of under 100 characters that is only an `SPDX-License-Identifier`
line (hand-over) is a statement missed: read the tag before the length
test.

**An `SPDX-License-Identifier` tag in a licence file (D9).** Run
2026-12-04: LicenseID returns only the tag's row (`method` `tag`,
`exact` true, no `texts`), also for an `Apache-2.0` tag over the MIT
text; Pitloom records its id as `single-text` (hand-over). Ruled: the
tag is the originator's own statement, `Method: read`, `Location` the
tag. The text beside it is a second statement; Pitloom does not read it
itself, LicenseID is asked to report `texts` on a tag row, and the case
gets a known-bug entry until then.

## What LicenseID 0.10.1 adds to the plan

- **Quote `exact` and `similarity`, not `score` (D10).** Ruled
  2026-11-20: every text match quotes `exact` and `score`. Since 0.10.1
  `score` ranks and is 1.0 for a first text held whole whatever follows
  it; closeness is `similarity` and `exact` (LicenseID's reply of
  2026-12-03). Pitloom reads neither today (read).
- **The bare id for a text.** Option G takes it from `resolve(<family>)`,
  or from a `variant` option of `detect()` (said for 0.9.0; not run on
  0.10.1). The six GFDL families have no bare id: open in option G.
- **`Tool` on the Hub route** (PIT-11): one builder for every route.
- **Step kinds**: `whitespace` is a step of form; `trust` is per value
  and Pitloom does not read it ([change.md](change.md), run 2026-12-04).

## Measured for the rulings (LicenseID 0.10.1, 2026-12-04)

`coverage` is the input's words over the words of the licence text
compared (`licenseid/similarity.py`, `calculate_base_similarity`; capped
at 1 in the public result): a size, under 0.8 for a fragment, and no
measure of fit. `similarity` is the fit; `score` "ranks, and is no
measure of fit" (`licenseid/types.py`).

| Input | `coverage` | `similarity` | `score` |
| --- | --- | --- | --- |
| the 12-line Apache header alone (82 words) | 0.0564 | 0.9247 | 1.0 |
| the header, then a Commons Clause condition | 0.0922 | 0.7440 | 0.9187 |
| the header, then "the remainder is proprietary" | 0.0809 | 0.7947 | 0.9187 |
| the header, then both | 0.1166 | 0.6333 | 0.9187 |
| the MIT text with a copyright line | 1.0 | 0.9787 | 1.0 |

Other text after a notice raises `coverage`, lowers `similarity` and
leaves `score` above Pitloom's gate of 0.85. For the header alone the
second row is `FSL-1.1-ALv2`, whose `similarity` (0.9663) is above
Apache-2.0's. One sentence ("Licensed under the Apache License, Version
2.0. See ...", 9 words) is read by `method` `name`, with no `coverage`.

## The rulings (owner, 2026-12-04)

Given by the direction, and not asked again: Pitloom concludes by
default when confident; a declared licence never carries a guessed
variant; a conclusion may differ from the declaration. Agreed with it:
**declared** is LicenseID's reading of one statement taken alone (no
hint from another statement; Pitloom only gates it); **concluded** is
Pitloom's decision over every declared value, their relations and the
convention, with its `Rule`. So a stated id passed to the reading of a
file moves to the concluded side.

| # | Decision | Ruled | Goes against |
| --- | --- | --- | --- |
| D1 | The convention for a variant nothing states | a setting: `only` (the default, as 0.25.2 behaves), `or-later`, `none`; it changes the concluded licence only, by `variant-default` | 2026-11-19 (`-only` in the declared licence, marked `expanded`); ruling 7 of 2026-12-03 in part |
| D2 | The seven ids | none on a declared claim; five are rules of a conclusion; `single-text` and `stated-in-file` give way to `Method` on the claim and to `sole-statement` and `statements-agree` | the `Rule` of 0.25.2 |
| D3 | The relation between two statements | the first level that parts (family, member, variant, exception) and how (`silent`, `differs`), beside `same` and `unknown`; `differs` and `unknown` are a conflict that names the level, with no conclusion; a loose mapping to SKOS | the hand-off's `narrowing` and `widening` |
| D4 | A difference in an exception | a full SPDX id with no `WITH` states no exception: `differs`; only a name that is not an SPDX id is `silent` there | - |
| D5 | A concluded licence for a dependency | yes, by default, by the same rules | ruling 6 of 2026-12-03; option G, its last bullet |
| D6 | A file whose id is one term of a stated expression | it corroborates that term, compared term by term; no conflict; the conclusion is the stated expression, also when a term has no file | today's conflict Annotation |
| D7 | An agreeing `License` header | read on its own; two sources, `same`; no folding, no `Normalized-From` there; the sweep is its check before merge | item 2 of 2026-11-16, read loosely |
| D8a | A notice in a licence file | a notice that is the whole file declares its id (`matched`), judged by `similarity`, the threshold from the sweep, which must keep the `FSL-1.1-ALv2` kind out; a notice beside other text gives no id, said at `INFO:`. Until built, ruling 4 of 2026-12-03 holds | ruling 4 of 2026-12-03, in part |
| D8b | A tie; a file under the gate | a tie: no id, `INFO:` with the candidates. Under the gate: a custom text only for a file that matches nothing; a near miss gives no id, `INFO:` with the nearest. Both thresholds from the sweep | 2026-11-20, item 3, in part |
| D9 | A tag in a licence file | `read`; Pitloom does not read the text beside it; LicenseID is asked to report `texts` on a tag row | - |
| D10 | The quality quoted with a match | `exact` and `similarity`, one key for each number, so that another (`coverage`) can be added later | 2026-11-20 (`exact` and `score`) |
| D11 | Files read beside a stated licence | always for the element the SBOM is about: the main package, and a Hub model (new); for a dependency only by a flag or a setting, off by default. Later, not now: a local cache of stated id and licence files by package and version | - |

Two earlier rulings the direction sets aside, to be noted where they
stand: 2026-11-23, "no rule picks or combines for now, so Pitloom alone
writes no `hasConcludedLicense`" ([asserter-licence.md](asserter-licence.md),
the `sbom-tool` row), and option G's "no default `-only` conclusion"
(the convention of D1 is one, named and switchable). "Pitloom concludes
neither reading" of `-only` against "or later" (2026-11-23) stands:
row 14.

### Left to the plan

- D3: the form of the value (one word, or a level and a kind in two
  keys), the key's name and where it sits.
- D8: the three thresholds, each from the sweep: `similarity` for a
  whole-file notice, for a near miss, and for "matches nothing".
- D10 beside: whether Pitloom's gate reads `similarity` in place of
  `score` (the Commons Clause row above passes it at 0.9187).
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

## What this costs

Every proposal but the `INFO:` lines changes output: declared licences
that lose a guessed variant, concluded licences on most elements,
provenance keys (`Rule` on conclusions only, the relation, the match
facts) and two settings (the convention, the switch). By the rule for a
reversed reading, the plan runs the 301 licence files of the adoption
sweep and the fixture SBOMs through `main` and the tree and lists every
relationship that moves, before any of it is merged. The user-facing
pages that follow: `docs/licence-decision-rules.md`,
`docs/metadata-provenance-licences.md`, the licence message pages and
the skills that quote them. To hand to LicenseID with the families:
the levels in place of `narrowing` and `widening`, with the exception
level, and the variants in hand-off question 5.

## Not read for this page

- Rows 10, 11 and 15 "today": written from the functions read, not run.
- The file of under 100 characters (from the hand-over; the constant
  `_MIN_LICENSE_TEXT_LENGTH` was read, its path was not); `detect()`'s
  `variant` option on 0.10.1.
- How many of the 301 swept files hold a notice alone, a tag, or an
  exception that only one side states: none was counted.
- The fragment merge of licence relationships; `embed-wheel
  --project-dir` beyond `add_concluded_license`; `_is_noted`.
- No sweep was run; no test that pins a row was opened.
- The SKOS Reference (W3C, 2009): the mapping rests on its sections 8
  and 10 as an agent summarised them on 2026-12-04; no wording was
  checked word for word.
- BSI TR-03183-2 itself: its requirements are taken from the hand-over.
