---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflict record and the other statement kinds, the plan

See also: [inventory.md](inventory.md) (every site that writes or reads
a conflict record or another statement kind, measured),
[pull-requests.md](pull-requests.md) (the pull requests, what each
needs, their proof), [questions.md](questions.md) (the questions for
the owner and what was not checked),
[conflict.md](../conflict.md) (the rules), [default-lookup.md](../default-lookup.md)
(the two layers), [wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md)
(the first measurement of this step),
[content-facts.md](../wiring-step-2/content-facts.md) (the step table
and the rule of the steps), [licences.md](../wiring-step-7/licences.md)
(step 7, which leaves the licence record to this step).

Status (2026-12-09): a plan, nothing built, no question answered yet.
Written on `main` at 6aa8df83. Each statement is marked: **measured**
(run here, offline, how is said), **read** (in the code, `file:line`
under `src/pitloom/` unless another root is named), **ruled** (with its
page) or **proposed** (this plan's, not ruled).

## What step 8 is

Row 8 of the step table (owner, 2026-12-08;
[content-facts.md](../wiring-step-2/content-facts.md#how-steps-2-to-9-ship-owner-2026-12-08)):
"the conflict record (`conflict/2`, with who won and by which rule);
enrichment, unification and artifact metadata in the new form". The two
guards of that page bind it: no release from `main` until step 9, and
an area is made output-neutral first, then its output changes.

Today (measured, [inventory.md](inventory.md)): 23 `conflict/1`
records in 17 of 79 SBOMs of an 81-run offline corpus; each candidate
holds `value`, `role`, a whole old-form `source` string and, for a
licence, `ref`. Not written: which candidate stood, the rule, the slot,
a grade. The typed record (`ConflictRecord`, `core/claim/_records.py:197`)
and its check (`conflict_problems`, `core/claim/_check_conflict.py:153`)
exist; nothing in `src` writes from them (read).

## Scope

In step 8 (proposed, from the step table and the pages named):

1. `conflict/2` in place of `conflict/1` at the three writers and their
   six producer branches (C1 to C3 of
   [writers.md](../wiring-step-7/writers.md#the-conflict-writers);
   [inventory.md](inventory.md#the-sites)).
2. The records the pages rule for this step and no writer makes today:
   a package pinned at several versions, on the main package's
   `locked_dependency` (ruled: step 5, Q7); a measured value that
   differs from a stated one (ruled: content-facts, open question 8,
   "waits for the conflict step"); the licence candidates passed over
   and the reason nothing is concluded (ruled: conflict.md, "Candidate
   status"; built as typed records in step 7, written here:
   [licences.md](../wiring-step-7/licences.md#what-waits-for-step-8)).
3. The selections with no record of [conflict.md](../conflict.md)
   ("Sites of rules 9 and 10", 7 sites) and the 6 more of the measured
   page: ruled in principle ("What is recorded", item 1: "a conflict is
   always recorded"), each open on `tie-break` or `no-rule`
   (conflict.md, "Open points" 1 and 2). Planned as the last group,
   after the owner's word ([questions.md](questions.md), Q3).
4. `enrichment/1`, `unification/1` and `artifact-metadata/2` in the new
   form (point 2 below).
5. The two run-record points that reach this step: two records with
   different defaults reaching one element (default-lookup.md, Open 6)
   and two records in one fragment with conflicting settings
   ([flip.md](../wiring-step-2/flip.md), "Open for the owner"); no
   ruling covers them ([questions.md](questions.md), Q4).

Not in step 8: the claims themselves (each area's), `agrees` (step 7,
PR 7.0 and 7.3), the lock hash against the index's hash (a roadmap
item, ruled: step 5, Q4), the `legacy` map and the old comment line
(step 9), the marker lines of the enrichment skill (`Role: inferred`;
labels of no one area, step 9 by the step table), the clash of ID
registry keys (conflict.md, open point 3; [questions.md](questions.md), Q8).

## 1. The `conflict/2` record

### Where it sits

- **On the element whose field it is**: the Annotation's `subject`, as
  today (measured: every record of the corpus has the element as
  subject). No `element` key in the JSON: the subject says it, as for
  `fields/2` (proposed; `ConflictRecord.element` stays a field of the
  typed record only).
- **On the main package for `locked_dependency`** (ruled: step 5, Q7).
- **Never for a field no element holds** (ruled: step 4, Q8, confirmed
  for any field 2026-12-09; README.md, "Keys"). So the `requires_python`
  record goes, as PR 4.2 plans; it is 1 of the 23 measured.
- **In every provenance format and at every detail level.** Measured:
  today's record is written as an Annotation with
  `format = "comment"`, with `detail = "minimal"`, with both and with
  `annotation`; `emit_provenance` filters only the field entries
  (`assemble/spdx3/provenance.py:266`, read). Proposed: the same for
  `conflict/2` (a conflict is always recorded, conflict.md item 1); no
  comment form of the record ([questions.md](questions.md), Q7).

### The keys

Every key singular snake_case (ruled: step 5, "Names are singular").
Proposed shape; the words not yet ruled are marked and asked in
[questions.md](questions.md), Q2.

| Key | Holds | Ruled or proposed |
| --- | --- | --- |
| `schema`, `kind` | `.../provenance/conflict/2`, `conflict` | ruled (flip-rulings, the markers; `CONFLICT_SCHEMA`, `core/claim/_vocab.py:394`) |
| `field` | Pitloom's field name (`license`, `version`, `locked_dependency`) | key ruled; `version` in place of `dependency_version` proposed (the field the dependency's element holds, O-15) |
| `candidate` | the list of candidates (was `candidates`) | ruled by the singular rule |
| `rule` | a map from slot to the selection or conclusion rule of that slot: `{"hasConcludedLicense": "statements-agree"}` | proposed form; a rule per slot is ruled (conflict.md, "Record shape") |
| `grade` | the list of graded pairs, each `{"pair": [i, j], "grade": "compatible"}` (was `grades`) | G1 ruled; the outer key singular by rule; the inner `grade` kept (proposed) |
| `no_conclusion` | why nothing is concluded (`differs`, `several-texts`, ...) | value ruled (conflict.md, "Candidate status"); key proposed, "no written key is fixed yet" there |

A candidate is a **claim record**: the dict `claim_record` gives
(`core/claim/_string.py:245`, read), the printer the `field` map of
`fields/2` uses (`assemble/spdx3/_provenance_encoders.py:281`, read),
flat (`source`, `kind`, `location`, `container`, `asserter`, `method`,
`technique`, `tool`, `basis`, `value`, ...), plus the candidate's own
keys: `status`, `slot`, `ref`, `value_type`, and its `rule` or
`reason` when it was passed over before any selection (ruled:
conflict.md, "Candidate status", never both). Flat, not the nested
`source` object of conflict.md's sketch: step 7's Q7 ruled that an
`agrees` entry has "the key names of a claim record" (proposed reading;
[questions.md](questions.md), Q2). The string printer `claim_entry`
(`core/legacy_entry.py:205`) is for the `Key: value` form and is not
used inside a JSON record (read: the `field` map holds records, not
strings).

### Who won and by which rule

- The winner is the candidate with `status: selected` in a slot that
  takes one value; in the declared licence slot all stand, `coexisting`
  (ruled: conflict.md, "Candidate status").
- The rule is in `rule`, per slot, and also on the standing claim, the
  element's own entry, as `Rule:` (proposed reading of two rulings:
  step 5, Q2, "`Rule: explicit-pin` only where two candidates were in
  hand and one was passed over"; step 5, Q3, "the rule comes with a
  conflict record"). A test holds the two equal per element.
- Today the winner is implicit: by order (`_setuptools_conflicts.py`,
  `_record`, the winner first; `_installed_reconcile.py:90`, the static
  side first, it wins), by kind (`deps_installed.py:172`, a pin wins
  over the lock, the lock over a range) or by slot (`deps_license.py:278`,
  declared and concluded). Read; each producer must say it in 8.1.

### Its relation to the element's own entry and to a run-record default

- The selected candidate is the same claim as the element's own entry
  for the field; the record repeats it so that it can be read alone
  (proposed). The entry is where a reader looks a value up
  (default-lookup.md, step 1); the record is never an answer of the
  lookup.
- **A field with a conflict record always has its own entry**, at
  every detail level, never only a default (proposed; from RR-8, the
  hash default holds "not where another claim for the same hash is
  recorded", and from the `minimal` ruling A of default-lookup.md,
  section 4). The case arises first for a measured hash against a
  stated one (content-facts, question 8).
- A candidate writes every facet, also one that equals a run-record
  default (proposed): a default answers for an element's field, not
  for a candidate.

### Merge and re-merge

Measured (`loom merge`, five merges of SBOMs made here): a fragment's
`conflict/1` record passes through, its subject following the element;
two copies of one SBOM merged give the record once (the Annotations
share an id and unify); a merged SBOM merged again with one of its
inputs keeps each record once. Proposed for `conflict/2`:

- a fragment's `conflict/1` passes unchanged (nothing reads it; no
  backward compatibility; a reader picks the parser by the marker, as
  ruled for `fields`);
- two records for one field on an element that a fold unifies stay two,
  each the record of its own run; equal records fold by id as today;
- the merge's own selections (`fragment-conflict`) write a record in
  the last group (scope item 3).

### Determinism

Measured: two runs of one project give byte-identical SBOMs today.
RFC 8785 does not order arrays (read: the comment at
`assemble/spdx3/provenance.py:135`). Proposed: candidates sorted by
status (`selected`, `coexisting`, `passed-over`), then slot, value and
source label; `grade` pairs computed after the sort; the step 7
hand-over asks for "a stable order of the candidates passed over"
([licences.md](../wiring-step-7/licences.md), PR 7.0 item 3). A new
record's Annotation id is minted as `Annotation-conflict-<n>`, as the
merge mints `Annotation-unification-<n>` (`fragments.py`,
`_emit_unification_annotations`, read), so that a record added where
none was does not renumber the `Annotation-n` after it (proposed).

### Hostile text

Measured: a `PKG-INFO` `License:` of `MIT` + U+202E + BEL + `evil`
reaches today's record with U+202E raw and BEL as `\u0007`;
`build_conflict_annotation` writes `canonical_json(statement)`
(`assemble/spdx3/provenance.py:154-161`, read) where the enrichment
record goes through `display_statement(...).note_into(...)`
(`provenance.py:190-194`). Proposed: `conflict/2` goes through the
same display escape and note; the bug in `conflict/1` is fixed on its
own first (PR 8.0b, [pull-requests.md](pull-requests.md)). A candidate
value may be a whole licence text (measured: numpydoc, about 1.5 KB);
it is kept as written (a cap bounds reading, never reporting).

### Example, before and after

Before (measured, `projects/installed-metadata-conflict`, trimmed):

```json
{"schema": "https://bact.github.io/pitloom/provenance/conflict/1",
 "kind": "conflict", "field": "version",
 "candidates": [
  {"role": "declared", "value": "1.0.0",
   "source": "Source: pyproject.toml | Field: project.version"},
  {"role": "declared", "value": "1.0.1",
   "source": "Source: sampleproject_installed_conflict.egg-info | File: PKG-INFO"}]}
```

After (drawn by hand from the rules; the facets of each claim are
step 4's and are not fixed here; the rule `source-order`, static over
installed, is conflict.md's rule 5):

```json
{"schema": "https://bact.github.io/pitloom/provenance/conflict/2",
 "kind": "conflict", "field": "version",
 "candidate": [
  {"status": "selected", "slot": "software_packageVersion",
   "source": "pyproject.toml", "kind": "manifest",
   "location": "project.version", "asserter": "originator",
   "basis": "declared", "value": "1.0.0"},
  {"status": "passed-over",
   "source": "PKG-INFO", "kind": "core-metadata",
   "container": "sampleproject_installed_conflict.egg-info",
   "asserter": "originator", "basis": "declared", "value": "1.0.1"}],
 "rule": {"software_packageVersion": "source-order"}}
```

The `slot` word for a property (here the SPDX property name) and
whether a `passed-over` candidate writes `slot: null` or leaves it out
(drawn here leaving it out) are part of Q2. Static and installed
metadata are one statement, settled by `source-order`, a difference
still recorded (conflict.md, "Rules"; ruled 2026-11-23). A dependency's version (measured in scratch: `six`,
pin `1.15.0` against the lock's `1.16.0`) would name `explicit-pin`.

## 2. The other statement kinds

Listed from the code (read: every `SCHEMA_BASE + "..."` and every
`"kind"` written; [inventory.md](inventory.md#the-statement-kinds)):

| Kind | Writer | Plan | Why |
| --- | --- | --- | --- |
| `fields/2` | `_provenance_encoders.py` | keep; each area's | the claim form, ruled (flip) |
| `fields/1` | none; read in a merge (`_fragments_flip.py`, `_run_record_write_out.py:92`) and by the credential finder | keep reading until step 9 | old fragments; step 9 is the clean-up |
| `run/1` | `_run_record.py` | keep; step 2's | ruled (RR-1) |
| `conflict/1` | `provenance.py:146` | change to `conflict/2` | this step |
| `enrichment/1` | `provenance.py:175`, from 3 call sites | change: options in Q5 | `role` and a whole old `source` string; `before` is always `null` (read: `enrich/readme.py:286`, `:346`, the only producer) |
| `unification/1` | `provenance.py:122`, from `fragments.py:313` | change to `unification/2`: `fragments` becomes `fragment` | ruled by the singular rule (`fragment` is named in it); no claim, an event of identity, so no facets (proposed) |
| `artifact-metadata/2` | `_provenance_artifact_metadata.py:60` | change to `artifact-metadata/3`: snake_case singular keys | camelCase today (`valueTypes`, `truncatedKeyCount`, `truncatedKeys`, `maxMetadataBytes`, `maxEntries`); words proposed (step 5, "Names are singular", not ruled one by one); Q6 |

A unification by `sha256` is not an `agrees` (the measured page names
it beside the agreements; [agreement-conflict.md](../wiring-step-7/agreement-conflict.md)
row 7 calls it "out of scope (step 9, other statement kinds)", while the
owner's step table puts unification in step 8; this plan follows the
step table).

The comment lines (`Metadata provenance:` and `/2`) and the three hash
comments that are not provenance (content-facts, "Also found") are no
statement kinds: step 9 and the areas.
