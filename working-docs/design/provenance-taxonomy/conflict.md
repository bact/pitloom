---
Created: 2026-11-14
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Conflict: several claims for one field

See also: [README.md](README.md) (the claim model),
[asserter.md](asserter.md), [value-strength.md](value-strength.md),
[basis.md](basis.md), [alignment.md](alignment.md),
[resweep-rulings.md](resweep-rulings.md) (C3, ruled 2026-11-28),
[conflict-mappings.md](conflict-mappings.md) (the loose mappings to
other vocabularies),
[wiring-step-8/questions.md](wiring-step-8/questions.md) and
[questions-7-to-12.md](wiring-step-8/questions-7-to-12.md) (the
record's words, ids and merge, ruled 2026-12-09). Revises
[multi-source-conflict.md](../../implementation/provenance/multi-source-conflict.md)
and answers
[generic-multi-candidate-fields.md](../generic-multi-candidate-fields.md)
and [license-rules.md](../license-rules.md) question 5.

**Status:** draft. Text citing dfa11c14 is of that commit.

## Definitions

- A **slot** is one native place of the format for a field's value: a
  property, or one relationship type. A licence has two slots
  (`hasDeclaredLicense`, `hasConcludedLicense`); a version has one.
  A slot takes one value, except the declared licence slot, which takes
  every licence the originator stated (ruled 2026-11-16).
  **A slot word** is Pitloom's own, format-neutral name, never a
  property or relationship name of SPDX (ruled, owner, 2026-12-09;
  step 8, Q2 g; the reason is O-15's: records outlive one format): the
  field name for a field with one slot (`version`), `license_declared`
  and `license_concluded` for a licence. The two SPDX relationships
  above are what these map to; the mapping belongs to the mapping
  pages. Built: the slot constants hold these
  words (`LICENSE_DECLARED_SLOT`, `LICENSE_CONCLUDED_SLOT`,
  `core/claim/_vocab.py`), and the check of a record holds a slot to
  its field (`core/claim/_check_conflict.py`).
- A **candidate set** is every claim Pitloom holds for one field of one
  element.
- A **selection** picks, for one slot, the claim that fills it, by a named
  **rule**.
- A **conflict** is a candidate set in which two `real` or `none` values
  ([value-strength.md](value-strength.md)) differ after normalisation.

At the draft's base (257b7260) 37 places in the code chose between
candidates. Five recorded the loser in an Annotation, a few warned,
most recorded nothing. The Annotation lists candidates and does not say
which stood or why. The count is of the base and was not redone. Added
on `main` since (read at dfa11c14): the two-declared mode of a
dependency's licence, its licence file beside its stated licence text,
both declared, with a conflict Annotation when they differ
(`assemble/spdx3/deps_license.py`, `build_license_elements`); a placeholder or blank
stated licence giving way to the licence files
(`assemble/spdx3/_deps_license_files.py`, `with_dist_license_files`); and the stop when a
licence file holding the texts of several licences comes first
(`extract/_license.py`, `license_from_candidates`, no licence from the files).

## Before a selection: eligibility

Three checks run before any rule. A claim that fails the first is not a
candidate; the second fixes which slot a candidate may fill; the third,
whether it takes part in a comparison.

- **Version match.** A record about another version of the element is not
  about this element: a dependency's installed copy or a lock hash is used
  only when its version equals the expected one.
- **Slot.** The asserter table fixes which slot a licence claim may fill
  ([asserter-licence.md](asserter-licence.md)). An `other-party` or `ai-agent` licence
  claim has no slot: it is a candidate in the record, as `passed-over`,
  and no rule compares it. A library caller's (kind `caller`) may fill the
  declared slot (ruled 2026-12-24).
- **The value can be compared**, rule name `not-comparable` (ruled
  2026-12-08). A `real` value that names no member of the field's
  reference set (the classifier `BSD License`) is written as stated and
  is `passed-over` for a selection: it neither agrees nor conflicts. It
  is an eligibility rule, not a slot rule: no slot is filled by it. With
  family data from LicenseID the check passes and the value is a claim
  at the family level.

## Candidate status

| Status | Definition |
| --- | --- |
| `selected` | fills a slot that takes one value, or, by a rule, the declared one; when other candidates were passed over, the slot's rule says why |
| `coexisting` | stands beside others in the declared licence slot, or in a list field ([as built](wiring-step-8/base-model-conflicts-as-built.md)); no rule chose between them |
| `passed-over` | fills no slot; kept in the record only: another candidate stood, or the claim's asserter has no slot |

`passed-over` does not say the value is wrong, only that another stood.

Step 8 Q14 (B): a declared licence kept by a rule is `selected`
([as built](wiring-step-8/rulings-14-18-as-built.md)).

**Ruled (owner, 2026-12-08): a licence that a source names without
declaring it** (a near miss, a tie, a partial notice, several texts) is
kept as a candidate of the conflict record with asserter `sbom-tool`,
basis `detected`, method `matched`, status `passed-over` and no slot:
the detection is Pitloom's, never the originator's declaration. This
holds whether or not a licence is concluded (ruled 2026-12-08): beside a
concluded licence the record lists it too.

**Ruled (owner, 2026-12-08): why a candidate was passed over** sits on
the candidate, as `rule` (an eligibility rule such as `not-comparable`)
or `reason` (the no-claim reason of the source that named it,
[reason.md](reason.md)), never both. `note` is free text.

Since (owner, 2026-12-09, step 8 Q13-b: A): on a candidate `rule` and
`reason` always mean the claim's own (the rule by which its value was
arrived at, such as `variant-default`; the no-claim reason of its
source). So the shut-out rule
(`not-comparable`) has its own key, `eligibility_rule` (one-line form `Eligibility-Rule`), never beside a
`reason` (taken, owner to confirm). The candidate holds its `Claim` in the
model (step 8 Q13, option b; the record stays flat). Built 2026-12-23
([as built](wiring-step-8/candidate-holds-claim-as-built.md)).

**Ruled (owner, 2026-12-08): a value that names no licence**
(`BSD License`) beside a licence file: the declared licence holds only
the real licence from the file. The value is kept only in the conflict
record, as written, `passed-over` with rule `not-comparable`
(key `eligibility_rule`, above). No
`LicenseRef-` is made for it.

**Ruled (owner, 2026-12-08): why nothing is concluded** is one value on
the conflict record: the reason token of the source when the cause is
that source's own reading (`several-texts`, `tie-unbroken`, ...), else
one of `no-statement`, `differs`, `notice-not-agreed`, `not-combined`,
`statement-blocks`, `relation-unknown` ([reason.md](reason.md)). Its
key is `no_conclusion` (ruled, owner, 2026-12-09; step 8, Q2 d). The
record's JSON form is built (2026-12-09: `conflict_statement` and
`parse_conflict_statement`, `core/claim/_conflict_json.py`) and written;
it has no string form.

