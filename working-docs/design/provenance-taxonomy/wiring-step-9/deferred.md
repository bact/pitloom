---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: what earlier pages leave to this step

See also: [final-switch.md](final-switch.md) (the plan),
[inventory.md](inventory.md) (what the code still holds),
[questions.md](questions.md) (the questions these raise),
[pull-requests.md](pull-requests.md) (where each lands).

How this was found (measured): `grep -rniE 'step 9|last step|final
step|clean-up|first release|left-over'` over this folder and
`roadmap.md`, and a second pass with `perl -0777` for the same words
broken over a line end, plus "every area is wired" and "the release";
then each passage read. A page that defers something in other words is
not found by this. Each row quotes its page; "ruled" has the owner's
date from that page, "taken" and "proposed" are that page's own words.

## Deferred by name to step 9 or the last step

| Id | Item | Source page | Standing there | In this plan |
| --- | --- | --- | --- | --- |
| D1 | the `legacy` map goes | [content-facts.md](../wiring-step-2/content-facts.md), step table, row 9; [flip-rulings.md](../wiring-step-2/flip-rulings.md): "The `legacy` map goes when every area is wired" | ruled 2026-12-08 | 9.3a; inventory L5, L6 |
| D2 | the old comment line goes | step table, row 9; flip-rulings.md (O-3: "the old line stays as written until each area is wired") | ruled 2026-12-08 | 9.3a, 9.3b; inventory C1 to C6 |
| D3 | the first version is neither written nor read | content-facts.md, open question 1 | ruled 2026-12-08 | 9.3b; inventory V1 to V6; Q1 |
| D4 | the labels that belong to no one area | step table, row 9; [wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md) (the seven) | ruled as a step 9 item; what each becomes is not ruled | 9.2; inventory N1 to N8; Q3 |
| D5 | the marker lines of the enrichment skill (`Role: inferred`) | [conflicts.md of step 8](../wiring-step-8/conflicts.md), "Not in step 8"; [questions.md of step 8](../wiring-step-8/questions.md), Q11: "the marker lines left to step 9" | proposed there | 9.2; Q3 |
| D6 | the term namespace `https://bact.github.io/pitloom/provenance/terms/<term>` | flip-rulings.md: "applied when the terms are settled (the last step), not before: the names still move"; flip.md, M-2 | ruled 2026-12-08 | 9.5; inventory M6; Q4 |
| D7 | the schema files published | step table, row 9; flip-rulings.md: an address "where the schema files can be published once the new schemas are settled" | ruled 2026-12-08 (that they are published; what a file is, not) | 9.0c, 9.6; inventory M7; Q4 |
| D8 | what a setting added after the first release does to a marker's version | flip-rulings.md, "Taken while drafting the schemas": "asked at the last step" | taken, not ruled | Q5 |
| D9 | the release | step table, row 9; content-facts.md: "No release is cut from `main` between step 2 and step 9" | ruled 2026-12-08 | 9.7; [release-gates.md](release-gates.md) |
| D13 | a `\|` in a value kept without loss, for all areas at once: today every value of a claim passes `sanitize_provenance_text`, which writes `\|` as `/` (read: `core/provenance.py:189-215`, the `replace` at `:215`; called for the string at `core/claim/_string.py:275` and for the JSON record at `:289`); step 8 keeps that for a conflict record's candidates (its Q3, option A), stated as a loss. To design: the raw value in the JSON form, where `\|` separates nothing; an escape in place of the replacement in the one-line form | the owner's ruling of 2026-12-09 on step 8, Q3, as relayed to this session by the coordinator; not yet written into [questions.md of step 8](../wiring-step-8/questions.md) (an answers PR follows), so this row has no page to cite yet | ruled as an open point; the design is not ruled | 9.2b; Q13 |
| D10 | `fields/1` read "until step 9" | conflicts.md of step 8, section 2 | proposed there | D3 |
| D11 | a unification "out of scope (step 9, other statement kinds)" | [agreement-conflict.md](../wiring-step-7/agreement-conflict.md), row 7 | superseded: the step table puts unification in step 8, and step 8's plan follows it (conflicts.md, section 2) | none; listed so that nobody looks for it here |
| D12 | options that would move work here: step 8, Q5 option D ("Records at these sites after step 9"), Q7 option C ("Keep `enrichment/1` until step 9"); step 4, Q4 option C ("Keep `unknown` and the mark through step 9") | the three question pages | not recommended by their plans; step 4's is ruled A (owner, 2026-12-08), the two of step 8 are open | none unless the owner picks one; then [pull-requests.md](pull-requests.md) grows |

