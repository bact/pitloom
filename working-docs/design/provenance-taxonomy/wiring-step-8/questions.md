---
Created: 2026-12-09
Last-Modified: 2026-12-29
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
[flip.md](../wiring-step-2/flip.md) ("Open for the owner"),
[questions-7-to-12.md](questions-7-to-12.md) (Q7 to Q12, split off for
the size limit).

Status (2026-12-09): twelve questions are ruled; one more,
[step 8 Q13](questions-7-to-12.md#step-8-q13-what-a-candidate-holds-of-its-claim-ruled),
was opened 2026-12-09 by PR 714 and is ruled (b, then A, 2026-12-09;
ruled, not built). The twelve are ruled (owner,
2026-12-09): Q1 to Q6 here, Q7 to Q12 in
[questions-7-to-12.md](questions-7-to-12.md). Each ruling is under its
question, with the options not chosen; what this session reads into a
ruling is marked "proposed" or "not ruled". The owner said with the
answers that there is no backward compatibility to keep. The pull
request that records the answers changes no code: where the code
still differs the ruling says "ruled, not built".

Searched before each question was listed (by
`grep` on the words of the question, then reading the sections found):
`README.md`, `conflict.md`, `conflict-mappings.md`, `value-strength.md`,
`source.md`, `basis.md`, `reason.md`, `change.md`, `asserter.md`,
`default-lookup.md`, `resweep-rulings.md`, `renames-and-migration.md`,
the two measured pages and the folders `wiring-step-2/` to
`wiring-step-7/`. Blocking ones first; each names the PR it held up.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). What follows about `conflict/1` is
> history.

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

**Ruled (owner, 2026-12-09): B.** Three pull requests by area: 8.2a
project metadata (after 4.2), 8.2b dependencies (after 5.2), 8.2c
licences (after 7.3). Not chosen: A, C.

## Q2. The words of the record

Blocks 8.0a's constants (renaming later is cheap) and 8.2.

