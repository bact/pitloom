---
Created: 2026-12-23
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 8 and 9, what is left: questions, ids, gates, stale pages

See also: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (the
status of every item and the slices, whose numbers this page uses),
[run-record-settings.md](run-record-settings.md) (slice 4),
[release-gates.md](../wiring-step-9/release-gates.md) (the gates in full),
[owner-questions.md](../../../implementation/combined-review-2026-12-09/owner-questions.md),
[open-rulings.md](../../../implementation/model-claims-replay/open-rulings.md).

Marks as on the first page. Every recommendation is **proposed**: the first
is the page's, and a second reader (2026-12-23) checked each question
against the ruling pages and gives its own under **Review**. **Taken, owner
to confirm** marks a default the work goes on with: each can be reversed
before the release at the cost named, as no name is frozen until the tag.

| # | Question | Recommended | Holds up | Work goes on? |
| --- | --- | --- | --- | --- |
| 1 | when `conflict/2` is written | A, in step 8 | 3b | **ruled A** |
| 2 | the settings recorded: names, values, the merge's record | A, as asked for | 4b, built | taken, names shown in the PR |
| 3 | the id of an entry a merge writes out | A | 13 | taken |
| 4 | a dataset's field name in `enrichment/2` | B | 5 | taken |
| 5 | `eligibility_rule` beside a `reason` | A, not both | 2 | taken |
| 6 | "not this model" in `conflict/2` | A, no record | 3c | taken |
| 7 | the pairs inside `agrees` | A, checked | 12b | taken |
| 8 | field names alike on the comment line | A, escape | 14 | taken |
| 9 | `fragment validate` on an old statement | A, nothing | 14 | taken |
| 10 | C6; Q15 c | A; A | none | as built |
| 11 | a base-model conflict in `conflict/2` | A, `coexisting` for a union | 3a, built; 3c | **ruled A** |
| 12 | `Rule: explicit-pin` on the entry (Q18) | A, written | 7a | taken |
| 13 | one licence record for one field | A | 10 (after 7.2, 7.3) | **ruled A** |
| 14 | 8.4 and 8.5: before the release? | 8.5 and the fragment site before; the rest after | 7b, 16 | taken |

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). Slice 14, "left" below, is built
> but for that and the markers.

## Questions for the owner

### 1. When is conflict/2 written? (holds up slice 3b)

Two pages disagree. Step 8 Q1 is ruled (2026-12-09, B): three pull requests
in step 8, by area. R-81 (open, `open-rulings/vocabulary-and-schema.md`) asks
it again, with the default "with step 9".

Example: `version` 2.0.0 in `setup.py`, 1.0.0 in `setup.cfg`. Today's record
does not say which one stood; the new one does.

- A. In step 8, as Q1 rules; R-81 closes.
- B. All at once in step 9: licences would wait for 7.3 anyway, and the id
  change, the ledger and the removal wait behind it.

**Recommended: A.** No release is cut in between, so nobody receives a mix.
**Ruled: A** (owner, 2026-12-24): in step 8, in three pull requests by area;
R-81 is closed. **Review: A.** Q1 is the owner's ruling and R-81
only a default nobody ruled. B would make one pull request of four areas and
some twenty sites. To reverse: 3b is held back; nothing built is lost.

### 2. The settings recorded: list, names, values (slice 4b)

From C7, ruled 2026-12-23: that they are recorded. Not ruled: the names.

Example: `"lock_file_use": "on"`, `"provenance_detail": "minimal"`,
`"network_access": "off"` (the last name is ruled).

a. **The list.**