## Grade of a conflict

The model has a grade, with two values, `compatible` and
`incompatible` (ruled 2026-11-23; "for now" since 2026-11-18). Its
key and its place in a record are ruled too (G1, below). Status and
rule say what Pitloom did with the candidates.
They do not say whether two candidates that are not equal can both be
true. SIO has a relation for each case, from a proposition to what bears on it.

| Grade | Test | SIO | Example |
| --- | --- | --- | --- |
| `compatible` | not equal; both can be true of the one element | `is disputed by` ("does not directly support") | `MIT` in the manifest, `Apache-2.0` matched from `LICENSE`: the project may be under both |
| `incompatible` | each statement, at the precision its vocabulary allows, excludes the other | `is refuted by` ("is incompatible with") | a stated byte size against a measured one; `GPL-3.0-only` in the manifest, `GPL-3.0-or-later` in `LICENSE` |

The grade is of a pair of candidates in one slot, both standing there
(ruled 2026-12-24), for one field of one element. Two claims about two elements are no
candidate set and have no grade: file A under `-only` and file B under
`-or-later`.

Agreement is not a grade: candidates equal after normalisation make no
conflict ("What is recorded", item 5). SIO's `is supported by` is the
relation for it.

Where it is written:

- For a field that the artefact's bytes settle (a byte size, a hash), any
  two values that are not equal are `incompatible`. The grade follows
  from the field and is not written. A parameter count is not such
  a field: it is a content fact for precedence (ruled 2026-11-23;
  [basis.md](basis.md), "Precedence for content facts"), and two counts
  by two counting rules can both be true, so no grade follows from the
  field and none is written
  ([examples/other-party.md](examples/other-party.md), PT-8).
