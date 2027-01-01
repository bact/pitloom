---
Created: 2026-12-09
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: questions 7 to 13 for the owner

The file keeps its name, `questions-7-to-12.md`, though it holds
question 13 since 2026-12-09 (other pages link to it). Questions 14
to 16 are in [questions-14-to-16.md](questions-14-to-16.md), 17 and 18
in [questions-17-to-18.md](questions-17-to-18.md).

See also: [questions.md](questions.md) (questions 1 to 6, the naming
convention, how each question was searched for first, what a page
settled and what was not checked), [conflicts.md](conflicts.md) (the
plan), [pull-requests.md](pull-requests.md),
[inventory.md](inventory.md).

Status (2026-12-09): Q7 to Q12 are ruled (owner, 2026-12-09); step 8
Q13, opened by PR 714 while the typed record was built, is ruled
(owner, 2026-12-09: b, then A;
[built 2026-12-23](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md), held, not written;
it is not step 9's Q13, the lossless handling of `|`); the
second half of Q9 a was superseded later the same day. Step 8 Q14 to
Q16 come from PR 725 and its review (now in
[questions-14-to-16.md](questions-14-to-16.md)): Q15 is ruled (owner, 2026-12-09:
C, then "A" on its points a and b) and built; Q14 and Q16 are ruled
(owner, 2026-12-21: B; the existing rules); Q16 is built by #795,
Q14 is not. Each
ruling is under its question; what this session reads into a ruling is
marked "proposed" or "not ruled". The pull request that records the
answers changes no code.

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

**Ruled (owner, 2026-12-09): B, changed.** `enrichment/2` has the
shape of a `fields` statement:

```text
{"kind": "enrichment", "field": {<field name>: {claim record}}}
```

that is `field`, a map from each field name to its claim record. No
`before`, no `role`, and no `change` list (the reason given with the
pick, which the owner accepted, not the owner's own words: the word
`change` is already a claim key with another meaning). Not chosen: A,
C, and B's `change` list. Drawn by this session from the ruling, not run, with
the facets of the option's example:

```json
{"schema": ".../enrichment/2", "kind": "enrichment",
 "field": {"license": {"value": "mit", "source": "README.md", "kind": "card",
                       "asserter": "originator", "basis": "declared"}}}
```

Not ruled: the field name of a dataset the card names (today
`datasets:<name>`, [inventory.md](inventory.md), E2).

Ruled with it, for the skills: every pull request that changes a
record's shape carries a `grep` of `skills/` and a fresh full read of
`skills/sbom-enrich/SKILL.md` and its references, in the same pull
request. Measured 2026-12-09: no skill quotes a key of `enrichment/1`;
10 skill files mention enrichment.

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

**Ruled (owner, 2026-12-09): B.** The record keeps its own keys, in
snake_case singular: `value_type`, `truncated`, `truncated_key_count`,
`truncated_key`. `maxEntries` and `maxMetadataBytes` leave the record:
a limit is written once, in the run record (`reader_field_limit`, and
a setting named `<what>_<dimension>`; its name `source_metadata_size`
is proposed, not ruled). Not chosen: A.

Agreed by the owner as a check, its outcome not ruled: the builder
checks whether `truncated` and `truncated_key_count` can be derived
from the `truncated_key` list, and drops them if the list itself is
never cut.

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

**Ruled (owner, 2026-12-09): A, plus a line; the line superseded
later the same day.** First ruling, as noted then: A fragment's old
`conflict/1` passes a merge unchanged, "with one coded `WARNING:` per
fragment naming the old form". Not chosen: B, C.

**Superseded in its second half (owner, 2026-12-09, in answer to
[step 9, Q1](../wiring-step-9/questions.md)).** The owner's words: "we don't have to care about old form of provenance annotation".
Confirmed by the owner's second statement the same day (quoted in
full under step 9's Q1; it begins "to make things clean and easy and
quicker to implement, don't care about backward compatilibity [sic] of
provenance annotation"). Ruled so: no code recognises or reads an old
form of a provenance annotation; an old `conflict/1`
still passes a merge unchanged, as any text Pitloom does not know,
and there is **no** coded `WARNING:` per fragment for it. What stands
of Q9 a: A. The whole ruling is under step 9's Q1.

**b. A record the merge makes from two runs.** Options: each candidate
names its fragment file in `container`; a key `fragment`; nothing.
Recommendation: `container`, as for any file a claim was read from.
Example (scratch merge of three sdist SBOMs; drawn by hand, in the
ruled form below; the option not chosen wrote `"container": "b.json"`
and `"container": "c.json"` where `fragment` stands, and no container
of the claim's own):

```json
{"schema": ".../conflict/2", "kind": "conflict", "field": "name",
 "candidate": [{"status": "selected", "slot": "name", "value": "cachetools-7.1.8/setup.cfg",
                "container": "cachetools-7.1.8.tar.gz", "fragment": "b.json"},
               {"status": "passed-over", "value": "numpydoc-1.10.0/setup.cfg",
                "container": "numpydoc-1.10.0.tar.gz", "fragment": "c.json"}],
 "rule": {"name": "tie-break"}}
```

(The other facets of each candidate are those of the fragment's own
claim, not drawn; the archive names are drawn from the values, not
read from the scratch SBOMs.)

**Ruled (owner, 2026-12-09): the key `fragment`.** A candidate of a
record the merge makes names its fragment under an own key `fragment`
(as `unification/2` does), **not** `container`: the claim's own
container stays. `Container` is defined (not marked as ruled there) in
[README.md](../README.md#keys), "Keys", row `Container`: "archive,
repository or directory that holds the source". Not chosen:
`container`; nothing.

## Q10. The record in every format and at every detail level

Does not block; it fixes a test of 8.2.

Nearest: conflict.md, item 1 ("a conflict is always recorded"); R-2s
(the comment line holds what `minimal` keeps); nothing on a record in
the comment form. Facts (measured): an Annotation in all four
configurations tried; no comment line names it.

Options: A. as today; B. also a comment line; C. none in the comment
form. Recommendation: A.

**Ruled (owner, 2026-12-09): A.** The record is an Annotation in every
format and at every detail level, as today; no comment line. Not
chosen: B, C.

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

**Ruled (owner, 2026-12-09): A.** The `sbom-enrich` skill reads
`conflict/2` before it proposes a value for a field that has one, and
says so in its report; the `SKILL.md` change goes with 8.2. Not
chosen: B. Ruled, not built: no skill file is changed yet.

## Q12. A clash of ID registry keys

Does not block. Nearest: conflict.md, open point 3 (an identifier, not
a claim; not ruled). Options: A. out of the conflict rules (stderr, as
today); B. a record. Recommendation: A.

**Ruled (owner, 2026-12-09): A.** A clash of ID registry keys is out
of the conflict rules: stderr, as today, no record. Not chosen: B.

## Step 8 Q13. What a candidate holds of its claim (ruled)

Always cited as "step 8 Q13": [step 9](../wiring-step-9/questions.md)
has a Q13 of its own (the lossless handling of `|`), cited as "step 9
Q13". Blocked 8.2c; opened by PR 714 (2026-12-09) while the typed record
was built. Ruled (below) and
[built 2026-12-23](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md): `Candidate`
(`core/claim/_records.py`) holds its claim. The facts below are of before.

Nearest rulings: Q2 a (a candidate is flat, with the key names of a
claim record); Q3 (a selected candidate is sanitised as, and equals,
its standing claim); [pull-requests.md](pull-requests.md), row 8.2c
(a licence candidate carries its `resolution` and `expansion`).

Facts (read: `core/claim/_records.py`, `_conflict_json.py`): the typed
`Candidate` has the facets `source`, `asserter`, `method`, `technique`,
`tool`, `basis`, `reason`, `rule`, `value`, `note`. It has no place for
a claim's `package`, `budget`, `count`, `written`, `change`,
`superseded`, `resolution` and `expansion`; the parser refuses these
keys in a candidate. So for a claim with `written` or `change` (a
licence respelled) the selected candidate does not print as the
standing claim, and 8.2c's two lists cannot be carried.

| Option | For | Against |
| --- | --- | --- |
| a. The eight fields are added to `Candidate` | the smallest change: no caller of `Candidate` changes, the printer and parser gain eight lines each; the record says all a claim says | two classes kept alike by hand: a key added to `Claim` later is missed in `Candidate` unless a test holds the two together; `Candidate` grows to 23 fields; `rule` and `reason` keep two readings (why passed over, and the claim's own) |
| b. A candidate holds its `Claim`, plus its own keys (`status`, `slot`, `ref`, `value_type`, `fragment`) | one printer and one reader by construction, so Q3 holds for every key, also one added later; the facet checks of a claim apply to it unchanged | the widest change: `extract/_license_claims.py`, the checks and every test that builds a `Candidate` change; a candidate's own `rule` and `reason` (why it was passed over) need a place apart from the claim's `rule` and `reason`, or a ruling that they are the same; a `Claim` needs a `field`, which the record already has |
| c. The candidate stays as it is; "equals its claim" is compared without those keys | no code change; the record stays short | the record does not say how a value was respelled, so it cannot be read alone (conflicts.md, "Its relation to the element's own entry"); 8.2c's `resolution` and `expansion` lists have no place, against its row; Q3's "equals" becomes "equals in the keys a candidate has" |

The builder's pick, named as the builder's: b.

**Ruled (owner, 2026-12-09): b.** The owner's words: "Step 8 Q13: b".
Option b: a candidate holds its `Claim`, plus its own keys (`status`,
`slot`, `ref`, `value_type`, `fragment`). As put to the owner: the JSON
record stays flat (Q2 a: claim keys beside the candidate's own keys); b
changes the Python model, not the record's shape; so a selected
candidate equals its standing claim for every key (Q3), also one added
later, and a claim's `written`, `change`, `superseded`, `package`,
`budget`, `count`, `resolution` and `expansion` have their place. Not
chosen: a, c. Built 2026-12-23, held and not written:
[as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md).

**Ruled (owner, 2026-12-09): A**, on the clash b leaves. The owner's
words: "Step 8 Q13-b: A". With b, two meanings want the key `rule` on
one candidate: (1) the claim's own rule, by which its value was
arrived at (`variant-default`, `default-branch`, `explicit-pin`); (2)
the rule by which the candidate was shut out before any selection
(`not-comparable`), which the ruling of 2026-12-08 in
[conflict.md](../conflict.md) ("why a candidate was passed over" sits
on the candidate, as `rule` ... or `reason` ..., never both) put under
`rule`. `reason` has no clash: a candidate's reason is the no-claim
reason of the source that named it, which is the claim's own reason.
Option A: on a candidate `rule` and `reason` always mean the claim's
own; the shut-out rule gets its own candidate key `eligibility_rule`
(one-line form `Eligibility-Rule`, by the general rule that a one-line
key is the JSON key with `_` as `-` and each word capitalised).
Example given to the owner:
`{"source": "setup.cfg", "value": "GPL-2.0-only", "rule": "variant-default", "eligibility_rule": "not-comparable", "status": "passed-over"}`.
Built with b. Whether `eligibility_rule` and a `reason` may stand together
("never both" of 2026-12-08 was about the shut-out rule and the reason):
not both, taken, owner to confirm
([question 5](../steps-8-and-9-remaining/questions.md)).

Noted with it, for the same PR or later:

- **No bound on a list's length.** The parser reads any number of
  candidates and grades, linear in the input (measured by the reviewer
  of the typed record: 200,000 candidates in 3.4 s). Whether a record
  needs a cap is not decided; the merge does not read conflict records
  today.
- **Unknown words are refused.** The parser gives no record for a
  `status` or `grade` word outside its closed list. Step 9's Q5 (ruled
  C: after the release an older reader skips an unknown word with one
  `INFO:`) changes that, in a later PR.