Nearest rulings: names singular snake_case (step 5, "Names are
singular": `candidate` named); G1 (`grades`, entries `pair`, `grade`);
conflict.md, "Candidate status": the no-conclusion values, "No written
key is fixed yet"; step 7, Q7: an `agrees` entry uses "the key names of
a claim record ..., not `label`: one source shape everywhere";
conflict.md, "Record shape" (a sketch with a nested `source`, from
before Q7); O-15: a name in `default` is Pitloom's field name, "never a
property name of one SBOM format".

| Point | Options | Recommendation |
| --- | --- | --- |
| a. A candidate's facets | flat, with the key names of a claim record, as Q7 rules for `agrees` ("one source shape everywhere"); the nested `source` of the sketch | nearly settled by Q7: confirm flat |
| b. The rule per slot | A. a map `"rule": {"hasConcludedLicense": "statements-agree"}`; B. a list of pairs | A: one rule per slot, keys sorted by RFC 8785 |
| c. The pairs graded | `"grade": [{"pair": [0, 1], "grade": "compatible"}]` (the outer key singular, the inner kept); or the inner `value` | keep the inner `grade` (G1's words) |
| d. Why nothing is concluded | `no_conclusion`; or `reason` at the record's level (a candidate has its own `reason`) | `no_conclusion` (as the typed record) |
| e. A dependency's version | the field `version` (what the element holds); or `dependency_version` as today | see below |
| f. A candidate passed over | `"slot": null`; or no `slot` key | no key (a claim leaves out what it does not say) |
| g. A slot that is a property | the SPDX property name (`software_packageVersion`); or Pitloom's field name (`version`) | see below |

On e: today's C3 record sets a declared range (`>=4`) beside a locked
version (`3.6`) (measured). The range is a value of another field,
`declared_constraint`, which no element holds; by README.md, "Keys"
(ruled: no entry and no conflict record for a field no element holds)
it gets no record of its own. A record on `version` with the range as
a candidate mixes claims of two fields; step 5's Q2 already took a
range the lock breaks as a candidate passed over (`Rule: explicit-pin`,
accepted by the owner). Options: A. `version`, the range a candidate
with `value_type: specifier`; B. keep `dependency_version` as a field
of the record only; C. a record only for a pin against the lock, none
for a range. Recommendation: A, as step 5's Q2 reads it; `value_type`
says the candidate is no version.

On g: conflict.md defines a slot as "one native place of the format",
and the licence slots are SPDX relationship names; O-15 keeps SPDX
names out of the keys of `default`. Options: A. the SPDX name for
every slot; B. Pitloom's field name for a property slot, the
relationship name for a licence. Recommendation: A, by conflict.md's
definition (O-15 binds `default`, not a slot).

Example, C3 (scratch: pin `six==1.15.0`, lock `1.16.0`). Before:

```json
{"schema": ".../conflict/1", "kind": "conflict", "field": "dependency_version",
 "candidates": [{"role": "declared", "value": "1.15.0", "source": "Source: pyproject.toml | Field: project.dependencies"},
                {"role": "declared", "value": "1.16.0", "source": "Source: pylock.toml | Method: resolved_lockfile"}]}
```

After, with every recommendation (facets drawn by hand; step 5's):

```json
{"schema": ".../conflict/2", "kind": "conflict", "field": "version",
 "candidate": [{"status": "selected", "slot": "software_packageVersion", "value": "1.15.0",
                "source": "pyproject.toml", "kind": "manifest", "location": "project.dependencies[0]",
                "asserter": "originator", "basis": "declared", "method": "parsed"},
               {"status": "passed-over", "value": "1.16.0", "source": "pylock.toml",
                "kind": "lock-file", "asserter": "originator", "basis": "declared"}],
 "rule": {"software_packageVersion": "explicit-pin"}}
```

**Ruled (owner, 2026-12-09)**, point by point:

- **a.** A candidate's facets are flat, with the key names of a claim
  record. Not chosen: the nested `source`.
- **b.** A: `rule` is a map from slot to rule. Not chosen: a list of
  pairs.
- **c.** `grade` is the list key (G1's `grades`, made singular by the
  singular-names ruling); an entry keeps `pair` and `grade`. Not
  chosen: the inner `value`.
- **d.** `no_conclusion`. Not chosen: `reason` at the record's level.
- **e.** A: the field is `version`, not `dependency_version`; a range
  candidate carries `value_type: specifier` (the key in snake_case).
  Not chosen: B, C.
- **f.** A candidate passed over has no `slot` key (absent, not
  `null`).
- **g.** D, an option the owner asked for beyond this page's A and B:
  a slot word is Pitloom's own, format-neutral name, never a property
  or relationship name of SPDX. For a field with one slot the slot
  word is the field name (`version`); a licence has `declared_license`
  and `concluded_license`. The mapping to a format (SPDX
  `hasDeclaredLicense`, `hasConcludedLicense`,
  `software_packageVersion`) belongs to the mapping pages. The reason
  given is that of O-15: records outlive one format. Not chosen: A, B.

So the example above, as ruled, reads `"slot": "version"` and
`"rule": {"version": "explicit-pin"}`, and the lock's candidate is as
drawn (no `slot` key); a licence record reads
`"slot": "declared_license"` and
`"rule": {"concluded_license": "statements-agree"}`.

Replaced since (owner, 2026-12-24,
[name-ledger](../name-ledger/README.md)): the slot words are
`license_declared` and `license_concluded`, and the constants
`LICENSE_DECLARED_SLOT` and `LICENSE_CONCLUDED_SLOT`. The text around this
paragraph keeps the words of 2026-12-09.

Built since (2026-12-09, [pull-requests.md](pull-requests.md), row
8.0a): the slot constants `DECLARED_LICENSE_SLOT` and
`CONCLUDED_LICENSE_SLOT` hold `declared_license` and
`concluded_license`; the docstring of `Candidate` says key
`value_type`; the typed record prints and parses with the ruled words.
Ruled, not built (read on `main` at 2ddbabf4): the writers still write
`candidates` and `dependency_version` ([inventory.md](inventory.md)).

### The naming convention, restated

Restated by the owner the same day (2026-12-09), for every record:

- a key name is snake_case and singular;
- a vocabulary value is kebab-case;
- a word that names a field, a slot or a setting keeps its key
  spelling also where it is written as a value
  (`"field": "verified_using"`, `"slot": "declared_license"`), because
  it is a key elsewhere (the `field`, `rule` and `setting` maps).

The first two are the rulings of [README.md](../README.md) (rule 3)
and of step 5 ("Names are singular"); the third is new here.

## Q3. What a candidate's value keeps: a `|`

Blocks 8.0a's printer.

Nearest rulings: conflict.md, "Candidate status": a value that names no
licence is "kept only in the conflict record, as written"; AGENTS.md:
caps bound reading, never reporting. No page rules the `|`.

Facts (read and probed on c0b35115): `claim_record` passes every value
through `sanitize_provenance_text`, `Value` included
(`core/claim/_string.py:289`): `MIT | Apache` gives `MIT / Apache`, a
tuple location `a|b` gives `a/b`; a line break and the length are kept.
The `fields/2` claims of PR 694 are written so. The plan holds a
selected candidate equal to its standing claim (conflicts.md) and the
8.2 sweep checks that. Today's `conflict/1` writes the value raw
(measured: numpydoc's whole BSD text, about 1.5 KB).

| Option | Example (a rival value `MIT \| Apache`) |
| --- | --- |
| A. Candidates sanitised exactly as claims are: one printer, a selected candidate equals its claim; a rival licence text loses its `\|` | `"value": "MIT / Apache"` |
| B. Candidates keep the value as read; the check compares after sanitising | `"value": "MIT \| Apache"` in the record, `MIT / Apache` in the claim: two forms of one value in one SBOM |
| C. The claim record keeps `\|` too | a change to what PR 694 built: an output change of every area |

Example, a `PKG-INFO` `License: MIT | Apache` against `license = "MIT"`
(site C2-installed; drawn by hand). Before (`conflict/1`, written raw):
`{"role": "declared", "value": "MIT | Apache", "source": "Source: ... | File: PKG-INFO"}`.
After A: `{"status": "passed-over", "value": "MIT / Apache",
"source": "PKG-INFO", "kind": "core-metadata", ...}`; after B the
same with `"value": "MIT | Apache"`.

Recommendation: A. One form of a value in one SBOM and one printer; the
loss is one character in a rival text, and the guard is the claim
model's current rule. C is the fix if `|` matters, but it changes every
area's form, not this step's. None is ruled.

**Ruled (owner, 2026-12-09): A.** A candidate is sanitised exactly as
a claim is (`|` becomes `/`), and the page says it as a loss: a rival
value does not keep its `|`. Not chosen: B, C. Open for step 9, the
design not ruled: a lossless handling of `|` (raw in the JSON form, an
escape in the one-line form).

Ruled since (owner, 2026-12-09, step 9 Q13): the lossless handling is
ruled, not built: the JSON record keeps the value as read and the
one-line form writes the pipe as `\u007c`
([step 9, questions-12-to-18.md](../wiring-step-9/questions-12-to-18.md)).
Once built (PR 9.2b) it ends the loss ruled here; this Q3 stays as
ruled until then.

## Q4. The id of a conflict record

Blocks 8.2 (the id check) and 8.4.

Nearest rulings: none on ids of records. Content-facts, "What changes in
the output": the `Annotation-n` counters must not move ("a new
annotation on an element that had none renumbers those after it").
AGENTS.md: ids deterministic. Hazard 1 of renames-and-migration.md: ids
change once, in the no-release window.

Facts (read on c0b35115): ids come from one counter per prefix and
document (`core/models.py:226`); a project's conflict records are
minted after the main package's `fields` Annotation
(`assemble/spdx3/document.py:255`) and before the later Annotations
(files, dependencies, the acquisition record at `:403`); the merge
mints `Annotation-unification-<n>`, and a fragment's record keeps its
own id (decided in conflicts.md, "Merge and re-merge"). Annotation ids
are not in the ID registry (no `Annotation` in
`src/pitloom/id_registry/`; it keys files, models and packages), so a
move breaks no pinned id, only a comparison of two SBOMs by id. In the
corpus 17 of 79 SBOMs hold a conflict record (measured).

| Option | Example |
| --- | --- |
| A. Every conflict record, today's and new, as `Annotation-conflict-<n>` from 8.2 | in each of those 17 SBOMs, today's records and every `Annotation-n` minted after them move once, in 8.2; afterwards no new record moves another |
| B. Today's keep `Annotation-n`, new ones (8.4) `Annotation-conflict-<n>` | no move in 8.2; two id forms for one kind in one SBOM |
| C. All `Annotation-n`, as today | no move in 8.2; each record 8.4 adds where none was moves every later `Annotation-n` of that SBOM, once per site PR |

Before and after, `projects/installed-metadata-conflict` with
`format = "both"` (measured before: `Annotation-1` the `fields`
statement, `Annotation-2` and `-3` the two records). After A:
`Annotation-1` the `fields` statement, `Annotation-conflict-1` and
`-2` the records; an SBOM with dependencies also moves each later
`Annotation-n` down by its number of records.

Recommendation: A: one form per kind, one move, inside the window
where ids change once anyway, in the PR that changes the record.

**Ruled (owner, 2026-12-09): E**, an answer beyond the options above:
**every** record kind gets the id `Annotation-<kind>-<n>`, one counter
per kind, the kind word being the record's `kind`.

| `kind` | Id as ruled | Today (read) | Moves in |
| --- | --- | --- | --- |
| `conflict` | `Annotation-conflict-<n>` | `Annotation-<n>` | 8.2 (a, b, c: each its own records) |
| `unification` | `Annotation-unification-<n>` | already so | - |
| `fields` | `Annotation-fields-<n>` | `Annotation-<n>` | one step 9 PR |
| `run` | `Annotation-run-<n>` | `RunRecord-<n>` | the same PR |
| `enrichment` | `Annotation-enrichment-<n>` | `Annotation-<n>` | the same PR |
| `artifact-metadata` | `Annotation-artifact-metadata-<n>` | `Annotation-<n>` | the same PR |

Not picked: content-derived ids; B and C (A is the conflict row of E).
In the example above, 8.2 gives `Annotation-1` and
`Annotation-conflict-1`, `-2`; the step 9 PR makes the first
`Annotation-fields-1`.

Not ruled, found while recording the answer: a fragment's run record
that a merge moves onto the merged document has an id of the form
`RunRecord-<16 hex of the SHA-256 of its statement>` in that document
(built, PR 2.3b; [flip-rulings.md](../wiring-step-2/flip-rulings.md),
"RR-3, as built"), which is content-derived. E names `RunRecord-<n>`
only; what the moved record's id becomes is a point for the step 9 PR.

Ruled since (owner, 2026-12-09, step 9 Q14 c): the moved record keeps a
content-derived id under the new prefix, `Annotation-run-<16 hex>`, the
one exception to "one counter per kind" (merge order must not change
ids); a fresh run writes `Annotation-run-1`. This closes the point
above ([step 9, questions-12-to-18.md](../wiring-step-9/questions-12-to-18.md)).
Not built.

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

**Ruled (owner, 2026-12-09): A.** The seven sites keep the value
written today. The record: the winner `selected`, the others
`passed-over`, `rule: tie-break`; ONNX's repeated key and configured
fragments `rule: source-order`. C (a sweep per site) only for a site
the owner names later. Not chosen: B, D. This session's reading, not
ruled anew: the two rows that write no value today
(`lock-entry-conflict`, ruled `no-rule` with a record in step 5, Q7;
`dist-info-ambiguous`) keep that too, so they stay `no-rule`; and the
rows conflict.md reads as `source-order` in part (the base over a
fragment, `.dist-info` before `.egg-info`) keep that part.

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

**Ruled (owner, 2026-12-09): A.** An element lies in at most one
run-record scope; in two scopes that differ it leaves both, and its
entries are written out on the element, with an `INFO:` line. Not
chosen: B, C, D. Built:
[one-run-record-scope-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/one-run-record-scope-as-built.md).

Q7 to Q12: [questions-7-to-12.md](questions-7-to-12.md).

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
- The 12 selections with no record other than `fragment-conflict` (the
  17 of conflict.md's rules table were counted from the page, not run).
- `minimal` and the comment form for the other three kinds.
- The format-gap ledger for a rival value; the hostile case beyond one
  `License:` header; a record with many candidates.
- No second session checked these numbers; each was run once.
