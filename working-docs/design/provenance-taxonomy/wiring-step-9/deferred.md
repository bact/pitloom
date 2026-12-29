---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: what earlier pages leave to this step

See also: [final-switch.md](final-switch.md) (the plan),
[inventory.md](inventory.md) (what the code still holds),
[questions.md](questions.md), [questions-7-to-11.md](questions-7-to-11.md),
[questions-12-to-18.md](questions-12-to-18.md) (the questions these raise,
and the rulings of 2026-12-09 on them),
[pull-requests.md](pull-requests.md) (where each lands).

How this was found (measured): `grep -rniE 'step 9|last step|final
step|clean-up|first release|left-over'` over this folder and
`roadmap.md`, and a second pass with `perl -0777` for the same words
broken over a line end, plus "every area is wired" and "the release";
then each passage read. A page that defers something in other words is
not found by this (a review of this plan found two such, D15 and
D16; D13 and D14 came as relayed rulings, not from the search). Each row
quotes its page; "ruled" has the owner's
date from that page, "taken" and "proposed" are that page's own words.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too ([removal](removal.md)). What
> follows about those forms is history.

## Deferred by name to step 9 or the last step

| Id | Item | Source page | Standing there | In this plan |
| --- | --- | --- | --- | --- |
| D1 | the `legacy` map goes | [content-facts.md](../wiring-step-2/content-facts.md), step table, row 9; [flip-rulings.md](../wiring-step-2/flip-rulings.md): "The `legacy` map goes when every area is wired" | ruled 2026-12-08 | 9.3a; inventory L5, L6 |
| D2 | the old comment line goes | step table, row 9; flip-rulings.md (O-3: "the old line stays as written until each area is wired") | ruled 2026-12-08 | 9.3a, 9.3b; inventory C1 to C6 |
| D3 | the first version is neither written nor read | content-facts.md, open question 1 | ruled 2026-12-08 | 9.3b; inventory V1 to V6; Q1 |
| D4 | the labels that belong to no one area | step table, row 9; [wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md) (the seven) | ruled as a step 9 item; what each becomes is not ruled, but for the enrichment skill's lines (ruled 2026-12-09, Q3) and the loom library's entries and a file's header entries (ruled, Q2) | 9.2; inventory N1 to N8; Q2, Q3 (ruled) |
| D5 | the marker lines of the enrichment skill (`Role: inferred`) | [conflicts.md of step 8](../wiring-step-8/conflicts.md), "Not in step 8"; [questions.md of step 8](../wiring-step-8/questions.md), Q11: "the marker lines left to step 9" | proposed there; ruled 2026-12-09 (Q3: a claim string, `Asserter: ai-agent`, `Note:` for the why, no `Date`, no `Overrides`; not built) | 9.2a; Q3 (ruled) |
| D6 | the term namespace `https://bact.github.io/pitloom/provenance/terms/<term>` | flip-rulings.md: "applied when the terms are settled (the last step), not before: the names still move"; flip.md, M-2 | ruled 2026-12-08; the ledger of names ruled 2026-12-09 (Q6) | 9.5a; inventory M6; Q4, Q6 (ruled) |
| D7 | the schema files published | step table, row 9; flip-rulings.md: an address "where the schema files can be published once the new schemas are settled" | ruled 2026-12-08 (that they are published); what is published ruled 2026-12-09 (Q4, A: a generated schema and a page per marker, a page per term; the evaluation of existing tools first is this plan's reading of the owner's words, not ruled; not built) | 9.0c, 9.6; inventory M7; Q4 (ruled) |
| D8 | what a setting added after the first release does to a marker's version | flip-rulings.md, "Taken while drafting the schemas": "asked at the last step" | taken, not ruled; ruled 2026-12-09 (Q5, C: a new setting or closed-list word keeps the version, an older reader skips it with one `INFO:`; a new or changed key is a new version) | Q5 (ruled) |
| D9 | the release | step table, row 9; content-facts.md: "No release is cut from `main` between step 2 and step 9" | ruled 2026-12-08 | 9.7; [release-gates.md](release-gates.md) |
| D10 | `fields/1` read "until step 9" | conflicts.md of step 8, section 2 | proposed there | D3 |
| D11 | a unification "out of scope (step 9, other statement kinds)" | [agreement-conflict.md](../wiring-step-7/agreement-conflict.md), row 7 | superseded: the step table puts unification in step 8, and step 8's plan follows it (conflicts.md, section 2) | none; listed so that nobody looks for it here |
| D12 | options that would move work here: step 8, Q5 option D ("Records at these sites after step 9"), Q7 option C ("Keep `enrichment/1` until step 9"); step 4, Q4 option C ("Keep `unknown` and the mark through step 9") | the three question pages | not recommended by their plans; step 4's is ruled A (owner, 2026-12-08); step 8's Q5 is ruled since (below), its Q7 open as far as this session knows | none unless the owner picks one; then [pull-requests.md](pull-requests.md) grows |
| D13 | a `\|` in a value kept without loss, for all areas at once. Today every value of a claim passes `sanitize_provenance_text`, which writes `\|` as `/` (read: `core/provenance.py:189-215`, the `replace` at `:215`; called for the string at `core/claim/_string.py:275` and for the JSON record at `:289`) | owner, 2026-12-09, [step 8, questions.md](../wiring-step-8/questions.md), Q3 | ruled: a conflict record's candidates are sanitised exactly as claims are (`\|` becomes `/`), stated as a loss; lossless handling is an open point for step 9, its design not ruled; ruled 2026-12-09 (Q13: lossless in the JSON record, `\u007c` in the one-line form; not built) | 9.2b; Q13 (ruled) |
| D14 | every record kind but the conflict record takes the id `Annotation-<kind>-<n>`, all in one step 9 PR | owner, 2026-12-09, [step 8, questions.md](../wiring-step-8/questions.md), Q4 | ruled | 9.4b; inventory X4; Q14 (ruled 2026-12-09: the kind word as it is; a moved run record `Annotation-run-<16 hex>`) |
| D15 | the comment lines (`Metadata provenance:` and `/2`) and "the three hash comments that are not provenance" are "no statement kinds: step 9 and the areas" | [conflicts.md of step 8](../wiring-step-8/conflicts.md), the last paragraph (lines 336-338) | that plan's sentence, proposed; the hash comments ruled 2026-12-09 (Q15, A: free text for the release, described on the user page; a structured form later, on the roadmap) | the lines: D2; the hash comments: inventory X5; Q15 (ruled) |

