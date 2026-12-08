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
run are written once, in the run record". Ruled (owner, 2026-12-08,
flip-rulings.md, the unnumbered ruling on settings): a setting is
named for what is limited, `<what>_<dimension>`, with its value and
unit, snake_case by O-14. Ruled for step 3
([wiring-step-3/limits.md](../wiring-step-3/limits.md), the list of
names): the fixed reader limits are the settings `reader_field_limit`
and `reader_model_limit`, value `fixed`; the exact limit goes in the
`Note` of the claim or outcome, only when it is reached.

Facts (read: `_provenance_artifact_metadata.py`): keys `format`,
`metadata`, `valueTypes`, `truncated`, `truncatedKeyCount`,
`truncatedKeys`, `maxMetadataBytes`, `maxEntries`. `maxEntries` is
`MAX_MODEL_ENTRIES` (1000), limit F1 of step 3's limits page.
`maxMetadataBytes` is the value of `--max-source-metadata-bytes`.

| Option | Example |
| --- | --- |
| A. Rename all in place: `value_type`, `truncated`, `truncated_key_count`, `truncated_key`, `max_metadata_bytes`, `entry_limit` | `"truncated_key": ["tokenizer.ggml.tokens"], "entry_limit": 1000` |
| B. Rename the record's own keys (`value_type`, `truncated`, `truncated_key_count`, `truncated_key`); `maxEntries` goes: the run record's `reader_field_limit` holds `fixed`, and the number 1000 goes in F1's `Note` when the limit is reached; `maxMetadataBytes` goes to a run-record setting `<what>_<dimension>` (proposed: `source_metadata_size`, value with unit) | the record says what was cut; the run record says the limits |

Example, a GGUF file cut at the metadata budget. Before:
`{"kind": "artifact-metadata", "truncated": true, "truncatedKeyCount": 1,
"truncatedKeys": ["tokenizer.ggml.tokens"], "maxMetadataBytes": 65536, ...}`.
After B: `{"kind": "artifact-metadata", "truncated": true,
"truncated_key_count": 1, "truncated_key": ["tokenizer.ggml.tokens"], ...}`
and in the run record `"setting": {"source_metadata_size": "65536 B", ...}`
(the numbers are drawn, not run).

Recommendation: B, by the ruling that limits are written once. 8.3b
then waits for PR 3.4 (it writes `reader_field_limit`).

## Q9. A conflict record across a merge

Blocks the merge cases of 8.2 and `fragment-conflict` in 8.4. The
subject (the survivor) and the id (the fragment's own) are decided in
conflicts.md, "Merge and re-merge"; the id form is Q4.

Nearest: flip-rulings.md, the markers: no backward compatibility for
the markers (not for the statements); flip.md, the table of PR 2.3a
("unification, conflict, enrichment statements: nothing reads them;
kept"); O-18 (a record belongs to its run). PR 694 still reads a
`fields/1` statement at a merge and writes it out as `fields/2`
(`_run_record_write_out.py:92`, `_fragments_flip.py`, read).

Facts (measured): a fragment's record follows its element; two copies
of one SBOM give it once (equal ids unify); the merge's own selection
(`fragment-conflict`) writes a `WARNING:` and no record.

**a. A fragment's `conflict/1`.** What an old record lets one rebuild
(read): `field`, each candidate's `value`, `ref`, and its facets only
as far as the legacy mapping parses its old `source` string; not which
candidate stood, the rule, the slot or a grade.

| Option | Example |
| --- | --- |
| A. Passes the merge unchanged | a merged SBOM may hold a `conflict/1` and a `conflict/2` on one field |
| B. Rewritten to `conflict/2` as `fields/1` is to `fields/2` | candidates with facets from the legacy mapping, no `status` (unknown), no `rule` |
| C. Dropped, with a coded `WARNING:` | the old record is lost from the merged SBOM |

Recommendation: A. B would write a `conflict/2` that cannot say what
the step is for (who won, by which rule), and C loses a recorded
conflict; no release has written `conflict/1` at the new marker, so
the case is a fragment of `main` between steps.

**b. A record the merge makes from two runs.** Options: each candidate
names its fragment file in `container`; a key `fragment`; nothing.
Recommendation: `container`, as for any file a claim was read from.
Example (scratch merge of three sdist SBOMs; drawn by hand):

```json
{"schema": ".../conflict/2", "kind": "conflict", "field": "name",
 "candidate": [{"status": "selected", "slot": "name", "value": "cachetools-7.1.8/setup.cfg", "container": "b.json"},
               {"status": "passed-over", "value": "numpydoc-1.10.0/setup.cfg", "container": "c.json"}],
 "rule": {"name": "tie-break"}}
```

(The other facets of each candidate are those of the fragment's own
claim, not drawn.)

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

Facts (read): the skill reads no conflict record. Its step e
(`skills/sbom-enrich/SKILL.md`, about lines 276-278), non-interactive,
keeps the base value and records the candidate in the provenance
comment; its step 6 (about line 185) and step 6 of
`references/provenance-roles.md` override a deterministic value only
with `Overrides: <value> | Reason: <why>` in the entry's provenance
comment.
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
