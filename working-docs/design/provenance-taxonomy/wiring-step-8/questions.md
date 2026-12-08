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

Eight questions, none answered. Searched before each was listed (by
`grep` on the words of the question, then reading the sections found):
`README.md`, `conflict.md`, `conflict-mappings.md`, `value-strength.md`,
`source.md`, `basis.md`, `reason.md`, `change.md`, `asserter.md`,
`default-lookup.md`, `resweep-rulings.md`, the two measured pages and
the folders `wiring-step-2/` to `wiring-step-7/`. Blocking ones first;
each names the PR it holds up.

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
small and its sweep reads one field kind; no release falls between
(the guard), so a mixed SBOM never ships; C reopens three plans being
built.

## Q2. The words of the record

Blocks 8.0a's constants (renaming later is cheap) and 8.2.

Nearest rulings: names singular snake_case (step 5, "Names are
singular": `candidate` named); G1 (`grades`, entries `pair`, `grade`);
conflict.md, "Candidate status": the no-conclusion values, "No written
key is fixed yet"; step 7, Q7: an `agrees` entry has "the key names of
a claim record"; conflict.md, "Record shape" (a sketch with a nested
`source` object, from before Q7).

| Point | Options | Recommendation |
| --- | --- | --- |
| a. A candidate's facets | A. flat, as `claim_record` writes a claim in `fields/2` (`source`, `kind`, `location`, ... at the top); B. `source` as an object `{label, kind, location}` as the sketch | A: one printer for a claim everywhere, and Q7's words |
| b. The rule per slot | A. a map `"rule": {"hasConcludedLicense": "statements-agree"}`; B. a list of pairs | A: one rule per slot, keys sorted by RFC 8785 |
| c. The pairs graded | `"grade": [{"pair": [0, 1], "grade": "compatible"}]` (the outer key singular, the inner kept); or the inner `value` | keep the inner `grade` (G1's words) |
| d. Why nothing is concluded | `no_conclusion`; or `reason` at the record's level (a candidate has its own `reason`) | `no_conclusion` (as the typed record) |
| e. A dependency's version | the field `version` (what the element holds); or `dependency_version` as today | `version` (Pitloom's field name, O-15) |
| f. A candidate passed over | `"slot": null`; or no `slot` key | no key (as a claim leaves out what it does not say) |
| g. A slot that is a property | the SPDX property name (`software_packageVersion`); or Pitloom's field name | the SPDX name, as the licence slots use relationship names |

Example (A, A, kept, `no_conclusion`), two declared licences, none
concluded:

```json
{"schema": ".../conflict/2", "kind": "conflict", "field": "license",
 "candidate": [{"status": "coexisting", "slot": "hasDeclaredLicense",
   "source": "pyproject.toml", "kind": "manifest", "location": "project.license",
   "asserter": "originator", "basis": "declared", "value": "MIT"}, ...],
 "grade": [{"pair": [0, 1], "grade": "compatible"}],
 "no_conclusion": "differs"}
```

## Q3. `tie-break` or `no-rule` at each site, and whether the sites with no record are step 8's

Blocks 8.4.

Nearest rulings: conflict.md, "What is recorded", item 1 (a conflict is
always recorded; every site of rules 9 and 10 is "work for the code
stage"); C3 (resweep-rulings.md). Open there: point 1 (which sites keep
`tie-break`, which become `no-rule`: "a site that moves to `no-rule`
loses a value that is written today"), point 2 (ONNX's repeated key;
configured fragments in their order). Ruled for two sites: a package at
several versions is `no-rule` with a record (step 5, Q7); a release's
file digests are no rivals (step 5, Q3).

Facts (read; measured only `fragment-conflict`, 2 lines in one scratch
merge): 7 sites in conflict.md and 6 more on the measured page; 5 use a
tie-break today; each writes a `WARNING:` or nothing.

| Option | Example |
| --- | --- |
| A. Every site keeps today's value: `tie-break`, the others `passed-over` in a record; ONNX and configured fragments `source-order` | `fragment-conflict`: the base's name stands, the fragment's is `passed-over`, `rule: tie-break` between two `loom merge` fragments |
| B. Every site `no-rule`: the slot stays empty | the merged element loses its `name` |
| C. Per site, after a before/after sweep of each, in step 8 | |
| D. Records at these sites after step 9, filed on the roadmap | step 8 holds only the ruled records |

Recommendation: A, then C for any site the owner names. A loses no
value written today, so no reversed reading; ONNX keeps protobuf's last
value as the format's own reading.

## Q4. Two run records that reach one element (default-lookup.md, Open 6; flip.md, two records in one fragment)

Blocks 8.5.