- For a licence both grades occur, so status and rule cannot show it: two
  declared licences that are `incompatible` are both `originator`, both
  `coexisting`, with no rule between them, as two `compatible` ones are.
  There the grade is written, when Pitloom can tell; when it cannot, no
  grade is written.

The key and its place (G1) and who grades a licence pair (G2) are ruled.

- **G1. The key is `grades`, a list on the record, one entry per pair
  that Pitloom graded** (ruled 2026-11-23). An entry names the two candidates by their
  place in `candidates` and gives the grade. A pair Pitloom cannot
  grade has no entry; a field whose grade follows from the field has
  no list.

  ```json
  "grades": [{"pair": [0, 1], "grade": "incompatible"}]
  ```

  Since 2026-12-09 the list key is `grade` and the candidates' list
  `candidate` (the singular-names ruling; confirmed, step 8, Q2 c); an
  entry keeps `pair` and `grade`.

  Not taken: one `grade` for the whole record (`incompatible` when
  any pair is). With three candidates it says neither
  which two exclude each other nor which were not graded.
- **G2. Pitloom decides the grade of a licence pair, by the table
  below and no other** (ruled 2026-11-23). The test for `incompatible` is a closed list of
  two: each side spells out a variant and they differ; an explicit "no
  licence" against a licence. Every other pair of licences that differ
  is `compatible`. LicenseID gives the facts the test reads
  (`variant_stated`), not the grade. `compatible` says that both
  statements can be true of the one element. It does not say that the
  two licences can be combined: licence compatibility in the legal
  sense is not graded here.

For a licence the grade is `compatible` unless the test for
`incompatible` is met:

| Pair, both about one element | Grade | Why |
| --- | --- | --- |
| `GPL-3.0-only` in one statement, "or later" in another, each spelled out | `incompatible` | they part on later versions, and each says so |
| an explicit "no licence" (`NONE`) against a licence | `incompatible` | the first excludes any licence |
| `LGPL-2.1-or-later` against the classifier "LGPLv2+" (OC-1 in the examples) | `compatible` | the classifier's vocabulary cannot say 2.1: coarse, not contrary |
| the retired id `GPL-3.0` against `GPL-3.0-or-later` | no conflict (ruled 2026-11-19) | the SPDX licence list reads the retired id as "v3.0 only" and names `GPL-3.0-only` its successor; LicenseID treats that reading as an assumption (`assumed_only`, [change.md](change.md)) and, from 0.9.0, keeps the id as written with `variant_stated` false. The rule of the next row holds here too: the bare id agrees with the stated variant, and the declared slot holds one id, `GPL-3.0-or-later` |
| `GPL-3.0-or-later` in the manifest; `LICENSE` holds the bare GPL text | no conflict (ruled 2026-11-19) | the text states neither, and a variant that is not stated conflicts with neither variant. The file agrees with the manifest: one declared id, `GPL-3.0-or-later`, with the file listed as a source of it ("What is recorded", item 5). With no statement of the variant, Pitloom records LicenseID's answer, `GPL-3.0-only`, marked as a guess ([asserter-licence-points.md](asserter-licence-points.md)). Not built: today (read at dfa11c14) the manifest's id is declared and the file's reading concluded, both relationships to one licence element (`assemble/spdx3/deps_license.py`, `build_license_elements`), and no mark of a guess is written (below) |
| a bare stated id (`GPL-2.0`) beside a text that is a near miss of the other variant | the variant convention, no block (ruled 2026-12-08) | the id concludes as `GPL-2.0-only`, rule `variant-default`; the near miss is passed over. Measured 2026-12-08 on 174 installed distributions (macOS, one environment): 0 cases, `variant-default` used 0 times |
| a licence named in the manifest; a licence file whose text does not pass the gate | no conflict (ruled 2026-11-20) | the file names no id, so nothing stands against the manifest. It is to be recorded as a licence file with no id ([asserter-licence.md](asserter-licence.md), "The gate for a text match"). Not built: today such a file is not recorded at all ("Nothing changes when no candidate gives a licence", `extract/_license.py`, `apply_in_package_license`; read at dfa11c14) |

