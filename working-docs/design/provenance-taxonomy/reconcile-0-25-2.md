---
Created: 2026-12-04
Last-Modified: 2026-12-04
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Reconciling 0.25.2 with the claim model: a proposal

See also: [handover-0-25-2.md](handover-0-25-2.md) (the nine points this
page answers), [README.md](README.md) (the claim model and the keys),
[asserter-licence.md](asserter-licence.md) (the licence relationships and
the rulings of 2026-11-16 to 2026-11-23),
[asserter-licence-points.md](asserter-licence-points.md),
[conflict.md](conflict.md) (the selection rules), [change.md](change.md),
[method.md](method.md), [basis.md](basis.md),
[licence-variant-evidence.md](../licence-variant-evidence.md) (option G),
[licenseid-0-10-1-adoption.md](../licenseid-0-10-1-adoption.md).

**Status:** proposal, 2026-12-04, second version after one independent
review the same day (ten findings, all taken in). Nothing here is ruled
and nothing is built. It reads the code of `main` d60a1473 (release
0.25.2, LicenseID 0.10.1) against the claim model and proposes one answer
per point of the hand-over, with the decisions the owner has to take (D1
to D11, at the end). Where a proposal goes against an earlier ruling the
decision says which. The code stage starts only after those and a plan of
its own.

Evidence words: "read" (the function was opened on d60a1473), "hand-over"
(said by [handover-0-25-2.md](handover-0-25-2.md), not read again), "run"
(with what).

## The clash in one sentence

0.25.2 answers "why is this the licence?" with one key, `Rule`, on every
licence read from a file. The claim model answers it with five facets and
keeps `Rule` for a selection: why a claim stands when others were passed
over ([README.md](README.md), "Keys"; [conflict.md](conflict.md),
"Rules"), and it says that agreement writes no rule (conflict.md, "What
is recorded", items 3 and 5). None of the seven ids is such a selection.

## The seven rule ids on the facets

`Asserter: originator` and `Basis: declared` hold for all seven: the file
is the originator's (ruled 2026-11-16, form A of 2026-11-21).

| 0.25.2 `Rule` | What decided (read: `_license_text_match._one_text`, `_decide`; `_license.license_from_candidates`) | In the claim model |
| --- | --- | --- |
| `stated-in-file` | the file's whole text is one id or expression; a `CITATION.cff` or `codemeta.json` `license` | `Method: read` (the default, not written): the source states the value |
| `single-text` | one whole text, no twin | `Method: matched`, `Technique: license-text`, `Tool` |
| `variant-default` | twins share the text, nothing picks: LicenseID's default | `matched`, with `Change: expanded` and LicenseID's `variant_stated` quoted (ruled 2026-11-19) |
| `text-variant` | the text states its own variant | `matched`; the variant is the originator's words, so no change |
| `stated-twin` | twins share the text; the stated id is one of them | the file agrees with the stated claim: a second source of it |
| `stated-agrees` | only a notice or fragment; a stated id agrees | the same |
| `stated-tie` | two texts ranked first; the stated id is one of them | the same |

What the last three ids say is not lost: it is what the file alone
supports (both twins; a notice of so much coverage; one of two texts),
recorded with the match on the file's source, where the quality of a
match is to be quoted anyway (ruled 2026-11-20). As rule words they come
back only for a concluded licence (below), which is where ruling 2 of
2026-12-03 puts a `Rule`.

The user-facing page (`docs/licence-decision-rules.md`) keeps its rows as
the description of the reading. Rule 10 of the README (a released term is
never renamed) starts with the first release that writes the new
vocabulary, so 0.25.2's ids may still change once (D2).

## Declared and concluded: the proposal

The rulings to hold together:

- 2026-11-16: a licence file is the originator's declaration; differing
  statements are all declared, with a conflict; Pitloom may then pick or
  combine, as `sbom-tool`, with a rationale.
- 2026-11-23: no rule picks or combines for now, so Pitloom alone writes
  no `hasConcludedLicense`; of `-only` against "or later", each spelled
  out, "Pitloom concludes neither reading"
  ([asserter-licence-points.md](asserter-licence-points.md)).
- 2026-12-03, rulings 1, 2 and 4: declared is what the source says;
  concluded is Pitloom's judgement, with its `Rule`; the text's own
  variant wins over a stated twin.

**Proposed reading.** Agreement is not a pick, and by default Pitloom
picks nothing. A file's reading that equals the stated licence, by any
road (the same id, a twin the stated id names, a notice the stated id
agrees with, a tie the stated id breaks), gives one declared licence with
the file as a second source. Readings that differ are both declared, with
a conflict record. Ruling 4 of 2026-12-03 is read as a rule about the
file's reading (a stated `-only` does not turn an "or later" text into
`-only`), which holds beside the ruling of 2026-11-23 (D3).