Nearest rulings: O-18 and RR-3 (a default reaches only its own run's
elements; a merged SBOM holds several records); RR-3 as built (an
element whose hashes a fold changed leaves every scope and its entry is
written out, `_run_record_write_out.py`); RR-8 (the default holds "not
where another claim for the same hash is recorded"). Neither case is
ruled.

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
| A. An element lies in at most one scope: when a fold or a fragment puts it in two whose defaults or settings differ, it leaves both and its entries are written out, with an `INFO:` line saying which | a `model` unified from two runs: its `verified_using` entry written on it |
| B. The first record in merge order reaches it (`tie-break`), the other not | the base's default answers |
| C. A conflict record on the element's field, the two defaults as candidates, `no-rule` | a `conflict/2` on `verified_using` with no source |
| D. The check refuses a fragment record whose scope overlaps another's with different defaults or settings | the fragment's elements get no default |

Recommendation: A. It extends the write-out already built, keeps every
value with an entry a reader can trust, and treats disjoint scopes with
different settings (a merged SBOM) as two runs, not a conflict. C is
not taken: a default is no claim found in a source, and the values are
equal.

## Q5. The enrichment record

Blocks 8.3c.

Nearest rulings: none on the record. The measured page: `enrichment/1`
"has no asserter and no method; `before` has no place in a claim".
The step table puts it in step 8 "in the new form".

Facts: one producer, the card reader (`enrich/readme.py`); `before` is
always `null` (read: lines 286 and 346); the field's own entry already
names the card (measured: `license: Source: README.md | Method:
yaml_frontmatter | ...` on the same element); the record's Annotation
carries the enrichment run's `CreationInfo` and its `Tool`
(`pitloom.enrich.readme`), the only place that says which run filled a
field of an existing element (read: `creation_info.py:309`, its
docstring).

| Option | Example |
| --- | --- |
| A. Retire it: the field's claim says where the value came from | no Annotation; the dataset element keeps its own `CreationInfo` |
| B. `enrichment/2`: `change` (singular), each `{field, value}` plus the claim's facets (flat, as Q2 a); no `before`, no `role` | `{"field": "license", "value": "mit", "source": "README.md", "kind": "card", "asserter": "originator", "basis": "declared"}` |
| C. Keep `enrichment/1` until step 9 | |

Recommendation: B. It keeps the run's `CreationInfo` (N3), drops the
two keys the claim model has no place for, and reads as the field's
entry does.

## Q6. The keys of the artifact metadata record, and where its limits go

Blocks 8.3b.

Nearest rulings: names singular snake_case; proposed to the owner and
not ruled one by one (step 5, "Names are singular"): `value_type`,
`truncated_key`, `entry_limit`. Ruled (content-facts, question 7):
"The limits of the run are written once, in the run record".

Facts (read: `_provenance_artifact_metadata.py`): keys `format`,
`metadata`, `valueTypes`, `truncated`, `truncatedKeyCount`,
`truncatedKeys`, `maxMetadataBytes`, `maxEntries`; the last two are
limits of the run, repeated in each record that was cut.

| Option | Example |
| --- | --- |
| A. Rename all: `value_type`, `truncated`, `truncated_key_count`, `truncated_key`, `max_metadata_bytes`, `entry_limit` | `"truncated_key": ["tokenizer.ggml.tokens"]` |
| B. Rename the record's own keys; the two limits move to the run record's `setting` (names to give: `source_metadata_size`, `model_entry_limit`) | the record says what was cut; the run record says the limits |

Recommendation: B, by the ruling that limits are written once in the
run record. It needs the run-record files (8.3b "partly").

## Q7. The record in every format and at every detail level

Does not block; it fixes a test of 8.2.

Nearest rulings: conflict.md, item 1 ("a conflict is always recorded");
R-2s (the comment line holds what `minimal` keeps); nothing on a
conflict record in the comment form.

Facts (measured): today the record is an Annotation in all four
configurations tried, and no comment line names it.

Options: A. as today (an Annotation always); B. also a comment line;
C. none in the comment form. Recommendation: A.

## Q8. A clash of ID registry keys

Does not block.

Nearest: conflict.md, open point 3, reads `registry-key-ambiguous` as
an identifier, not a claim; not ruled.

Options: A. out of the conflict rules (stderr only, as today); B. a
record. Recommendation: A.

## Settled by a page (no question)

| Point | Ruling |
| --- | --- |
| No record for a field no element holds | step 4, Q8 (2026-12-08, confirmed 2026-12-09) |
| A package at several versions in a lock: a record on `locked_dependency`, `no-rule` | step 5, Q7 |
| A release's several file digests: no record | step 5, Q3 |
| A lock hash against the index's: not this step | step 5, Q4 (a roadmap item) |
| Agreement: `agrees` on the standing claim, not a record | the measured page, 2026-12-08; step 7, Q7 |
| A detection Pitloom made and passed over: `sbom-tool`, `detected`, `matched`, `passed-over` | conflict.md, "Candidate status" |
| A value that names no licence: `passed-over`, `not-comparable` | the same |
| The rule on the standing claim too | step 5, Q2 and Q3 (this plan's reading of both) |
| A measured value against a stated one: a record in this step | content-facts, question 8 |
| Grades: `compatible`, `incompatible`, Pitloom's closed test for a licence | G1, G2 |

## Not checked

- **No network.** Every online site: the Hub card against its licence
  files (a site only after PR 7.2), the PyPI and Hub routes' records.
- **Windows** and Linux: the runs were on macOS only; no record holds a
  path, the fixture projects proposed were not dry-run.
- **The environment**: the 18 dependency licence records come from the
  `.venv`'s installed distributions; another environment gives other
  counts. The repository's environment (`loom env`) was not run.
- **Models with `--enrich` over the corpus**: only one scratch card;
  the earlier page ran 27 models with `--enrich`.
- Which enrichment call site each scratch run reached; which assertion
  in each test file holds which key.
- Two different SBOMs with equal conflict records on an element a fold
  unifies (only a copy of one SBOM was merged).
- The 11 selections with no record other than `fragment-conflict`
  (read only, from conflict.md and the measured page).
- The `minimal` and comment-form behaviour of `enrichment/1`,
  `unification/1` and `artifact-metadata/2` (only `conflict/1` was run
  in four configurations).
- Whether the format-gap ledger has an entry for a rival value; the
  hostile case beyond one `License:` header; the size of a record with
  many candidates.
- No second session checked these numbers; each was run once.