The GPL text leaves the choice to a notice. Version 3, section 14: where
"the Program specifies" a numbered version "or any later version", the
recipient may follow that version or a later one; where it specifies no
version number, any version ever published. In the SPDX licence list
`GPL-3.0-only` and `GPL-3.0-or-later` have one text and differ by the
notice.

A conflict can be the tool's making. A matcher that names `GPL-3.0-only`
for a bare licence text sets it against a manifest's `-or-later`
(LicenseID names it, and marks it as not stated; ruled 2026-11-19:
Pitloom keeps the mark and makes no conflict of it. Not built: today
the `-only` id is written unmarked, and the mark reaches only a relayed
`INFO:` line, `variant not stated`, read at dfa11c14 in
`extract/_licenseid_relay.py`, `_LEVELS`); a wrong
match sets a licence against a manifest that agrees with the file (OL-5
in the examples). The candidate's `method` and `tool` are in the record
for that reason, and LicenseID's `exact` and `score` are quoted beside
a licence text match (ruled 2026-11-20; [asserter-licence.md](asserter-licence.md),
"The gate for a text match"). The keys that carry them are a code-stage
choice.

## Rules

Closed list of selection rules (the conclusion rules of a licence are
another group of the one `Rule` key, [README.md](README.md); no value
is in both; `not-comparable` is an eligibility rule and not one of
these). The candidates for one slot that takes one value are compared
by the first rule, in this order, that tells them apart. The record names
that rule. In the declared licence slot, a manifest licence and a licence
file that differ both stand, as `coexisting` (ruled 2026-11-16). The
licence fields of one Core Metadata file are one statement, settled
by `source-order` (ruled 2026-11-23). Two sources are one statement
too where one is made from the other or their format's tool merges
them (`setup.py` and `setup.cfg`, `PKG-INFO` and an archived
`pyproject.toml`, static and installed metadata); two that the
originator writes apart both stand (`CITATION.cff` and
`codemeta.json`, a model file and its card; ruled 2026-11-23,
[asserter-licence-points.md](asserter-licence-points.md)).

| # | Rule | Definition | Sites today (examples) |
| --- | --- | --- | --- |
| 1 | `strength` | a `placeholder` gives way to a `real` or `none` value | `first_license`; setup.py `UNKNOWN` against a real setup.cfg licence; a static placeholder against installed metadata; a project's version `UNKNOWN` (ruled 2026-12-09, step 8 Q15, C: the reader takes it as not stated, so no candidate, and no `Rule: strength` is written either) |
| 2 | `synthesized-yields` | a `synthesized` value gives way to any other claim | a fragment's description over one generated from labels; a fragment's model name over a file-name stem |
| 3 | `basis-order` | for a content fact, Pitloom's `measured` value stands over another party's ([basis.md](basis.md), precedence); the rule was `evidence-level` until 2026-11-22; the name is ruled (2026-11-23). Two claims of the same basis are not its case: they go by `source-order` (ruled 2026-12-17, [basis-who-says.md](basis-who-says.md), point 5) | `record_fact`; a measured size against a stated one |
| 4 | `explicit-pin` | a version the project pinned stands over a resolved or installed one | exact pin over lock over environment |
| 5 | `source-order` | the field's documented order of sources and locations | `License-Expression` over `License` over classifier (ruled 2026-11-23: the fields of one Core Metadata file are one statement; [asserter-licence-points.md](asserter-licence-points.md)); `setup.py` over `setup.cfg`; static over installed; for an sdist, `PKG-INFO` first for every field and the archived `pyproject.toml` filling in what it lacks, but authors the other way round (the manifest first when it gives a literal list, `PKG-INFO` the fallback: its author headers lose data) and the name from the manifest, as the code has it; a difference between the two is recorded as a conflict (ruled 2026-12-08; [wiring-step-4/questions.md](wiring-step-4/questions.md), Q6); the lock file cascade; `CITATION.cff` over `codemeta.json`; base document over fragment; for a parameter count, the model file's own tensor table before a sidecar, both `declared` (ruled 2026-12-17; no writer yet: no sidecar gives a count) |
| 6 | `latest` | of several releases, the newest, when none was asked for | `latest-release` |
| 7 | `running-environment` | of several files, the one compatible with the running interpreter and platform | `running-environment` |
| 8 | `default-branch` | of several branches, the one the repository names as its default, when none was asked for (ruled 2026-11-23; [source.md](source.md), rule C) | (none: the Git and Hub routes read the default branch and record nothing) |
| 9 | `tie-break` | nothing else tells them apart, and the tool's fixed order chose (the first met, then a sort by name), with no judgement of the values; the others are `passed-over` (ruled 2026-11-28) | see "Sites of rules 9 and 10", below |
| 10 | `no-rule` | nothing tells them apart; the slot is empty, every candidate `passed-over`; in a list each stands | see "Sites of rules 9 and 10", below |

