---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: questions for the owner, and what was not checked

See also: [conflicts.md](conflicts.md) (the plan),
[pull-requests.md](pull-requests.md) (which PR each question holds up),
[inventory.md](inventory.md) (the facts),
[conflict.md](../conflict.md) (the rules and its open points),
[default-lookup.md](../default-lookup.md) (Open 6),
[flip.md](../wiring-step-2/flip.md) ("Open for the owner").

Twelve questions, none answered. Searched before each was listed (by
`grep` on the words of the question, then reading the sections found):
`README.md`, `conflict.md`, `conflict-mappings.md`, `value-strength.md`,
`source.md`, `basis.md`, `reason.md`, `change.md`, `asserter.md`,
`default-lookup.md`, `resweep-rulings.md`, `renames-and-migration.md`,
the two measured pages and the folders `wiring-step-2/` to
`wiring-step-7/`. Blocking ones first; each names the PR it holds up.

## Q1. One output change for every conflict record, or one per area group

Blocks the order of 8.2.

Nearest rulings: the rule of the steps ("each area is first made
output-neutral ..., then one pull request changes that area's output";
content-facts.md); step 5's page, D6: "step 8, which writes `conflict/2`
for every area"; step 7's agreement-conflict.md: "Step 8 writes
`conflict/2` at every site". None says one pull request or several.