## Ruled with no step named

| Id | Item | Source page | Standing | In this plan |
| --- | --- | --- | --- | --- |
| D16 | three names that "only shared a word" with the vocabulary get their own: `DatasetReference.role` to `relationship_type`; the fragment key `role` (`ROLE=`) to `describes`; `--content-type-method` to `--content-type-detector` | [renames-and-migration.md](../renames-and-migration.md), "Names that only shared a word" (lines 36-50) | ruled 2026-11-23: "the three words stand"; "the project keeps no backward compatibility yet"; no step page takes them (`grep`) | 9.2c; inventory X1 to X3; Q10 (ruled 2026-12-09: in this release) |
| D17 | every schema marker and comment-line kind restarts at version 1, in one mechanical step 9 PR | owner, 2026-12-09, quoted in [questions.md](questions.md), Q1: "we can even restart every schema version to 1" | ruled, the timing too (owner, 2026-12-09: "restart timing A"; Q16); in-flight PRs keep their numbers until then | 9.4c; inventory M8; gates RG-S5, RG-S6; Q16 (ruled) |
| D18 | the reason class is written beside every reason (`reason_class`, `Reason-Class`) | owner, 2026-12-09, Q12 (C), reversing [reason.md](../reason.md) of 2026-12-05 | ruled, with the names (Q17) and three classes (Q18); built (slice 12b) | 9.2d; inventory X6; gate RG-C7; Q12 (ruled), Q17, Q18 |