- A. The table of [slice 4](run-record-settings.md#the-settings-to-add): 16
  settings, each in every run, with the left-out list there.
- B. Only the three the ruling names, the others later. A name added after
  the release keeps the version (Q5), so this breaks nothing.
- C. As A, but only settings that differ from their default.

**Recommended: A.** C hides a default that changes between two releases. B
leaves two SBOMs that differ by `--no-use-lockfile` with one run record.
**Review: A; taken**, the names shown to the owner in the pull request (a
name is cheap to change until the tag, frozen after).

b. **The word asked for, or what it resolved to.** Example: `detector =
"auto"` runs `magika` where it is installed, the file extension where not.
A: `auto`, as set; which one ran is on each file's claim. B: the detector
that ran. **Review: A; taken**: B makes the record depend on the machine,
and says twice what the claims say.

c. **The environment** (C7's example also names "no tool versions"):
which optional readers are installed, and their versions. A: not in this
record; SPDX has `Tool` elements for it, on the roadmap. B: a second map
in the run record. **Review: A; taken**: the ruling says settings; a
version list would change the record with every upgrade.

d. **The merge's own record.** It lists the limits' defaults though a merge
reads no file (ruled to stay: P2). Example: `loom merge` of two fragments
made at `full`; its own record would say `provenance_detail: minimal`. A:
the merge's record keeps the limits only; the shaping settings are in each
fragment's record. B: every setting, as P2 for the limits. **Review: A;
taken**: B states a detail level about a run that wrote no claim.

### 3. The id of an entry a merge writes out (slice 13)

From S1 of the step 9 [inventory](../wiring-step-9/inventory.md). Every record
becomes `Annotation-<kind>-<n>` (ruled). A `fields` record that a merge
writes for hashes has a third form, `VerifiedUsing-<16 hex>`
(`_run_record_write_out.py`), which no ruling covers.

- A. `Annotation-fields-<16 hex>`, as a moved run record becomes
  `Annotation-run-<16 hex>` (Q14).
- B. Keep `VerifiedUsing-<16 hex>`.

**Recommended: A.** Same rule as its nearest sibling. **Review: A; taken**
(one more line of the moved-ids report of slice 13).

### 4. The field name of a dataset in enrichment/2 (slice 5)

From step 8 Q7 ("Not ruled"). Example, measured: the card names the dataset
`squad`, and today's record has `"field": "datasets:squad"`.

- A. `datasets:squad`, as today: plural, with a mark no other field uses.
- B. `dataset.squad`, as `project_url.<label>` and `hyperparameter.<key>`.
- C. No entry on the model: the dataset's own element says it.

**Recommended: B.** Singular, and one style for a named part. **Review: B;
taken.** C loses the one place that says which run added the dataset.

### 5. A candidate with both `eligibility_rule` and `reason` (slice 2)

From step 8 Q13 (open there: "the owner was not asked"). Example: a licence
text shut out as `not-comparable` that also names no licence (`reason` says
so). Today's check refuses a candidate with a rule and a reason
(`core/claim/_check_conflict.py`, `rule-and-reason`).

- A. Not both: the first test that shut it out is the one written.
- B. Both allowed.

**Recommended: A.** No real input with both is known. **Review: A; taken**
and built ([as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)), the code
now `eligibility-rule-and-reason`.
Allowing both later refuses nothing that was valid; the reverse would.

### 6. "Not this model" in conflict/2 (slice 3c)

R-68, open, with the note "say so before the `conflict/2` form is published".
Example: a card says the base model is X; the Model Provenance Kit compares
the weights and answers `Not Matched`. Today: a `WARNING:` and the outcome
`inconclusive`; no conflict record.

- A. Keep: no record.
- B. Give a candidate a way to say "not this value".

**Recommended: A**, as that page does: `inconclusive` already records it, and
a failed match does not state another value. **Review: A; taken.** B is a new
key, so a new version of the record if it comes after the release: say now
if it is wanted.

### 7. Check the pairs inside `agrees` (slice 12b)

From P13 ([deferred.md](../wiring-step-9/deferred.md)). Measured: a claim with
asserter `ai-agent` and basis `measured` is refused (`basis-tool-only`); the
same pair in an `agrees` entry passes with no problem found.

- A. Apply the pair rules (R3, R4) to each entry, before the release.
- B. Leave it open on purpose.

**Recommended: A.** Small, and tightening after the release would refuse
statements already published. **Review: A; taken.**

### 8. Two field names that read alike on the comment line (slice 14)

Left by 9.2b ([Q13](../wiring-step-9/questions-12-to-18.md): "Found, not
ruled"). Run on #736: the field names `a;b` and `a\u003bb` (six characters
for the `;`) give the same comment line. The JSON record keeps them apart.

- A. Escape a backslash in a field name first, as in a value.
- B. Refuse a `;` in a field name.

**Recommended: A.** One rule for names and values; model files choose names.
**Review: A; taken**, before the comment prefix is frozen at
`Metadata provenance/1: `.

### 9. Does `loom fragment validate` say that a statement is old?

From gate RG-W5 and step 9 Q1 ("Not ruled"). A merge says nothing (ruled).
Example: a 0.25.2 fragment with `https://pitloom.dev/provenance/fields/1`.

- A. Nothing, as a merge; the user page says old statements are kept unread.
- B. One `INFO:` for each file.

**Recommended: A.** The fragment is valid SPDX, which is what the command
checks. **Review: A; taken.** B needs code that recognises an old form,
which Q1's first point rules out ("no code recognises or reads").

### 10. Two small ones, as built unless told otherwise

- **C6** (owner-questions.md): `format = "comment"` with `detail = "full"`
  leaves plain manifest claims (name, author) out of the comment line.
  A: keep, correct the configuration text. B: write them. **Recommended: A.**
  With slice 4 the run record at least says which form was asked for.
- **Q15 c** (step 8): `p-1.0.0.dist-info` whose `METADATA` says `UNKNOWN` is
  embedded as `p-1.0.0.spdx3.json`. A: keep. B: no version in the file name.
  **Recommended: A.**
- **No cap on a conflict record's lists** (noted with step 8 Q13: the
  parser reads any number of candidates, 200,000 in 3.4 s). A: no cap on
  what is written (a cap bounds reading, never reporting); a bound comes
  with the first reader of Pitloom's own. B: a cap now. **Recommended: A.**

**Review: A for each**, as built.

### 11. A base-model conflict in conflict/2 (slices 3a, 3c)

New, found by the review: on no plan row and no question page. Three
producers write a `conflict/1` of `base_model` or `base_model_relation`
(slice 3a found a fourth, a library caller's), all untyped then (read):

1. the model file against its card (`enrich/_readme_base_conflict.py`):
   **every** base model either names stays linked (the union); a card's
   empty list is a candidate with the value `""`;
2. two Hub tags that give one base model two relations
   (`extract/remote/_hub_base_models.py`): the first tag's relation is kept;
3. the card against a kit match (`assemble/spdx3/_ai_weight_match.py`): the
   card's value stands.

`conflict/2` has no status for case 1: `coexisting` is for the declared
licence slot only (`coexisting-wrong-slot`), and one slot takes one
`selected`.

- A. `coexisting` is allowed for a field that holds a list (`base_model`),
  with `no-rule`; case 2 is `selected` and `passed-over` with `source-order`
  (the tag order); case 3 `selected` and `passed-over` with `basis-order`
  (declared over detected); the empty list is a candidate with
  `value_type` saying so, not `""`.
- B. Case 1 writes no record (the `WARNING:` and both links say it); cases
  2 and 3 as in A.
- C. As A, but with a new status word for "both stand" outside licences.

**Review: A.** One word for "several stand, no rule chose", and the check
is loosened, which refuses nothing valid. No `conflict/1` writer may
remain at slice 14.

**Ruled: A** (owner, 2026-12-24): `coexisting` is allowed for a field that
holds a list (`base_model`), and the union is typed in slice 3a too: both
`coexisting`, `rule: {"base_model": "no-rule"}`. Built, derived, not
written ([as built](../wiring-step-8/base-model-conflicts-as-built.md), with what the
ruling left to choose).

### 12. The element's entry in the Q18 case (slice 7a)

Left by the build of Q18 B. Example (Q18's, measured there):
`dependencies = ["idna==3.6", "idna[x]>=4"]`, the lock at `3.6`. The record
selects the pin (the lock agrees), the range is `passed-over`, rule
`explicit-pin`; the element's `version` entry is the pin's claim with no
`Rule` (ruled, step 5 Q2 A: the pin conflicts with nothing). Step 8's proof asks that "the `Rule` of
the element's entry equals the record's `rule` for that slot".

- A. The entry gains `Rule: explicit-pin` in 8.2b.
- B. The entry stays; the proof excepts this case.

**Review: A; taken, owner to confirm**: one sentence then holds for every
record, and a reader of the entry alone learns that something was passed
over. Output-changing, so in 7a, not in slice 1.

### 13. One licence record for one field (before slice 10)

Left by the build of Q14 B. Example: `setup.py` says MIT, `setup.cfg`
says GPL-2.0-only, the `LICENSE` file is Apache-2.0. The project-metadata
record (slice 1) has MIT `selected` in `license_declared` and GPL
`passed-over`, `source-order`; step 7's licence record of the same field has
MIT and Apache-2.0 `coexisting` (ruled 2026-11-16: a manifest and a file
that differ both stand). Two records of one element and field, and MIT with
two statuses.

- A. One record, step 7's: MIT and Apache-2.0 `coexisting`, GPL
  `passed-over`, `rule: {"license_declared": "source-order"}` saying why
  GPL went; `selected` in the declared slot only when one licence stands.
- B. Two records, as held now.

**Review: A.** The sweep and a reader key a record by element, kind and
field; B gives them two answers.

**Ruled: A** (owner, 2026-12-24): one record for one field, here MIT and
Apache-2.0 `coexisting`, GPL-2.0-only `passed-over`, by `source-order`. It
settles the design of slice 10, which still waits for 7.2 and 7.3; nothing
is built of it.

### 14. What of 8.4 and 8.5 must be in 0.26.0?

Gate RG-E1 allows "8.4 and 8.5 or their deferral ruled". 8.4 adds records
at about seven sites in other areas' files; 8.5 changes what a merge does
with an element two run records reach.

- A. 8.5 and 8.4's `fragment-conflict` site before the release; the other
  sites of 8.4 after it (a record more is an addition: no name changes).
- B. All of both before. C. Both after.

**Review: A; taken.** Slice 4b makes run records differ more often, so 8.5
is the rule a merged 0.26.0 SBOM needs; the tie sites keep today's value
either way (ruled: Q5 A).

**No answer needed:** R-79 (its default, step 9, is slice 12b); D7 of
owner-questions.md (step 9 Q1 already rules: carried as text, nothing said);
schemas for `enrichment` and `artifact-metadata` (Q4 rules one per marker:
each comes with its record, slices 5 and 6a); a group's version spelling
(slice 7a: each candidate as its source wrote it, by step 8 Q3).
**Open elsewhere, not repeated:** B7 and the other vocabulary items of
owner-questions.md; they belong before slice 15's final run, as names freeze
with the release.

## Step 9: inventory, deferred and gate ids

The state of each id of step 9's [inventory](../wiring-step-9/inventory.md),
[deferred.md](../wiring-step-9/deferred.md) and the cross-PR sweep; paths under
`src/pitloom/`.

| Ids | State |
| --- | --- |
| L1 to L8, V1 to V6, C1, C2, C4 to C6, K1, K2, K4 | left, slice 14. Readers of the old form added since the plan: `_fragments_flip_project.py`, `_provenance_agrees.py`, `core/legacy_licence_entry.py`, `_fragments_outcomes.py` |
| K3 `GENERATED_METHODS`; C3's claim branch | done (`core/claim/technique_names.py:61`); C3's old branch left |
| U1 | not taken by 7.1; built in 9.1 ([as built](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)) |
| N5 (the skill's marker lines) | left, 9.2a |
| M1 to M4, M6 to M8 | left (9.4c, 9.5a, 9.0c); M5 stays |
| X1 to X3 | done, #712 |
| X4; X5; X6 | left: 9.4b; 9.6 (free text, described: Q15 A); 9.2d |
| T1, T2, T3, T5 to T8 | left with their areas (T1 `messages/_file_unreadable.py:104`, T2 `_loom_sdk.py:38`, T3 `_license_expression.py:139`) |
| T4 `download-timeout` | left: 16 files of `src` name it |
| S1; S6 | open, question 3; for the release notes |
| S2, S4 | left. S4 (a comment that holds only source outcomes may gain an Annotation): the code is as read then (`_run_record_write_out.py:107-112`), still not run |
| S3, S5 | S3 done: both stale texts are gone (`grep`). S5: **superseded**, `deps_license.py` is at its 556-line baseline again |
| S7, S8 | done, #736 |
| D1 to D12, D15 | as the items above; D11, D12 need no work |
| D13; D16 | done, #736; #712 |
| D14, D17, D18 | left: 9.4b, 9.4c, 9.2d |
| A1 to A4 | after the release (ruled) |
| G1, G3 to G8 | left: 9.4a, 9.3a, 9.2a, 9.5a, 9.5a, 9.2d, 9.6; G2 superseded by step 9 Q1 |
| P1, P4, P9 | left, 9.5b; P2, P3, P10 need no code; P11, P12 are docs (RG-D2) |
| P5 to P8 | bite with the second default; only `verified_using` exists today, so for step 5's builder |
| P13 | done, question 7 (pick A), slice 12b part A |

## Release gates left

Met: RG-C4b (#712), RG-C6 (#736, but question 8), RG-S4 so far as each pull
request showed it. Every other gate is open; all are checked at the commit
to be tagged.

| Gate | Left before it can be checked | Slice |
| --- | --- | --- |
| RG-E1 | rest of 5.2, 6.3, 7.2, 7.3, 8.2a to c, base models (3c), 8.3b, 8.3c, 8.4, 8.5 (question 14) | 3b to 7, 10 |
| RG-E2, RG-E3 | no writer of an old entry; no `legacy`, no old line | 9, 11 |
| RG-C1 to C3, C5 | the removal | 14 |
| RG-C4 | needs a fragment made by 0.25.2 | 8, 14 |
| RG-C7 | the reason class | 12b |
| RG-N1, N2, N5 | ledger final run, sign-off; open points: [the list](../wiring-step-9/deferred.md#what-is-open-read-against-the-code-2026-12-25) (N3, N4 met) | 15 |
| RG-N6 | in the brief of the pull request that adds a second default | rest of 5.2 |
| RG-S2 | built (S1 too); `jsonschema` a test dependency, ruled 2026-12-25 | 16 |
| RG-S3 | an unknown setting (4a) or word (12b) skipped with one `INFO:`; the setting is built, the word not | 4a, 12b |
| RG-S5, S6 | markers at 1; none equal to a released form | 14 |
| RG-D1 to D9, K1 to K5 | whole reads of docs and skills | 16 |
| RG-W1 to W7, W3b | sweeps against `v0.25.2` | 13, 14, 16 |
| RG-R1 to R8 | per pull request; the mutation pass and full runs last | 16 |
| RG-V1 to V5 | `since` lines, CHANGELOG, version, roadmap, moved pages | 16 |

Proposed new gates: every configuration field and flag is in the run record
or on the left-out list (the drift guard of slice 4b); no writer of
`conflict/1` is left (four today, base models the fourth).

## Pages out of date

Corrected in place, status lines only: the step 8 and 9 lines of
[roadmap.md](../../roadmap.md); C7, B4 and the Q14 to Q18 line of
owner-questions.md; the status of [conflicts.md](../wiring-step-8/conflicts.md),
[final-switch.md](../wiring-step-9/final-switch.md),
[pull-requests.md of step 9](../wiring-step-9/pull-requests.md),
Q19 in [questions-12-to-18.md](../wiring-step-9/questions-12-to-18.md) and two
rows of [summary.md](../summary.md). Left for the slice that touches the area:

| Page | What it gets wrong |
| --- | --- |
| [step 8 inventory.md](../wiring-step-8/inventory.md) | three writers of `conflict/1`: there are four (`_ai_weight_match.py`, with [four producers](../wiring-step-8/base-model-conflicts-as-built.md)); line numbers; `_license_claims.py:411` is now `_license_claims_conflict.py:273`; a candidate's role comes from its claim since #775 |
| [step 8 pull-requests.md](../wiring-step-8/pull-requests.md) | the "needs" of 8.3b, 8.3c, 8.5 are merged; its Q8 check is answered (slice 6); no row for base models |
| [conflict.md](../conflict.md) | "None of them writes a conflict record today" still holds; the paths and the several-versions row predate the held record of #731; "a lossless handling ... not built" (built, #736) |
| [step 9 inventory.md](../wiring-step-9/inventory.md) | line numbers; four newer readers of the old form; K3, S3, S7, S8 done, S5 superseded, N4 has no writer |
| [deferred.md](../wiring-step-9/deferred.md) | D13 reads as not built (#736); D16 done |
| [release-gates.md](../wiring-step-9/release-gates.md) | RG-V1 "six catalogue lines": 55 lines under `messages/` name 0.26.0 now; RG-C4b and C6 met |
| [open-rulings, R-81](../../../implementation/model-claims-replay/open-rulings/vocabulary-and-schema.md) | corrected: ruled as step 8 Q1 (owner, 2026-12-24) |
| `docs/metadata-provenance-run-record.md` | "It records what was in force in the run": not yet for output-shaping settings (slice 4b) |
| [step 8 questions](../wiring-step-8/questions-7-to-12.md) and [pull-requests.md](../wiring-step-8/pull-requests.md) | "Ruled, not built" for Q14 and Q18: built on the branch `conflict-record-rulings`, which corrects them |

## Not verified

- No model reader library is in the environment used, so ONNX, GGUF and
  Safetensors metadata was not read: the artifact-metadata sample is a
  `.pt2`. No wheel, environment, hook, Hub or Git run; the
  "same record in every surface" statement rests on reading
  `PitloomConfig.run_settings`.
- 8.5's "before" and S4 are read, not run. "After" examples marked by hand
  have no code behind them.
- Slice 1 is described from a read of its branch before its merge; slice 2
  is not started.
- `v0.25.2` is not in this clone: nothing was compared with the release.
- RG-S4 was not run. #812 merged while this page was written; it changes
  the kit's pages only (`git show --stat`).
- Tests were not run and not read assertion by assertion.
- The review of 2026-12-23 read code and pages only: it ran no `loom`
  command, so every **measured** mark is the first author's. Checked by
  reading, and found as stated: the four `conflict/1` writers, the markers
  of the other three records, `RunReach.fold`, the settings recorded, the
  schema `enum`s and the closed `setting` map, `reason_class()` with no
  writer, the id seed, the ten `Annotation` id sites, the counts for
  `legacy` (104 files) and `download-timeout` (16), `deps_license.py` at
  556 lines. Not checked: the line numbers of 9.2a's labels, the 543
  references of the remainder report, slices 9 and 11 to 16 beyond their
  plan rows.