Project route. S is the licence the manifest states, one id unless the
row says otherwise; F is the file's reading. "Today" is read from
`apply_in_package_license` and `build_license_elements`: with S stated,
the file's reading is the concluded licence, and a conflict Annotation
is written when the two values differ.

| # | Stated | File | Today | Proposed declared | Concluded by default |
| --- | --- | --- | --- | --- | --- |
| 1 | none | one whole text | declared F, `Rule: single-text` | F, `matched` | none |
| 2 | none | twins, no variant in the text | declared F (`-only`), `Rule: variant-default` | F with `Change: expanded` (D1) | none |
| 3 | none | the text states its variant | declared F, `Rule: text-variant` | F, `matched` | none |
| 4 | none | an id line, `CITATION.cff`, `codemeta.json` | declared, `Rule: stated-in-file` | the value, `read` | none |
| 5 | none or S | a notice no stated id agrees with | no licence from it, one `INFO:`; the next file is read | D8 | none |
| 6 | none or S | a tie nothing breaks; a first row under the gate | no licence from it, nothing said; the next file is read | D8 | none |
| 7 | any | several texts | none, one `INFO:`; the search ends | none, until the file-name rule (ruling 8 of 2026-12-03) | none |
| 8 | S | one whole text of S | declared S, concluded S | S, two sources | none |
| 9 | S | a twin, notice or tie that S settles | declared S, concluded S with the rule | S, two sources; what the file alone supports on its source | none |
| 10 | S | one whole text, or an id line, of another licence | declared S, concluded F, a conflict Annotation | S and F, `coexisting`, a conflict record | none: no rule picks |
| 11 | S | twins of another licence | declared S, concluded F (`-only`, `variant-default`), a conflict Annotation | S and F (F with `Change: expanded`), a conflict record | none |
| 12 | S (`-only`) | the text states `-or-later` | declared S, concluded F (`text-variant`), a conflict Annotation | S and F, a conflict record, grade `incompatible` | none (D3) |
| 13 | S, an expression (`MIT OR Apache-2.0`) | one whole text of one of its ids | declared S, concluded F, a conflict Annotation (the values differ) | D6 | none |

Rows 8 to 13 change today's output: with a stated licence, a project
SBOM no longer has a `hasConcludedLicense` from its files. That was
foreseen (note 5 of 2026-11-28 in
[asserter-licence.md](asserter-licence.md); FG-17 of the ledger), and the
next section answers it.