## Rulings of 2026-12-09 on step 8 that reach this step

As relayed to this session by the coordinator, and none was read on a
page then. Since recorded, each under its question:
[step 8, questions.md](../wiring-step-8/questions.md)
(Q1 to Q6, the naming convention) and
[questions-7-to-12.md](../wiring-step-8/questions-7-to-12.md)
(Q7 to Q12).

| Step 8 question | Ruling, as relayed | What it means here |
| --- | --- | --- |
| Q1 | conflict records switch in three PRs by area (8.2a, 8.2b, 8.2c) | gate RG-E1 lists the three; between them an SBOM mixes `conflict/1` and `conflict/2`, never in a release |
| Q2 g | slot words are Pitloom's own and format-neutral (`version`; for a licence `license_declared`, `license_concluded` since the ruling of 2026-12-24, `declared_license`, `concluded_license` in this one), never an SPDX property or relationship name; renamed in step 8 | the ledger of names (RG-N1) lists the slot words; nothing to build here |
| Q3 | D13 | 9.2b |
| Q4 | D14 | 9.4b |
| Q5 | the seven tie sites keep today's value, with `rule: tie-break` or `source-order` | no value is lost at those sites, so the cumulative sweep (RG-W1) expects no lost record from them |
| Q7 | `enrichment/2` has the shape of a `fields` statement: a `field` map of claim records; no `before`, no `role`, no list of changes | the record Pitloom writes for an enrichment is ruled; what the skill's own marker lines become is still Q3 of this plan, which now has that shape to follow |
| Q9 a | a fragment's old `conflict/1` passes a merge unchanged; the "one coded `WARNING:` per fragment" ruled with it is superseded the same day by the answer to Q1 of this plan (ruled in the owner's own words): no line | Q1 of this plan is ruled ([questions.md](questions.md)): no old form is recognised or read, each passes as text, nothing is said. Today a merge does more for `fields/1`: it reads it and may keep the `fields/2` statement in its place (`assemble/spdx3/_fragments_flip.py`; `docs/fragments.md:64`; since PR 694, as relayed); that reading is removed in step 9 (ruled, Q1) |
| naming | a key is snake_case and singular; a vocabulary value is kebab-case; a word that names a field, a slot or a setting keeps its key spelling also where it stands as a value (`"slot": "license_declared"`, as spelt since 2026-12-24) | the ledger of names (RG-N1) checks the three cases; the test of RG-N3 must not ask kebab-case of such a word |
| Q6 | an element lies in at most one run-record scope; in two differing scopes its entries are written out, with an `INFO:` line | closes default-lookup.md, Open 6, and flip.md's "two run records in one fragment"; this plan reads none of P1 to P12 as answered by it (P9, a fold that changes another field, is the nearest and asks something else) |

Also ruled and cited by this plan: keys are singular snake_case (owner,
2026-12-09; [questions.md of step 5](../wiring-step-5/questions.md),
"Names are singular"; flip-rulings.md, "singular names").

## Deferred to "after step 9"

Not work of this step; listed so that the release does not wait for
them by mistake.

| Id | Item | Source page | Standing |
| --- | --- | --- | --- |
| A1 | what "high signal" means for `minimal` in the claim model | flip-rulings.md, the read side ("Still open, for after every area is wired"; "still decided after step 9"); [README.md](../README.md), "Detail levels" ("to revisit after step 9"); step 6, Q7 | ruled 2026-12-08 and 2026-12-09 that it comes after; this plan read "after the release", ruled so 2026-12-09 (Q11, A) |
| A2 | a detail level that lists every source, or every hash | flip-rulings.md (the source outcome: "stays open for later"); content-facts.md, question 2 ("it may come later as a further detail level") | ruled 2026-12-08: not now |
| A3 | a command-line flag renamed to match its setting's name | flip-rulings.md (RR-7): "not decided per flag yet" | ruled 2026-12-08 that the direction is flag follows SBOM; no flag decided by that ruling (`--content-type-method` is ruled apart, D16); ruled 2026-12-09 (Q10 b): no other flag is renamed now, on the roadmap |
| A4 | the mutation backfill, second PR | `roadmap.md`: "Starts after the provenance taxonomy code stage lands (owner, 2026-12-03)" | ruled; after the tag, with a mutation pass on the frozen modules before it (ruled 2026-12-09, Q9 b) |