Facts: one builder writes every record (read: `provenance.py:146`);
its producers live in the files of steps 4, 5 and 7
([inventory.md](inventory.md#the-sites)); a candidate in the claim
form needs that area's claim form (4.2, 5.2, 7.3); step 7 has not
started. A reader picks a parser by the marker (ruled for `fields`).

| Option | Example |
| --- | --- |
| A. One PR 8.2 after 4.2, 5.2 and 7.3 | every SBOM moves from `conflict/1` to `conflict/2` at once |
| B. Three PRs: 8.2a project metadata (after 4.2), 8.2b a dependency's version and the locked package of several versions (after 5.2), 8.2c licences (after 7.3) | between 8.2a and 8.2c an SBOM can hold a `conflict/2` on `version` and a `conflict/1` on `license` |
| C. Each area's own output PR writes `conflict/2` for its sites | 4.2, 5.2 and 7.3 grow; their plans say "keeps `conflict/1` until step 8" |

Recommendation: B. The printer is shared (8.0a), so each group is
small and its sweep reads one field kind; no release falls between, so
a mixed SBOM never ships; C reopens three plans being built.

## Q2. The words of the record

Blocks 8.0a's constants (renaming later is cheap) and 8.2.

Nearest rulings: names singular snake_case (step 5, "Names are
singular": `candidate` named); G1 (`grades`, entries `pair`, `grade`);
conflict.md, "Candidate status": the no-conclusion values, "No written
key is fixed yet"; step 7, Q7: an `agrees` entry uses "the key names of
a claim record ..., not `label`: one source shape everywhere";
conflict.md, "Record shape" (a sketch with a nested `source`, from
before Q7).

| Point | Options | Recommendation |
| --- | --- | --- |
| a. A candidate's facets | flat, with the key names of a claim record, as Q7 rules for `agrees` ("one source shape everywhere"); the nested `source` of the sketch | nearly settled by Q7: confirm flat |
| b. The rule per slot | A. a map `"rule": {"hasConcludedLicense": "statements-agree"}`; B. a list of pairs | A: one rule per slot, keys sorted by RFC 8785 |
| c. The pairs graded | `"grade": [{"pair": [0, 1], "grade": "compatible"}]` (the outer key singular, the inner kept); or the inner `value` | keep the inner `grade` (G1's words) |
| d. Why nothing is concluded | `no_conclusion`; or `reason` at the record's level (a candidate has its own `reason`) | `no_conclusion` (as the typed record) |
| e. A dependency's version | the field `version` (what the element holds); or `dependency_version` as today | see below |
| f. A candidate passed over | `"slot": null`; or no `slot` key | no key (a claim leaves out what it does not say) |
| g. A slot that is a property | the SPDX property name (`software_packageVersion`); or Pitloom's field name | the SPDX name, as the licence slots use relationship names |

On e: today's C3 record sets a declared range (`>=4`) beside a locked
version (`3.6`) (measured). Step 5 holds a range in a field of its own,
`declared_constraint` (and rules it dropped, as no element holds it:
step 5, "Settled by a page"). So a record on `version` would mix claims
of two fields, a specifier and a version; conflict.md's `value_type`
exists for that case. Options: A. `version`, the range a candidate
with `value_type: specifier`; B. keep `dependency_version` as a field
of the record only; C. no record for a range the lock does not meet,
only for a pin against the lock (the range is not a value of the
version). Recommendation: A, since a range the lock breaks is the
statement that lost, and `value_type` says it is no version.

Example (flat, A, kept, `no_conclusion`), two declared licences, none
concluded:

```json
{"schema": ".../conflict/2", "kind": "conflict", "field": "license",
 "candidate": [{"status": "coexisting", "slot": "hasDeclaredLicense",
   "source": "pyproject.toml", "kind": "manifest", "location": "project.license",
   "asserter": "originator", "basis": "declared", "value": "MIT"}, ...],
 "grade": [{"pair": [0, 1], "grade": "compatible"}],
 "no_conclusion": "differs"}
```

## Q3. What a candidate's value keeps: a `|`, a whole licence text

Blocks 8.0a's printer.

Nearest rulings: conflict.md, "Candidate status": a value that names no
licence is "kept only in the conflict record, as written"; AGENTS.md:
caps bound reading, never reporting. No page rules the `|`.

Facts: the claim-record route passes every value through
`sanitize_provenance_text`, which writes `|` as `/` (probed: `A | B`
gives `A / B`; a line break and the length are kept); it guards the
`Key: value | Key: value` string form, and a JSON value needs no such
guard. Today's `conflict/1` writes the value raw (measured: numpydoc's
whole BSD text, about 1.5 KB, line breaks in it).

| Option | Example |
| --- | --- |
| A. `value` as read, JSON-escaped and display-escaped only (8.0b), no `sanitize_provenance_text`; the facets go through it as in a claim record | `"value": "MIT \| Apache"` stays |
| B. As a claim record: `\|` becomes `/` | `"value": "MIT / Apache"` |
| C. A long text replaced by its digest, the text kept nowhere | `"value": "sha256:..."` |

Recommendation: A. "As written" is ruled for the value that names no
licence, and the escape that `|` needs belongs to the string form only.

## Q4. The id of a conflict record

Blocks 8.2 (the id check) and 8.4.

Nearest rulings: none on ids of records. Content-facts, "What changes in
the output": the `Annotation-n` counters must not move ("a new
annotation on an element that had none renumbers those after it").

Facts (read): today a record is `Annotation-n`, minted where it is
written; the merge mints `Annotation-unification-<n>`
(`fragments.py`, `_emit_unification_annotations`).

| Option | Example |
| --- | --- |
| A. Every conflict record, today's and new, as `Annotation-conflict-<n>` in 8.2 | today's records change id once, in 8.2; then no new record moves another |
| B. Today's keep `Annotation-n`, new ones (8.4) `Annotation-conflict-<n>` | two id forms for one kind in one SBOM |
| C. All `Annotation-n`; accept the moves 8.4 causes | the sweep lists every moved id |

Recommendation: A: one form per kind, one move, in the PR that changes
the record anyway.

## Q5. `tie-break` or `no-rule` at the 7 sites of rules 9 and 10

Blocks 8.4 for those 7 rows only.

Nearest rulings: conflict.md, "What is recorded", item 1 (a conflict is
always recorded; each row of "Sites of rules 9 and 10" is "work for the
code stage"); C3 (resweep-rulings.md). Open there: point 1 ("a site
that moves to `no-rule` loses a value that is written today"), point 2
(ONNX's repeated key; configured fragments in their order). Ruled for
two sites: a package at several versions is `no-rule` with a record
(step 5, Q7); a release's file digests are no rivals (step 5, Q3).

Not in this question: the 6 selections of the measured page, which use
rules 2, 4 and 5; for them item 1 rules a record where values differ
(conflicts.md, scope item 3).

Facts (read; measured only `fragment-conflict`, 2 lines in one scratch
merge): 5 of the 7 use a tie-break today; each writes a `WARNING:` or
nothing.

| Option | Example |
| --- | --- |
| A. Every site keeps today's value: `tie-break`, the others `passed-over` in a record; ONNX and configured fragments `source-order` | `fragment-conflict`: the first value stands, the other `passed-over`, `rule: tie-break` between two `loom merge` fragments |
| B. Every site `no-rule`: the slot stays empty | the merged element loses its `name` |
| C. Per site, after a before/after sweep of each | |
| D. Records at these sites after step 9, filed on the roadmap | |

Recommendation: A, then C for any site the owner names. A loses no
value written today; ONNX keeps protobuf's last value as the format's
own reading.

## Q6. Two run records that reach one element (default-lookup.md, Open 6; flip.md, two records in one fragment)

Blocks 8.5. That step 8 has these points is this plan's proposal: no
page assigns them.

Nearest rulings: O-18 and RR-3 (a default reaches only its own run's
elements; a merged SBOM holds several records); RR-3 as built (an
element whose hashes a fold changed leaves every scope and its entry is
written out, `_run_record_write_out.py`); RR-8 (the default holds "not
where another claim for the same hash is recorded").

Facts (read, not run): the merge's check accepts a fragment's default
for `verified_using` with other `applies_to` words
(`_run_record_check.py:66`, `_default_valid`); a fold of equal digests
keeps the element in both scopes (`_run_record_merge.py`,
`RunReach.fold`, which compares hashes only); two records in one
fragment with different settings are both adopted with no line
(flip.md). A merged SBOM used as a fragment holds several records by
right (RR-3), each with its own scope.

| Option | Example |
| --- | --- |
| A. An element lies in at most one scope: when a fold or a fragment puts it in two whose defaults or settings differ, it leaves both and its entries are written out, with an `INFO:` line | a `model` unified from two runs: its `verified_using` entry written on it |
| B. The first record in merge order reaches it (`tie-break`) | the base's default answers |
| C. A conflict record on the element's field, the two defaults as candidates, `no-rule` | a `conflict/2` on `verified_using` with no source |
| D. The check refuses a fragment record whose scope overlaps another's with different defaults or settings | the fragment's elements get no default |

Recommendation: A. It extends the write-out already built and treats
disjoint scopes with different settings (a merged SBOM) as two runs.
C is not taken: a default is no claim found in a source, and the
values are equal.

## Q7. The enrichment record

Blocks 8.3c.

Nearest: [renames-and-migration.md](../renames-and-migration.md), item
7 (a draft, checked at dfa11c14): `enrichment/1` to `enrichment/2`,
and `unification/1` and `artifact-metadata/2` "stay" (no renamed key
then). The singular-names ruling (2026-12-09) overrides the second
part: `fragments` and the camelCase keys change (conflicts.md, point 2).
The measured page: `enrichment/1` "has no asserter and no method;
`before` has no place in a claim".

Facts: one producer, the card reader (`enrich/readme.py`); `before` is
always `null` (read: lines 286 and 346); the field's own entry already
names the card (measured); the record's Annotation carries the
enrichment run's `CreationInfo` and `Tool` (`pitloom.enrich.readme`),
the only place that says which run filled a field of an existing
element (read: `creation_info.py:309`, its docstring).

| Option | Example |
| --- | --- |
| A. Retire it: the field's claim says where the value came from | no Annotation; the dataset element keeps its own `CreationInfo` |
| B. `enrichment/2`: `change` (singular), each `{field, value}` plus the claim's facets (flat, Q2 a); no `before`, no `role` | `{"field": "license", "value": "mit", "source": "README.md", "kind": "card", "asserter": "originator", "basis": "declared"}` |
| C. Keep `enrichment/1` until step 9 | |

Recommendation: B, as the draft plans: it keeps the run's
`CreationInfo` (N3) and drops the two keys the claim model has no place
for.

## Q8. The keys of the artifact metadata record, and where its limits go

Blocks 8.3b.

Nearest rulings: names singular snake_case; proposed and not ruled one
by one (step 5, "Names are singular"): `value_type`, `truncated_key`,
`entry_limit`. Ruled (content-facts, question 7): "The limits of the
run are written once, in the run record". Ruled for step 3: the fixed
reader limits are the run-record settings `reader_field_limit` and
`reader_model_limit`, value `fixed` (wiring-steps-3-to-6-measured.md;
built in PR 3.4). A size setting is named as O-14 and O-17 have it
(`model_extract_size`, `hub_timeout`; its reason `over-<setting>`).

Facts (read: `_provenance_artifact_metadata.py`): keys `format`,
`metadata`, `valueTypes`, `truncated`, `truncatedKeyCount`,
`truncatedKeys`, `maxMetadataBytes`, `maxEntries`. `maxEntries` is
`MAX_MODEL_ENTRIES`, limit F1 of
[wiring-step-3/limits.md](../wiring-step-3/limits.md), whose setting is
`reader_field_limit`. `maxMetadataBytes` is the value of
`--max-source-metadata-bytes`.

| Option | Example |
| --- | --- |
| A. Rename all in place: `value_type`, `truncated`, `truncated_key_count`, `truncated_key`, `max_metadata_bytes`, `entry_limit` | `"truncated_key": ["tokenizer.ggml.tokens"]` |
| B. Rename the record's own keys (`value_type`, `truncated`, `truncated_key_count`, `truncated_key`); `maxEntries` goes (the run record's `reader_field_limit`, ruled for step 3); `maxMetadataBytes` goes to a run-record setting named by that rule (proposed: `source_metadata_size`) | the record says what was cut; the run record says the limits |

Recommendation: B, by the ruling that limits are written once. 8.3b
then waits for PR 3.4.

## Q9. A conflict record across a merge

Blocks the merge cases of 8.2 and `fragment-conflict` in 8.4.

Nearest: flip.md, the table of PR 2.3a ("unification, conflict,
enrichment statements: nothing reads them; kept"); O-18 (a record
belongs to its run). Nothing on a record's subject or candidates after
a fold.

Facts (measured): a fragment's record follows its element; two copies
of one SBOM give it once (equal ids unify). Read: a fragment's
Annotation keeps its own document's id.

| Point | Options | Recommendation |
| --- | --- | --- |
| a. The subject after a fold | the survivor (as today); the dropped element's id | the survivor |
| b. The id | the fragment's own (as today); re-minted in the merged document | the fragment's own |
| c. A record the merge makes (two runs' values) | each candidate names its fragment in `container` (the file merged); a key `fragment`; nothing | `container`, as for any file a claim was read from |
| d. Two records on one field of a unified element | both kept; folded into one | both kept: each is its run's |

## Q10. The record in every format and at every detail level

Does not block; it fixes a test of 8.2.

Nearest: conflict.md, item 1 ("a conflict is always recorded"); R-2s
(the comment line holds what `minimal` keeps); nothing on a record in
the comment form. Facts (measured): an Annotation in all four
configurations tried; no comment line names it.

Options: A. as today; B. also a comment line; C. none in the comment
form. Recommendation: A.

## Q11. The `sbom-enrich` skill and conflict records

Does not block.

Facts (read): the skill reads no conflict record; its step e and
`provenance-roles.md` step 6 compare its value with the base SBOM's and
write `Overrides: <value> | Reason: <why>` in its fragment's comment.
Nearest: README.md, "Use cases" (skills read `Asserter` and `Basis`).

Options: A. the skill reads `conflict/2` before it proposes a value
for a field that has one, and says so in its report (a `SKILL.md`
change in 8.2); B. no change. Recommendation: A, with the marker lines
left to step 9.

## Q12. A clash of ID registry keys

Does not block. Nearest: conflict.md, open point 3 (an identifier, not
a claim; not ruled). Options: A. out of the conflict rules (stderr, as
today); B. a record. Recommendation: A.

## Settled by a page (no question)

| Point | Ruling |
| --- | --- |
| No record for a field no element holds | step 4, Q8 (2026-12-08, confirmed 2026-12-09) |
| A package at several versions in a lock: a record on `locked_dependency`, `no-rule` | step 5, Q7 |
| A release's several file digests: no record | step 5, Q3 |
| A lock hash against the index's: not this step | step 5, Q4 (a roadmap item) |
| Agreement: `agrees` on the standing claim, not a record | the measured page; step 7, Q7 |
| A detection passed over: `sbom-tool`, `detected`, `matched`, `passed-over` | conflict.md, "Candidate status" |
| A value that names no licence: `passed-over`, `not-comparable` | the same |
| The rule on the standing claim too | step 5, Q2 and Q3 (this plan's reading of both) |
| A measured value against a stated one: a record in this step | content-facts, question 8 |
| The 6 selections of rules 2, 4, 5 with no record: a record where values differ | conflict.md, item 1 (this plan's reading) |
| No legacy reader for an older `conflict/1` | flip-rulings.md, the markers: no backward compatibility |
| Grades | G1, G2 |

## Not checked

- **No network.** Every online site (a Hub card against its licence
  files, after PR 7.2; the PyPI and Hub routes).
- **Windows** and Linux: macOS only; the proposed fixture projects not
  dry-run.
- **The environment**: the 18 dependency licence records come from the
  `.venv`; `loom env` was not run.
- Models with `--enrich` over the corpus (one scratch card only); which
  enrichment call site each scratch run reached; which assertion in
  each test file holds which key.
- Two different SBOMs with equal records on an element a fold unifies.
- The 12 selections with no record other than `fragment-conflict`; the
  measured page's count of 17.
- `minimal` and the comment form for the other three kinds.
- The format-gap ledger for a rival value; the hostile case beyond one
  `License:` header; a record with many candidates.
- No second session checked these numbers; each was run once.