Not proposed (the hand-over's other reading): the four `stated-*` and
`text-variant` rules each make an `sbom-tool` conclusion by default. It
keeps `hasConcludedLicense` for a twin, a notice and a tie but not for
row 8, the plainest agreement; it calls a comparison a judgement; and for
row 12 it is the first rule that picks, against 2026-11-23.

## A concluded licence on request

BSI TR-03183-2 requires a distribution licence (`hasConcludedLicense`)
for every component (hand-over); no dependency has one today unless the
SBOM author supplies it, and under the table above the main package has
none either. SPDX leaves the field to the SBOM creator: a tool that
copies every declared licence into it by itself adds no information.

**Proposed (D5).** A setting (CLI flag and `[tool.pitloom]`, off by
default; the name is the plan's) by which the SBOM author asks Pitloom
to conclude where the originator's statements leave one answer, for the
main package and every dependency alike:

| Situation of the element | Concluded | `Rule` on the conclusion |
| --- | --- | --- |
| one declared licence, one source | that licence | `sole-statement` |
| one declared licence, several sources that name the same id (row 8) | that licence | `statements-agree` |
| one declared licence, a file that agrees by a twin, a notice or a tie (row 9) | that licence | `stated-twin`, `stated-agrees`, `stated-tie` |
| statements that differ (rows 10 to 12); several texts; a licence that rests on the variant guess (rows 2, 11) | none, said once at `INFO:` | - |

The claim is `Asserter: sbom-tool`, `Method: synthesized` (composed from
the originator's statements, not read from the thing), so `Basis:
inferred` ([basis.md](basis.md), rule 5). A value the author supplies
(`license_concluded=`, #570) stays `sbom-author` and wins.

Two things this reopens, to be ruled with D5:

- Ruling 6 of 2026-12-03 set aside a concluded side for dependencies
  "fed by their files", and option G says a dependency's licence is
  never concluded. Here the conclusion is fed by the declared licence,
  on the author's request; the hand-over invites reopening it.
- `Rule` then holds two closed lists: the selection rules of
  conflict.md, and these conclusion rules, which select nothing (one
  candidate, or equal ones). Ruling 2 of 2026-12-03 already puts a
  `Rule` on a conclusion; README "Keys" has to say so.

## The other points of the hand-over

**The variant guess (D1).** Three rulings meet: 2026-11-19 (write
`-only`, marked as a guess), option G (write the retired id), 2026-12-03
(keep the guess now, add a setting not to guess). They fit as one
switch: with the guess, `GPL-2.0-only` with `Change: expanded`; without
it, the retired `GPL-2.0`, which is option G. Open inside it: the mark of
the retired id. `Superseded` is defined for an id the source used
(change.md, "Keys"), and a bare text used none.

**Which routes read licence files, and what is stated there (D11).**
Read: the project route reads its files always, with the manifest's
licence as stated. The dependency route reads them only when the Core
Metadata licence names no SPDX licence
(`_deps_license_files.license_from_dist_files`), with the classifiers'
expression as stated. The Hub route reads them only when the card's
`license` is absent or vague (`huggingface_fetch._resolve_license`),
with nothing stated. `embed-wheel --project-dir` passes the wheel's
licence. So on the last two routes a stated id and a file are never
compared, and item 2 of 2026-11-16 cannot apply there. The hand-over's
example (an Apache notice beside `License: Apache Software License`
gives no licence) is not a gap of "stated": that name states no version,
and what would settle it is a licence family, which LicenseID has not
built. Proposed: no change now. Reading every dependency's files beside
a stated id is a cost question for the plan; ruling 6 of 2026-12-03
keeps the dependency route as it is for now.

**An agreeing `License` header folded into the file's id (D7).**
Proposed: ruling 1 of 2026-12-03 read strictly. A header that holds a
licence body is read on its own, as any text; when its id equals the
file's, there is one declared licence with two sources, and nothing is
folded. `Normalized-From` on that route goes. To measure first: headers
that read as the file's licence only with the classifiers as a hint.
PIT-2's `_is_noted` reads that key (not read again for this page).

**`{file = ...}` in `project.license`.** Proposed: the claim is the
manifest's, `Location: project.license.file`, `Method: matched`,
`Basis: declared`; the same file found again as a licence file is a
second source of it, not a second claim. A choice of the plan.

**Outcomes that give no licence (D8).** Two rulings meet. 2026-11-20
(the gate, item 3): a file that does not pass, where no other statement
names a licence, is declared as a custom text
(`LicenseRef-loom-text-...`), a notice or a pointer included; beside a
statement it is recorded as a licence file with no id. 2026-12-03,
rulings 4 and 5: a notice no stated id agrees with gives nothing and is
said at `INFO:`. Neither half of 2026-11-20 is built. Proposed: the file
is always recorded as a licence file with no id; no custom text for a
notice, a tie or a file under the gate (a notice is not a custom
licence); the custom text stays for what LicenseID does not read as any
listed text at all. Said once per file and text at `INFO:`: a tie
(`license-ambiguous/tie`, the ids sorted) and a first row under the gate
(ruled 2026-11-23 to be said; not built). A file of under 100 characters
that is only an `SPDX-License-Identifier` line (hand-over) is a statement
missed: read the tag before the length test.

**An `SPDX-License-Identifier` tag in a licence file (D9).** Today
(hand-over, not read): LicenseID returns only the tag's row, and Pitloom
records its id as `single-text`; an MIT tag over the BSD-3-Clause text
gives `MIT`. Proposed: the tag is the originator's own statement,
`Method: read`, `Location` the tag. The text beside it is a second
statement and should be read; LicenseID gives no `texts` on a tag row,
so that half waits for an answer from LicenseID and gets a known-bug
entry until then.

## What LicenseID 0.10.1 adds to the plan

- **Quote `exact` and `similarity`, not `score` (D10).** Ruled
  2026-11-20: every text match quotes `exact` and `score`. Since 0.10.1
  `score` ranks and is 1.0 for a first text held whole whatever follows
  it; closeness is `similarity` and `exact` (LicenseID's reply of
  2026-12-03). Pitloom reads neither today (read).
- **`Tool` on the Hub route** (PIT-11): the reading names no LicenseID
  version there; one builder for every route.
- **Step kinds**: `whitespace` is a step of form; `trust` is per value
  and Pitloom does not read it ([change.md](change.md), run 2026-12-04).

## Decisions for the owner

| # | Decision | Proposed | Goes against |
| --- | --- | --- | --- |
| D1 | The default for a bare text two ids share; the mark of the retired id | keep the guess (`-only`, `Change: expanded`); the setting gives the retired id | - |
| D2 | The seven ids as `Rule` values | none stays on a declared claim; `Method` and the match facts say it | the `Rule` of 0.25.2 |
| D3 | A text's own variant against a stated twin | two declared, `incompatible`; conclude neither | one reading of ruling 4, 2026-12-03 |
| D4 | A file that agrees with the stated licence | one declared licence, two sources; no `Rule`, no conclusion | today's concluded licence |
| D5 | A concluded licence for the main package and dependencies | on request only, by the rules of the table; never from a guess or a conflict | ruling 6 of 2026-12-03; option G; README "Keys" |
| D6 | A file whose id is one term of a stated expression | it corroborates that term: one declared licence (the expression), no conflict | today's conflict Annotation |
| D7 | An agreeing `License` header | read on its own; no folding | item 2 of 2026-11-16, read loosely |
| D8 | A notice alone, a tie, a file under the gate | a licence file with no id, said at `INFO:`; no custom text for these | 2026-11-20, item 3, in part |
| D9 | A tag in a licence file | `read`; the text beside it waits for LicenseID | - |
| D10 | The quality quoted with a match | `exact` and `similarity` | 2026-11-20 (`exact` and `score`) |
| D11 | Files read beside a stated licence on the dependency and Hub routes | not now | - |

D6 follows the ruling of 2026-12-03 on file names (a stated expression
whose files each corroborate one term,
[licenseid-0-10-1-adoption.md](../licenseid-0-10-1-adoption.md)).

## What this costs

Every proposal but the `INFO:` lines changes output: relationships (rows
8 to 13), provenance keys (no `Rule` on a declared claim, `Change` on
the guess, the match facts) and one new setting. By the rule for a
reversed reading, the plan runs the 301 licence files of the adoption
sweep and the fixture SBOMs through `main` and the tree and lists every
relationship that moves, before any of it is merged. The user-facing
pages that follow: `docs/licence-decision-rules.md`,
`docs/metadata-provenance-licences.md`, the licence message pages and
the skills that quote them.

## Not read for this page

- What LicenseID returns for a tag in a licence file, and the file of
  under 100 characters (both from the hand-over).
- The fragment merge of licence relationships; `embed-wheel
  --project-dir` beyond `add_concluded_license`; `_is_noted`.
- No sweep was run: every "today" cell is from reading the functions
  named, checked once by the review; no test that pins a row was opened.
- BSI TR-03183-2 itself: its requirements are taken from the hand-over.