## Deferred to "after step 9"

Not work of this step; listed so that the release does not wait for
them by mistake.

| Id | Item | Source page | Standing |
| --- | --- | --- | --- |
| A1 | what "high signal" means for `minimal` in the claim model | flip-rulings.md, the read side ("Still open, for after every area is wired"; "still decided after step 9"); [README.md](../README.md), "Detail levels" ("to revisit after step 9"); step 6, Q7 | ruled 2026-12-08 and 2026-12-09 that it comes after; this plan reads "after the release" (Q11) |
| A2 | a detail level that lists every source, or every hash | flip-rulings.md (the source outcome: "stays open for later"); content-facts.md, question 2 ("it may come later as a further detail level") | ruled 2026-12-08: not now |
| A3 | a command-line flag renamed to match its setting's name | flip-rulings.md (RR-7): "not decided per flag yet" | ruled 2026-12-08 that the direction is flag follows SBOM; no flag decided; Q10 |
| A4 | the mutation backfill, second PR | `roadmap.md`: "Starts after the provenance taxonomy code stage lands (owner, 2026-12-03)" | ruled; whether it comes before or after the tag is not said (Q9) |

## Deferred to "the code stage" with no step named

From [renames-and-migration.md](../renames-and-migration.md) and
[handover-0-25-2.md](../handover-0-25-2.md). `grep` over
`wiring-step-3/` to `wiring-step-8/` for the names in each row found
no page that takes it.

| Id | Item | Source page | Standing | In this plan |
| --- | --- | --- | --- | --- |
| G1 | the document id "seeded from typed facts only, never from a provenance text"; "The ids of documents that (a) left on a text change once, in the release of the code stage, and the CHANGELOG says so" | renames-and-migration.md, hazard 1, step (b) | ruled 2026-11-28; step (a) built (#582, #635); read: `core/models.py:164-202`, `core/project.py:385` | 9.4; Q7 |
| G2 | "Fragments in the wild ... Read the old keys and values for one release; write only the new ones" | renames-and-migration.md, hazard 5 | written before the ruling of 2026-12-08 (D3), which says the first version is not read; the two differ | Q1 |
| G3 | the drift guards to update, and "561 lines with a `\"Source: ` literal in 141 files" of tests | hazard 8 | a list, no owner; measured now: 708 lines in 179 files | inventory T8; 9.3a |
| G4 | catalogue lines that quote old terms "change in the same change" as the term | hazard 17 (ruled 2026-11-28: "The taxonomy leads and the message is reworded to fit it") | each area's; what is left | inventory T1, T2; 9.2, 9.3a |
| G5 | "every name, value and key of this folder is final when it ships" | hazard 21; README.md, rule 10 | ruled 2026-11-28 (C10) | [release-gates.md](release-gates.md#names); Q6 |
| G6 | every term has a definition; "Before the taxonomy is final each also gets a decision question, an example and a mapping. Missing today: source kinds, techniques, conflict rules and statuses, value-strength classes" | README.md, rule 5 | the rule is the page's; no date beside it | 9.5; Q6 |
| G7 | the six reason class names "are provisional" | handover-0-25-2.md, "Still open"; [reason.md](../reason.md) | open; a class is not written in the SBOM (wiring-steps-7-to-9-measured.md) | Q12 |
| G8 | each mapping that stretches an SPDX term goes in the format-gap ledger | hazard 13 | each area's | [release-gates.md](release-gates.md#docs): one read of the ledger against the final forms |

## Open points no step holds

Open on their own pages, not ruled, and taken by no step plan (step 8
takes two: default-lookup.md, Open 6, and "two run records in one
fragment", as its Q6). The release freezes `run/1`, so each needs a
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

P5 to P8 bite as soon as a second default exists; steps 5 and 6 add
defaults (flip-rulings.md, RR-8 "Since"; step 6, PR 6.2: "two
run-record defaults for composed values"). Whether those PRs fix them
was not read (Q8).

## Proposed names still not ruled, as found

A sample, not a list: the release gate on names
([release-gates.md](release-gates.md#names)) makes the list.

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