`source-order` needs its order written down: one table per field and
surface, tested against every reader (license-rules question 6). The rule
name says an order was used; the table says which.

`tie-break` and `no-rule` meet the same case: candidates that no
earlier rule tells apart. The first fills the slot by an order that
says nothing about which value is right; the second leaves it empty.
Which of the two a site uses is ruled (2026-12-09, below the table of
sites). `tie-break` is
not `source-order`: a source order is the field's documented order of
sources, a tie-break an order of the tool's own (the first reference
met, a sort by file name) (ruled 2026-11-28,
[resweep-rulings.md](resweep-rulings.md), C3).

### Sites of rules 9 and 10

Read in the code at dfa11c14 (the catalogue's "did" text was not taken
as evidence). Only `fragment-conflict` writes a record
([built](wiring-step-8/fragment-conflict-as-built.md)): each other
is work for the code stage under "What is recorded", item 1.

| Site | What is selected | Rule, as read | Loser recorded today |
| --- | --- | --- | --- |
| `dataset-conflict`: `core/dataset_merge.py` (`merge_dataset_into`) | two references of a model to one dataset that set one field to different values: the value of the reference merged first (the order of first appearance) stays | `tie-break` | no: one `WARNING:`, the other value dropped |
| `fragment-conflict`: `assemble/spdx3/_fragments_props.py` (`_merge_scalar`, `_merge_colliding_entry`) | a property, or a dictionary key, set twice: the value merged first stays (the project's own element, then the fragments in merge order; `loom merge` merges its files sorted by name, `assemble/spdx3/_fragments_read.py`, `fragment_files`) | `source-order` (rule 5), also between configured fragments; `tie-break` between two files of `loom merge` | yes, and one `WARNING:` naming kept and dropped |
| `installed-metadata-ambiguous`: `extract/project/installed.py` (`_sort_key`, `_discover_candidate`) | several in-tree `.dist-info`/`.egg-info` of the project: `.dist-info` before `.egg-info`, then by marker path | `source-order` (the kind), then `tie-break` (the path) | no: one `WARNING:` listing the candidates |
| `file-discovery-conflict`: `core/_models_wheel_setuptools.py` (`_dedupe_by_distribution_path`) | two source files of one wheel path: the first found stays | `tie-break` (the discovery order). A member of a file set, not a field's value | no: one `WARNING:` |
| `model-field-conflict`, ONNX: `extract/ai_model/onnx.py` (`_extract_onnx_properties`, `_warn_repeated_keys`) | a `metadata_props` key repeated: the last value stays, as protobuf keeps it | not decided: the format's own reading (`source-order` on one source) or `tie-break` | no: one `WARNING:` naming the keys |
| `lock-entry-conflict`: `extract/lock/_pins.py` (`resolve_pinned_dependencies`), `assemble/spdx3/_document_locked_deps.py` (`_dedup_and_locked_versions`) | one package at several versions in a lock, or in the locked dependencies of a document: no pin is written (a `requirements.txt` is dropped whole) | `no-rule` | no: the versions are on the `WARNING:` line only |
| `dist-info-ambiguous`, `WARNING:` route: `core/wheel_dist_info.py` (`resolve_own_dist_info`), `extract/wheel.py` (`read_wheel`) | several top-level `.dist-info` that the file name does not pick: none is read; the package is named `unknown` | `no-rule` (the name is a candidate stand-in; the members are open under C7) | no |

**Ruled (owner, 2026-12-09; step 8, Q5): the seven sites keep the
value written today.** The record: the winner `selected`, the others
`passed-over`, `rule: tie-break`; ONNX's repeated key and configured
fragments `rule: source-order`. A sweep per site only for a site the
owner names later. Read into it, not ruled anew: the two rows that
write no value today stay `no-rule`. Built (2026-12-29):
`fragment-conflict` and the several versions of a locked package; the other
sites write no record.

**Narrowed (owner, 2026-12-30): no record for two of them**,
`file-discovery-conflict` (members of a file set, not values of a field) and
`dist-info-ambiguous` (nothing is read, so there is no value to list). The
`WARNING:` stays in both. Left to build: `dataset-conflict`, ONNX's repeated key
and `installed-metadata-ambiguous`.

Not a site of this list: `registry-key-ambiguous`
(`id_registry/_session.py` (`_info_alias_tie`), `id_registry/_generate.py`
(`_one_file_per_key`), `id_registry/_ambiguous.py` (`say_ambiguous_keys`)), where several things share one ID
registry key and none is used for it. That is an identifier, not a
claim for a field (ruled 2026-12-09: out of the conflict rules; see
"Open points").
The GGUF line of `model-field-conflict`
(`extract/ai_model/_gguf_fields.py`, `read_fields`) is read here as a clash
of names, so no selection: the file states a scalar under the name
Pitloom gives a derived array length (`<key>.length`), and the stated
scalar is kept. Open under ruling C9
([basis.md](basis.md#precedence-for-content-facts), open points).

Rules 6, 7 and 8 choose among releases, files and branches before any
metadata is read; they are in the list because the standing claim records
them the same way.

## What is recorded

1. **A conflict is always recorded.** Two `real` or `none` values that
   differ after normalisation: every candidate, with status, and the rule
   of each slot. This closes license-rules question 5 (a model file's
   `Apache-2.0` against its card's `mit` is silent today). It binds
   `tie-break` and `no-rule` too (ruled 2026-11-28,
   [resweep-rulings.md](resweep-rulings.md), C3): the candidates that
   gave way, or that left the slot empty, are listed as `passed-over`.
   A site that drops the loser today is work for the code stage, not an
   exception: every site in "Sites of rules 9 and 10" does, but for the two
   the owner excepted there.
2. **A placeholder that gave way is never a conflict.** The standing claim
   carries `Rule: strength`, so the reader sees that a weaker statement
   existed; the placeholder itself is not listed.
3. **Any other selection without a conflict** is recorded by its rule on
   the standing claim when the rule is `synthesized-yields`, `explicit-pin`,
   `latest`, `running-environment` or `default-branch`. An ordinary `source-order` cascade in
   which later sources agree or are absent writes nothing.
4. **Absent sources are never candidates.**
5. **Equal after normalisation is agreement**, recorded once; the sources of
   an agreeing value may be listed. A licence claim whose variant is not
   stated (a bare GPL text, the retired id `GPL-3.0`) agrees with a
   claim that states it (ruled 2026-11-19).
6. **A conflict also warns** (`WARNING:`), with a catalogue code. Built
   for a licence (2026-12-24): `license-conflict/license-file`
   ([as built](../../implementation/licence-lists-as-built.md)).
7. **Differing declared licences are all written, and the record says they
   conflict** (ruled 2026-11-16). Pitloom may pick one, or combine them
   into one licence expression, as the concluded licence: an `sbom-tool`
   candidate in the concluded slot with `status: selected`, a `rule` and
   the rationale in `note`. For now no rule picks or combines (ruled
   2026-11-23), and the closed list above has no name for one:
   the conflict is recorded and the concluded slot stays empty
   unless the SBOM author fills it
   ([asserter-licence-points.md](asserter-licence-points.md),
   "The points").

## Record shape

The `conflict` Annotation. Its words are ruled (owner,
2026-12-09; step 8, Q2) and the sketch below is drawn again from them.
Built (2026-12-09) as the typed record's printer and parser
(`core/claim/_conflict_json.py`; a test holds the printer to this
sketch) and written, as `conflict/1` on the present host (not the 0.25.2
shape of that name). Each candidate carries the parsed facets, flat, with
the key names of a claim record (before the ruling: a nested
`source`). `rule` is a map from slot to rule; the example has
two `originator` claims that differ, both in the declared slot, and no
concluded licence. The second candidate writes its match as `method`,
`technique` and `tool` (ruled 2026-11-21; [asserter-licence.md](asserter-licence.md),
"The form of a text match"). The tool's version is an illustration;
`main` at dfa11c14 pins `licenseid>=0.10.0,<0.11` (`pyproject.toml:68`).

```json
{
  "schema": "https://bact.github.io/pitloom/provenance/conflict/1",
  "kind": "conflict",
  "field": "license",
  "candidate": [
    {"value": "MIT", "status": "coexisting",
     "slot": "license_declared", "asserter": "originator",
     "basis": "declared",
     "source": "pyproject.toml", "kind": "manifest",
     "location": "project.license",
     "ref": "<spdxId of the MIT licence element>"},
    {"value": "Apache-2.0", "status": "coexisting",
     "slot": "license_declared", "asserter": "originator",
     "basis": "declared",
     "method": "matched", "technique": "license-text",
     "tool": "licenseid 0.10.0",
     "source": "LICENSE", "kind": "package-file",
     "ref": "<spdxId of the Apache-2.0 licence element>"}
  ],
  "grade": [{"pair": [0, 1], "grade": "compatible"}]
}
```

`grade` (ruled 2026-11-23 as `grades`, "Grade of a conflict") has one
entry per pair of candidates that Pitloom graded, each pair named by
the places of its two candidates in the list.

A candidate's `value` is typed by the field: a dependency version
conflict (field `version`, not `dependency_version`) holds a specifier
on one side and a version on the other; a range candidate carries
`value_type: specifier`, so a reader does not assume.

Ruled the same day (owner, 2026-12-09; each under its question in the
two step 8 pages named at the top):

- a candidate passed over has no `slot` key; why nothing is concluded
  is `no_conclusion` (Q2); built in the printer, and a `passed-over`
  candidate with a slot is a problem of the check;
- a candidate's value is sanitised exactly as a claim's (`|` becomes
  `/`), a loss; a lossless handling of `|` is ruled since for step 9
  (step 9 Q13, 2026-12-09), not built (Q3); built: a candidate's facets are
  printed by the claim record's own printer;
- the record's id is `Annotation-conflict-<n>`, as every record kind
  gets `Annotation-<kind>-<n>` (Q4);
- a candidate of a record the merge makes names its fragment under
  `fragment`, not `container`
  ([built](wiring-step-8/fragment-conflict-as-built.md));
  a 0.25.2 `conflict/1` passes a
  merge unchanged, not read and with no line (Q9, as superseded by
  [step 9, Q1](wiring-step-9/questions.md));
- the record is an Annotation in every format and at every detail
  level, with no comment line (Q10).

## Asserters in a conflict

Any mix is possible: two `originator` claims (two manifest files, or a
manifest against a licence file), `originator` against `sbom-tool` (a stated
size against a measured one), `originator` against `other-party`. No rule
compares asserters; `synthesized-yields` compares method classes.

## Reserved: stage

BSI TR-03183-2 v2.1.0 splits a licence by supply-chain position: *original*
(assigned by the creator), *distribution* (under which a licensee can use
it), *effective* (under which the SBOM's creator uses it). These are three
true values, not a conflict. Deferred (2026-11-14). Its place is a
candidate key `stage` with those three values; claims with different
stages are never compared. BSI's own mapping sends original to `hasDeclaredLicense` and
distribution to `hasConcludedLicense`, so adding the stage will need the
licence table in [asserter-licence.md](asserter-licence.md) read again.

## Open points

All three are ruled (owner, 2026-12-09; step 8, Q5 and Q12).

1. Under C3 (ruled 2026-11-28,
   [resweep-rulings.md](resweep-rulings.md)): which sites keep
   `tie-break` and which become `no-rule`. Ruled: every site keeps the
   value written today ("Sites of rules 9 and 10"); no site moves to
   `no-rule`.
2. Whether the order a format's own library applies (ONNX keeps the
   last of a repeated key) is `source-order` or `tie-break`, and
   whether configured fragments, merged in the order the configuration
   lists them, are `source-order`. Ruled: `source-order` for both.
3. Whether a clash of identifiers (`registry-key-ambiguous`) is in the
   scope of the conflict rules. Ruled: out of them (stderr, as today,
   no record).
