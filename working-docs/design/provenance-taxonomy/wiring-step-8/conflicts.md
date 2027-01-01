---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflict record and the other statement kinds, the plan

See also: [inventory.md](inventory.md) (every site that writes or reads
a conflict record or another statement kind, measured),
[pull-requests.md](pull-requests.md) (the pull requests, what each
needs, their proof), [questions.md](questions.md) and
[questions-7-to-12.md](questions-7-to-12.md) (the twelve questions,
each with the owner's ruling, and what was not checked),
[conflict.md](../conflict.md) (the rules), [default-lookup.md](../default-lookup.md)
(the two layers), [wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md)
(the first measurement of this step),
[content-facts.md](../wiring-step-2/content-facts.md) (the step table
and the rule of the steps), [licences.md](../wiring-step-7/licences.md)
(step 7, which leaves the licence record to this step).

Status now, item by item: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md)
(2026-12-23; Q14 to Q18 are ruled since, Q15 and Q16 built).

Status (2026-12-09): a plan. Twelve questions are ruled; one more,
[step 8 Q13](questions-7-to-12.md#step-8-q13-what-a-candidate-holds-of-its-claim-ruled),
was opened 2026-12-09 by PR 714 and is ruled (owner, 2026-12-09: b,
then A; built 2026-12-23:
[as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)).
The twelve are ruled (owner,
2026-12-09) and the rulings are carried into this page. Built: the
display escape of today's record (#702), `unification/2` (#703) and
the typed side of `conflict/2` (its printer, parser, checks and slot
words: [pull-requests.md](pull-requests.md), row 8.0a; no writer
calls it), and the typed records held, output-neutral, for project
metadata (8.1a in part, #725) and a dependency's version (8.1b, #731);
every other ruling here is "ruled, not built".
Written on `main` at 6aa8df83 (the runs); line numbers read again on
c0b35115. Each statement is marked: **measured** (run here, offline,
how is said), **read** (in the code, `file:line`
under `src/pitloom/` unless another root is named), **ruled** (with its
page) or **proposed** (this plan's, not ruled).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). What this plan says of reading
> `fields/1` or writing `conflict/1` is history.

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
a grade. The typed record (`ConflictRecord`, `core/claim/_records.py:203`)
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
3. The selections with no record, two kinds. (a) The 7 rows of
   [conflict.md](../conflict.md), "Sites of rules 9 and 10": a record
   is ruled in principle ("What is recorded", item 1), and each keeps
   the value written today, with `tie-break` or `source-order` (ruled:
   [questions.md](questions.md), Q5). (b) The 6 more of the measured
   page (the order of lock files, pin over lock over environment, a
   fragment over a generated value, the first licence file, the card
   over the file, the first dataset field met): read as rules 2, 4
   and 5 (`synthesized-yields`, `explicit-pin`, `source-order`), so
   item 1 already rules a record where two values differ and no
   question is open on the rule (this plan's reading; the last, the
   first dataset field, may be the `tie-break` of the
   `dataset-conflict` row and goes with (a) if so). Counted from the
   pages: the "Sites today" column of conflict.md's rules 1 to 7 names
   17 sites (3 + 2 + 2 + 1 + 7 + 1 + 1), the number the measured page
   says "still exist"; the 7 rows of rules 9 and 10 are apart from
   them; the measured page's 6 are "not listed there", though one of
   them, pin over lock over environment, is rule 4's example. So (b)
   is 5 sites new to conflict.md and 1 it names. Planned as the last
   group.
4. `enrichment/1`, `unification/1` and `artifact-metadata/2` in the new
   form (point 2 below); the unification record is built (#703,
   `unification/2`).
5. The two run-record points (their place in this step was this plan's
   proposal; the rule is ruled, [questions.md](questions.md), Q6: an
   element lies in at most one scope): two
   records with different defaults reaching one element
   (default-lookup.md, Open 6) and two records in one fragment with
   conflicting settings ([flip.md](../wiring-step-2/flip.md), "Open for
   the owner"). They are about a merge's defaults, not a field's
   values; they sit here because no other step has them.

Not in step 8: the claims themselves (each area's), `agrees` (step 7,
PR 7.0 and 7.3), the lock hash against the index's hash (a roadmap
item, ruled: step 5, Q4), the `legacy` map and the old comment line
(step 9), the marker lines of the enrichment skill (`Role: inferred`;
labels of no one area, step 9 by the step table), the clash of ID
registry keys (ruled out of the conflict rules:
[questions-7-to-12.md](questions-7-to-12.md), Q12).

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
  (`assemble/spdx3/provenance.py:266`, read). Ruled
  ([questions-7-to-12.md](questions-7-to-12.md), Q10): the same for
  `conflict/2`; no comment form of the record.

### The keys

Every key singular snake_case (ruled: step 5, "Names are singular").
The words are ruled (owner, 2026-12-09: [questions.md](questions.md),
Q2, with the naming convention restated there); built in the typed
record's printer and parser (`core/claim/_conflict_json.py`), written
by no writer yet.

| Key | Holds | Ruled or proposed |
| --- | --- | --- |
| `schema`, `kind` | `.../provenance/conflict/2`, `conflict` | ruled (flip-rulings, the markers; `CONFLICT_SCHEMA`, `core/claim/_vocab.py:399`) |
| `field` | Pitloom's field name (`license`, `version`, `locked_dependency`) | ruled; `version` in place of `dependency_version` ruled (Q2 e) |
| `candidate` | the list of candidates (was `candidates`) | ruled by the singular rule |
| `rule` | a map from slot to the selection or conclusion rule of that slot: `{"license_concluded": "statements-agree"}` | ruled (Q2 b) |
| `grade` | the list of graded pairs, each `{"pair": [i, j], "grade": "compatible"}` (was `grades`) | ruled (G1; Q2 c: the outer key singular, the inner `grade` kept) |
| `no_conclusion` | why nothing is concluded (`differs`, `several-texts`, ...) | ruled (value: conflict.md, "Candidate status"; key: Q2 d) |

A **slot word** is Pitloom's own, format-neutral name, never a
property or relationship name of SPDX (ruled, Q2 g): the field name
for a field with one slot (`version`), `license_declared` and
`license_concluded` for a licence. The mapping to SPDX
(`software_packageVersion`, `hasDeclaredLicense`,
`hasConcludedLicense`) belongs to the mapping pages. Built
(2026-12-09): `LICENSE_DECLARED_SLOT` and `LICENSE_CONCLUDED_SLOT`
(`core/claim/_vocab.py`) hold these words. Until the ruling of 2026-12-24
([name-ledger](../name-ledger/README.md)) the words were
`declared_license` and `concluded_license`, which development versions
wrote and no release did; before 2026-12-09 the SPDX names, which no
writer printed.

A candidate is written **flat, with the key names of a claim record**
(`source`, `kind`, `location`, `container`, `asserter`, `method`,
`technique`, `tool`, `basis`, `value`, ...), plus its own keys:
`status`, `slot`, `ref`, `value_type`, `note`, and its `eligibility_rule`
or `reason` when it was passed over before any selection (ruled:
conflict.md, "Candidate status"; since 2026-12-09, step 8 Q13-b: A, the
shut-out rule is `eligibility_rule`, and `rule` on a candidate is the
claim's own; not both `eligibility_rule` and `reason`: taken, owner to
confirm). Step 8 Q13 b (ruled 2026-12-09, built 2026-12-23:
[as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)):
the Python `Candidate` holds its `Claim` plus `status`, `slot`, `ref`,
`value_type`, `fragment`, `eligibility_rule`; the record's shape stays
flat. The flat form is ruled
(Q2 a), as step 7's Q7 ruled it for an `agrees` entry; so are
`value_type: specifier` on a range candidate (Q2 e; the docstring of
`Candidate` says so since 2026-12-09) and
that a candidate passed over has no `slot` key (Q2 f). A candidate of
a record the merge makes also names its fragment, under `fragment`
(ruled: [questions-7-to-12.md](questions-7-to-12.md), Q9 b).

As built: the candidate printer calls `claim_record` on the candidate's
`Claim`, then adds the candidate's own keys, so `_string.py` is unchanged and
there is one printer of the facets. What follows is the reading before
that.

The printer is **not** `claim_record` as it stands (read):
`claim_record` (`core/claim/_string.py:278`) takes a `Claim`, and the
typed `Candidate` (`core/claim/_records.py:165`) is another class (no
`field`, no `package`; its own `status`, `slot`, `ref`, `note`, `rule`,
`reason`). 8.0a needs a candidate printer that shares the facet part
of `claim_record`: it edits `_string.py` (and `_vocab.py` for any new
constant), files other branches hold now
([pull-requests.md](pull-requests.md)). `claim_entry`
(`core/legacy_entry.py:208`) prints the `Key: value` string form and is
not used inside a JSON record.

On that route every value passes `sanitize_provenance_text`, `Value`
included (read: `_string.py:289`), which writes `|` as `/` (probed on
the merged tree: `MIT | Apache` gives `MIT / Apache`; a line break
stays, 5,000 characters stay 5,000). The `fields/2` claims of PR 694
are written so. A candidate printed the same way equals its standing
claim; one printed as read does not. Ruled
([questions.md](questions.md), Q3): a candidate is sanitised exactly
as a claim, and a rival value loses its `|` (a loss, stated); a
lossless handling of `|` is open for step 9, its design not ruled.

### Who won and by which rule

- The winner is the candidate with `status: selected` in a slot that
  takes one value; in the declared licence slot all stand, `coexisting`
  (ruled: conflict.md, "Candidate status"), but a licence kept by a rule
  is `selected` there (ruled since: Q14 B).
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
  for the field (printed alike, ruled: Q3); the record repeats it so that it can be read alone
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

- a fragment's `conflict/1` passes a merge unchanged, as text that
  is not read, with no line about it (ruled:
  [questions-7-to-12.md](questions-7-to-12.md), Q9 a, its `WARNING:`
  superseded the same day by the ruling on
  [step 9, Q1](../wiring-step-9/questions.md)). PR 694 still
  reads a `fields/1` statement at a merge
  (`_run_record_write_out.py:92`, `_fragments_flip.py`), until step 9
  removes that. A
  0.25.x record carries the old `pitloom.dev` marker, which no reader
  takes for Pitloom's (O-8, as ruled last 2026-12-29);
- decided by the builder, not asked: the subject is the survivor of a
  fold (as today; the dropped element's id would leave a dangling
  subject), and the record keeps its own id from the fragment (its
  document's namespace; a re-mint would break the fold of equal
  records by id, measured above); the id form is ruled (Q4, below);
- two records a build made for one field, on an element that a fold
  unifies, stay two, each the record of its own run; equal records fold by
  id as today;
- the merge's own selections (`fragment-conflict`) have one record per
  element and field, joined at a re-merge
  ([built](../../../implementation/provenance-taxonomy/wiring-step-8/fragment-conflict-as-built.md)).

A record whose candidates come from two runs (the merge's own) names
each candidate's fragment under the key `fragment`, not `container`
(ruled: [questions-7-to-12.md](questions-7-to-12.md), Q9 b).

### Determinism

Measured: two runs of one project give byte-identical SBOMs today.
RFC 8785 does not order arrays (read: the comment at
`assemble/spdx3/provenance.py:135`). Proposed: candidates sorted by
status (`selected`, `coexisting`, `passed-over`), then slot, value and
source label (built as proposed, 2026-12-09: `ordered_conflict`,
`core/claim/_conflict_json.py`, which moves the `grade` pairs with
the candidates; no builder calls it yet). The sort belongs in the typed builder, not the printer:
the `grade` pairs name places in the list, and they are computed where
the record is built (read: `_license_claims.py`, `_conflict` and
`_grades`), so the printer only writes the order it is given. The
step 7 hand-over asks for "a stable order of the candidates passed
over" ([licences.md](../wiring-step-7/licences.md), PR 7.0 item 3).

The id of a record: today `Annotation-n`, from one counter per
prefix and document (read: `core/models.py:226`, `generate_spdx_id`),
minted after the main package's `fields` Annotation of a project
(`assemble/spdx3/document.py:255`) and before the later Annotations
(`:279` against the acquisition record at `:403`; the licence record
inside `attach_main_package_license`, `:267`). So any change to which
conflict records take that counter renumbers every `Annotation-n`
minted after them. Annotation ids are not in the ID registry (read: no
`Annotation` in `src/pitloom/id_registry/`; it keys files, models and
packages, `keys.py`), so a renumbering moves no pinned id, but it moves
the ids a consumer of two SBOMs compares.

Ruled ([questions.md](questions.md), Q4): every record kind gets the
id `Annotation-<kind>-<n>`, one counter per kind. Conflict records
move to `Annotation-conflict-<n>` in 8.2; the other kinds (`fields`,
`run`, `enrichment`, `artifact-metadata`) move together in one step 9
PR. Not built.

### Hostile text

Measured: a `PKG-INFO` `License:` of `MIT` + U+202E + BEL + `evil`
reaches today's record with U+202E raw and BEL as `\u0007`;
`build_conflict_annotation` writes `canonical_json(statement)`
(`assemble/spdx3/provenance.py:154-161`, read) where the enrichment
record goes through `display_statement(...).note_into(...)`
(`provenance.py:190-194`). `display_statement`'s docstring excludes a
statement "naming elements by `spdxId`" (read:
`_provenance_encoders.py:82-94`), and a licence candidate holds `ref`,
an spdxId; so the escape needs that rule restated for the conflict
record. Proposed: `conflict/2` goes through the display escape and
note. The bug in `conflict/1` was fixed on its own first (PR 8.0b,
merged as #702; it also fixed a lone-surrogate crash in
`display_statement`; [pull-requests.md](pull-requests.md)), so the
measurement above is of the tree before #702.

A candidate value may be a whole licence text (measured: numpydoc,
about 1.5 KB, line breaks in it). Today it is written as read; through
the claim-record route a `|` in it becomes `/` (above; ruled so, Q3).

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

After (drawn by hand from the rules and the rulings of Q2; the facets
of each claim are step 4's and are not fixed here; the rule
`source-order`, static over installed, is conflict.md's rule 5):

```json
{"schema": "https://bact.github.io/pitloom/provenance/conflict/2",
 "kind": "conflict", "field": "version",
 "candidate": [
  {"status": "selected", "slot": "version",
   "source": "pyproject.toml", "kind": "manifest",
   "location": "project.version", "asserter": "originator",
   "basis": "declared", "value": "1.0.0"},
  {"status": "passed-over",
   "source": "PKG-INFO", "kind": "core-metadata",
   "container": "sampleproject_installed_conflict.egg-info",
   "asserter": "originator", "basis": "declared", "value": "1.0.1"}],
 "rule": {"version": "source-order"}}
```

The slot word of a field with one slot is the field name, and a
`passed-over` candidate has no `slot` key (both ruled, Q2 g and f).
Static and installed
metadata are one statement, settled by `source-order`, a difference
still recorded (conflict.md, "Rules"; ruled 2026-11-23). A
dependency's version (measured in scratch: `six`, pin `1.15.0` against
the lock's `1.16.0`) would name `explicit-pin`.

## 2. The other statement kinds

Listed from the code (read: every `SCHEMA_BASE + "..."` and every
`"kind"` written; [inventory.md](inventory.md#the-statement-kinds));
Q7 and Q8 are in [questions-7-to-12.md](questions-7-to-12.md):

| Kind | Writer | Plan | Why |
| --- | --- | --- | --- |
| `fields/2` | `_provenance_encoders.py` | keep; each area's | the claim form, ruled (flip) |
| `fields/1` | none; read in a merge (`_fragments_flip.py`, `_run_record_write_out.py:92`) and by the credential finder | keep reading until step 9, then not read at all (ruled, step 9, Q1) | old fragments; step 9 is the clean-up |
| `run/1` | `_run_record.py` | keep; step 2's | ruled (RR-1) |
| `conflict/1` | `provenance.py:146` | change to `conflict/2` | this step |
| `enrichment/1` | `provenance.py:175`, from 3 call sites | change to `enrichment/2`, in the shape of a `fields` statement: `field`, a map from field name to claim record; no `before`, `role` or `change` list (ruled: Q7; not built) | `role` and a whole old `source` string; `before` is always `null` (read: `enrich/readme.py:286`, `:346`, the only producer) |
| `unification/2` (was `unification/1` until #703) | `provenance.py:122`, from `fragments.py:313` | built in #703: `fragments` became `fragment`; a fragment's old `unification/1` passes a merge as it is | ruled by the singular rule (`fragment` is named in it); no claim, an event of identity, so no facets (proposed) |
| `artifact-metadata/2` | `_provenance_artifact_metadata.py:60` | change to `artifact-metadata/3` (the marker number is this plan's): `value_type`, `truncated`, `truncated_key_count`, `truncated_key`; `maxEntries` and `maxMetadataBytes` leave the record for the run record (ruled: Q8; not built) | camelCase today (`valueTypes`, `truncatedKeyCount`, `truncatedKeys`, `maxMetadataBytes`, `maxEntries`); the builder checks whether `truncated` and `truncated_key_count` are derivable from `truncated_key` (the outcome not ruled) |

A unification by `sha256` is not an `agrees` (the measured page names
it beside the agreements; [agreement-conflict.md](../wiring-step-7/agreement-conflict.md)
row 7 calls it "out of scope (step 9, other statement kinds)", while the
owner's step table puts unification in step 8; this plan follows the
step table).

The comment lines (`Metadata provenance:` and `/2`) and the three hash
comments that are not provenance (content-facts, "Also found") are no
statement kinds: step 9 and the areas.