## Deferred to "the code stage" with no step named

From [renames-and-migration.md](../renames-and-migration.md) and
[handover-0-25-2.md](../handover-0-25-2.md). `grep` over
`wiring-step-3/` to `wiring-step-8/` for the names in each row found
no page that takes it.

| Id | Item | Source page | Standing | In this plan |
| --- | --- | --- | --- | --- |
| G1 | the document id "seeded from typed facts only, never from a provenance text"; "The ids of documents that (a) left on a text change once, in the release of the code stage, and the CHANGELOG says so" | renames-and-migration.md, hazard 1, step (b) | ruled 2026-11-28; step (a) built (#582, #635); read: `core/models.py:164-202`, `core/project.py:385`; in step 9, before the release: ruled 2026-12-09 (Q7) | 9.4a; Q7 (ruled) |
| G2 | "Fragments in the wild ... Read the old keys and values for one release; write only the new ones" | renames-and-migration.md, hazard 5 | written before the ruling of 2026-12-08 (D3), which says the first version is not read; the two differed. Hazard 5 is withdrawn (ruled, Q1, 2026-12-09) | Q1 (ruled) |
| G3 | the drift guards to update, and "561 lines with a `\"Source: ` literal in 141 files" of tests | hazard 8 | a list, no owner; measured now: 708 lines in 179 files | inventory T8; 9.3a |
| G4 | catalogue lines that quote old terms "change in the same change" as the term | hazard 17 (ruled 2026-11-28: "The taxonomy leads and the message is reworded to fit it") | each area's; what is left | inventory T1, T2; 9.2, 9.3a |
| G5 | "every name, value and key of this folder is final when it ships" | hazard 21; README.md, rule 10 | ruled 2026-11-28 (C10) | [release-gates.md](release-gates.md#names); Q6 |
| G6 | every term has a definition; "Before the taxonomy is final each also gets a decision question, an example and a mapping. Missing today: source kinds, techniques, conflict rules and statuses, value-strength classes" | README.md, rule 5 | the rule is the page's; no date beside it; a definition per term gates the release, the rest follows on the roadmap (ruled 2026-12-09, Q6) | 9.5a; Q6 (ruled) |
| G7 | the six reason class names "are provisional" | handover-0-25-2.md, "Still open"; [reason.md](../reason.md) | the names are ruled (Q17: `unable` for `not-able`); the class is written in the SBOM since 2026-12-09 (Q12, C; reverses reason.md, 2026-12-05); not built | Q12 (ruled), Q17, Q18 |
| G8 | each mapping that stretches an SPDX term goes in the format-gap ledger | hazard 13 | each area's | [release-gates.md](release-gates.md#docs): one read of the ledger against the final forms |

## Open points no step holds

Open on their own pages, not ruled, and taken by no step plan (step 8
took two as its Q6, ruled since: default-lookup.md, Open 6, and "two
run records in one fragment"; the table above). The release freezes `run/1`, so each needs a
word before it: answered, or left open on purpose.

| Id | Point | Source page |
| --- | --- | --- |
| P1 | no run record from the loom library: its fragment has no `SpdxDocument`; "its measured dataset hash has neither an entry nor a default"; after a merge its elements are in no scope | [flip.md](../wiring-step-2/flip.md), "Open for the owner" |
| P2 | a merge's own run record lists the default settings though a merge reads no file or model | the same |
| P3 | no bound on a scope's `element` list (5,000 ids about 420 KB, as a reviewer measured) | the same |
| P4 | a stated size or count over 2**53-1 prints `[over-cap/size-number-limit]` and writes no entry | the same (O-12) |
| P5 | `_reach` takes the union of a record's `applies_to` words, not those of the default in question | [default-lookup.md](../default-lookup.md), Open 2 |
| P6 | `add_run_record` names only elements of the hash default's kinds; a `dataset` default would reach nothing in some documents | Open 3 |
| P7 | the merge's check accepts a default for `verified_using` only: "a fragment record with any new default is refused until the check learns it" | Open 4 |
| P8 | the check validates `applies_to` against the closed list, not the words ruled for each field | Open 5 |
| P9 | a fold that changes a field other than the hash leaves the element in scope | Open 8 |
| P10 | several values in one field: is the lookup per field or per value | Open 9 |
| P11 | the comment form: a reader of the line alone sees no default | Open 7 |
| P12 | no reader in Pitloom resolves a field through a default; "The lookup is a rule for consumers and for the user page" | Open 1 |
| P13 | done in slice 12b, part A (question 7, pick A), not one of the twelve below: an entry of a claim's `agrees` meets the Asserter and Basis pair rules (R3, R4) of a claim, in `claim_problems` and in the generated schemas | the review of 9.0c ([claim-schema-generator.md](../../../implementation/claim-schema-generator.md)) |

All twelve picks are ruled (owner, 2026-12-09, Q8: "accept all picks"), with this said by the session with the picks and accepted by the owner: the checks of P5 to P8 are written into the brief of the PR that adds the second default (5.2 or 6.2), and a step 9 gate verifies them (RG-N6, the plan's own gate). P5 to P8 bite as soon as a second default exists; steps 5 and 6 add
defaults (flip-rulings.md, RR-8 "Since"; step 6, PR 6.2: "two
run-record defaults for composed values"). Whether those PRs fix them
was not read.

### Built in PR 9.5b

P1 and P4. P2, P3 and P10 need no code; P11 and P12 are the user page's.
P5 to P9 are built with the defaults `extra_data.hf.url` and `package_url`
(point 30); what is taken there: see [default-lookup.md](../default-lookup.md),
section 6. The table below reads the code as it was before them, and the
paragraph after it still applies to a reader that does not know a default.

Taken, owner to confirm:

1. P1 speaks of the dataset's hash. The files and the model of the same
   fragment are in no scope either, so each hash the loom library measures
   has its entry: a dataset, its `software_File`, the script, a model's
   `path=`. Its `Value` names the hashes, as in the entry a merge writes
   out: a hash another tool adds in a merge is not claimed as measured. Its
   `Tool` is `pitloom.loom`, which tells the two apart: read as a
   written-out one, it took the project's own elements out of their record's
   scope when merged loom fragments met the project's SBOM.
   The `software_File` of a Git LFS pointer has no entry, its dataset has:
   once the pulled file is merged in, one there would hide the measured
   hashes. A model given as a pointer keeps its entry, with that known limit
   ([hashes.md](../wiring-step-5/hashes.md)).
2. A dataset directory's root is `merkle-root` with the directory as its
   source. A main package's has none (step 5, Q5 B), as its files are in
   the SBOM; those of the directory are not. With a Git LFS pointer among
   the files the root is `declared` (basis.md, rule 3: by its inputs); it
   was credited to the pointer's `oid`, which no such value is.
3. P4: no reader gives a dataset's size, so only a library caller states
   one. The entry names the caller (`Kind: caller`), its free text as the
   `Note`; the source of a typed claim is kept as it is. A broken one is
   refused with `claim-invalid/entry`, as every entry written from a
   caller's claim (`core/invalid_claim.py`).
4. The label of a path that is `..` alone is `..`, not the name of the
   directory it leads to, which only says where the project lies.

### What is open, read against the code (2026-12-25)

For gate RG-N5. All twelve picks are ruled (Q8); "open" below is work
not done, and each recommendation is this page's, not ruled. Read at
42c91687d; no row was run.

| Id | In the code | State | Recommendation |
| --- | --- | --- | --- |
| P1 | the loom library writes a hash's own entry (`_loom_caller.py`, `HASH_PROVENANCE_FIELD`; `tests/core/test_loom_hash_entries.py`) | built | close; the owner confirms "taken" points 1 and 2 above |
| P2 | a merge's record lists the default settings | open on purpose by the pick (keep, O-5) | date it "open on purpose" |
| P3 | a scope's `element` list has no bound | open on purpose by the pick (no cap on what is written; a `WARNING:` over a size "not now") | the same |
| P4 | `core/evidence.py`, `count_fact`: `not_measured` (`over-size-number-limit`) with an entry | built | close; the owner confirms point 3 above |
| P5 | `_run_record_merge.py`, `_reach` takes `default_kinds`, the union of every default's `applies_to` | open, harmless with one default | fix in the pull request of the second default (RG-N6) |
| P6 | `_run_record.py`, `add_run_record` names elements of `HASH_DEFAULT_APPLIES_TO` only | open, the same | the same |
| P7 | `_run_record_check.py`, a default of an unknown field is skipped (`known_defaults`); `run/1` schema's `default` is open | built (ruled 2026-12-25) | see below |
| P8 | `_default_valid` accepts any word of `applies_to`'s closed list, and one that looks like a later word (`is_later_word`) | open | with the second default |
| P9 | `RunReach.fold` compares hashes only | open, harmless with one default | with the second default |
| P10 | per field, except the hash (the pick) | no code | one sentence on the user page |
| P11 | the comment line carries no default | not on a user page | the user page (RG-D2) |
| P12 | no page under `docs/` states the three-step lookup; `metadata-provenance-run-record.md` says only what `default` holds | open | the user page (RG-D2) |

P5, P6, P8 and P9 are built in PR 9.5b, with the second and third
defaults.

P7, ruled (owner, 2026-12-25): a 0.26.0 reader skips only the run-record
default it does not know, with one `INFO:`
(`fragment-unsupported/default`, once per fragment), and keeps the rest of
the record. A default whose known field holds a wrong value is still
refused. A new default is therefore an addition to `run/1`, not `run/2`.

Taken, owner to confirm:

1. The merge leaves the unknown default out of the merged record. Reason:
   it rewrites each scope by element kind, folds elements and records, and
   writes out what a default stood for, each only for a field it knows. A
   default copied over could reach an element whose value its run never
   wrote (a fold then compared hashes only, P9) or widen the kinds of the hash
   default (P5), and would pass on a map nothing checked. The cost: in the
   merged SBOM such a value with no entry is not explained; the line says
   so and the fragment is unchanged. A later word of a known field's
   default is still kept, since the merge can follow that field.
2. A field name is `[a-z][a-z0-9]*(?:[_.][a-z0-9]+)*`, at most 64
   characters, and its default an object, its content unchecked.

## Proposed names still not ruled, as found

As found before the owner's pass of 2026-12-25, which accepted every name
[the ledger](../name-ledger/README.md#rulings-of-2026-12-25) had as taken or
proposed. Of those below it had no row of three, which stay proposed: no
code writes `hub_file_timeout`; `package_url` and `file_kind` are the field
of a merge's conflict record only ([not
listed](../name-ledger/README.md#what-the-ledger-does-not-say)). The
handling of a run record is no name.

- `source_outcome`, the map of a `fields/2` statement: "proposed to
  the owner, not ruled" (flip-rulings.md, "singular names").
- `package_url`, `primary_purpose`, `file_kind`, field names for
  later defaults: "proposed, not ruled" (flip-rulings.md, O-15).
- `hub_file_timeout`, `download_size`: "Proposed there, not ruled"
  (flip-rulings.md, RR-8 "Since").
- The shape of `scope` (`namespace`, `element`): "The content is ruled
  ...; the shape is not" (flip-rulings.md, "Taken while drafting").
- The handling of a run record that fails its check, points (a) to
  (e): "taken, not ruled" (flip-rulings.md, "Built (2026-12-09)").
