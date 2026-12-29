---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the final switch and the release, the plan

See also: [inventory.md](inventory.md) (every version 1 form, legacy
route and compatibility reader still in the code, measured),
[deferred.md](deferred.md) (what earlier pages leave to this step),
[release-gates.md](release-gates.md) (what must hold before the tag),
[pull-requests.md](pull-requests.md) (the pull requests and their
order), [questions.md](questions.md), [questions-7-to-11.md](questions-7-to-11.md) and
[questions-12-to-18.md](questions-12-to-18.md) (the questions for the owner,
their rulings, and what was not checked),
[content-facts.md](../wiring-step-2/content-facts.md) (the step table
and the rule of the steps),
[flip-rulings.md](../wiring-step-2/flip-rulings.md) (the rulings this
step applies), [conflicts.md](../wiring-step-8/conflicts.md) (step 8,
the model for this plan),
[renames-and-migration.md](../renames-and-migration.md) (the hazards).

Status now, item by item: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md)
(2026-12-23; Q19 is ruled since).

Status (2026-12-09): a plan; built of it: 9.0a (#716), 9.0c (#723), 9.2b
(#736) and 9.2c (#712) ([pull-requests.md](pull-requests.md)). The owner ruled all eighteen
questions on 2026-12-09 (Q17 and Q18 last). Each
ruling is recorded under its question; the text of this page still
reads some points as proposals where the question page says "ruled"
(the question page wins).
Written on `main` at 75c83e99. Each statement is marked: **measured**
(a command run here; the command is named), **read** (in the code or a
page, `file:line`, under `src/pitloom/` unless another root is named),
**ruled** (with its page and the owner's date) or **proposed** (this
plan's, not ruled).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included ([removal](removal.md)). "Today" and
> "old" below are of the tree the page was read on.

## What step 9 is

Row 9 of the step table (owner, 2026-12-08;
[content-facts.md](../wiring-step-2/content-facts.md#how-steps-2-to-9-ship-owner-2026-12-08)):
"clean-up: the `legacy` map and the old comment line go, the labels
that belong to no one area, the term namespace, the schema files
published, the release". It is the step that lifts the first guard of
that page: "No release is cut from `main` between step 2 and step 9".

Three rulings fix its end state:

- "once every area is wired, the first version is neither written nor
  read" (ruled 2026-12-08: content-facts.md, open question 1); "The
  `legacy` map goes when every area is wired" (ruled 2026-12-08:
  flip-rulings.md, the read side).
- "A released term is never renamed or reused ... from the first
  release that writes the new vocabulary" (ruled 2026-11-28:
  [README.md](../README.md#rules-for-every-vocabulary), rule 10;
  [resweep-rulings.md](../resweep-rulings.md), C10). So this release
  freezes every key, value and marker it writes
  (renames-and-migration.md, hazard 21: "that first release must be
  right").
- The term namespace is applied "when the terms are settled (the last
  step)" (ruled 2026-12-08: flip-rulings.md; M-2 of
  [flip.md](../wiring-step-2/flip.md)).

## Where `main` stands

Refreshed on `main` at c25f7dd1 (2026-12-09, `git log origin/main`;
the run below and the counts after it are of 75c83e99, not repeated).
Merged are PR 2.0 to 2.4 (#679 to #683, #694, #705), 3.0 in part and
3.1 (#699), 4.1 (#691), 5.1 (#693), 6.1 (#701), 8.0b (#702), 8.3a
(#703, `unification/2`) and the plans and owner answers of steps 3 to 9
(#704, #708, #710 among them). Not merged at c25f7dd1: 3.2 to 3.5,
4.2, 5.2, 6.0, 6.2, 6.3, every PR of step 7, step 8 but 8.0b and 8.3a,
and step 9. Merged since (c6f17f99): 3.2 (#706), 3.3 (#717), 3.4
(#728), 3.5 (#726), 4.2 (#707), 5.2 in part (#721), 6.0 (#724), 6.2
(#715), 7.0 and 7.1 (#709, #719), 8.0a's typed side (#714), 8.1a in
part (#725), 8.1b (#731), 9.0a (#716), 9.0c (#723), 9.2c (#712).

Measured (one run here, `python -m pitloom project <copy of
tests/fixtures/projects/sampleproject-setuptools> --offline
--extract-file-header`, `PYTHONPATH=src`, the repository's `.venv`,
`SOURCE_DATE_EPOCH=1767225600`, default configuration): the SBOM holds
4 `fields/2` statements and 1 `run/1`; the 4 statements hold 5 entries,
all under `legacy` (`originatedBy`, `license`, `declared_constraint`,
`version`, `copyright_text`), none under `field`; the comment lines
are all in the old form (`Metadata provenance: `). So for a project
today the claim form is the run record and nothing else. One run, one
fixture, not repeated.

Measured (`grep -rcE 'provenance_(source|segment)\('` over
`src/pitloom`): 139 lines in 42 files still call or name the old string
builders. [inventory.md](inventory.md) lists them by area.

## Scope

In step 9 (proposed, from the step table and the pages named in
[deferred.md](deferred.md)):

1. **The file-header and loom-library writers**, so that no entry is
   left for the `legacy` map: three fields and the loom library's own
   entries are on no step page; a fourth, `copyright_text`, is step 7's
   with its writer not inventoried there
   ([inventory.md](inventory.md#writers-no-step-plan-names);
   [questions.md](questions.md), Q2).
2. **The labels that belong to no one area** (step table): the seven of
   [wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md),
   of which three are written by the enrichment skill, not by code
   (Q3).
3. **The removal**: the `legacy` map, the old comment line, the
   version 1 reader, the old string builders and parser, the legacy
   mapping, the old evidence words, the label sets
   ([inventory.md](inventory.md#the-legacy-route)).
4. **What is fixed once**: the document id seeded from typed facts only
   (hazard 1, step (b), ruled 2026-11-28: "built in the code stage";
   no step page names it; in step 9, before the release: ruled
   2026-12-09, Q7).
5. **The term namespace** (M-2) and **the schema files** (step table).
6. **The open points of the run record and the default lookup that no
   step holds** ([deferred.md](deferred.md#open-points-no-step-holds);
   Q8).
7. **A `|` in a value, without loss**, for every area at once (the
   owner's ruling of 2026-12-09 on step 8, Q3: an open point for this
   step; its design ruled the same day, Q13: the JSON record keeps the
   value as read, the one-line form writes `\u007c`; not built;
   [deferred.md](deferred.md), D13).
8. **Ruled changes that no step holds**
   ([inventory.md](inventory.md#ruled-changes-with-no-step)): the three
   names that only shared a word (ruled 2026-11-23; Q10); the id
   `Annotation-<kind>-<n>` for every record kind but the conflict
   record, in one PR (owner, 2026-12-09,
   [step 8, questions.md](../wiring-step-8/questions.md), Q4;
   Q14, ruled: two PRs, 9.4a and 9.4b, merged back to back); the
   reason class written beside every reason (ruled 2026-12-09, Q12;
   PR 9.2d; the names and three classes ruled, Q17 and Q18); and the three hash
   comments step 8's plan leaves here (Q15, ruled: they stay free text
   for the release, described on the user page).
9. **The release**: the gates of [release-gates.md](release-gates.md).

Not in step 9:

- any area's claims, conflict records or statement kinds (steps 3 to
  8); step 9 starts its removal only when each has merged its output
  change;
- what "high signal" means for `minimal`: "still decided after step 9"
  (ruled 2026-12-09: flip-rulings.md, the amendment to R-3;
  [README.md](../README.md), "Detail levels": "to revisit after step
  9"). Ruled 2026-12-09 (Q11): "after" is after the release;
- the faults each step lists as left out (step 4 and step 5,
  "Left out"), the lock hash against the index's (roadmap), the
  mutation backfill (roadmap: "Starts after the provenance taxonomy
  code stage lands");
- a detail level that lists every source or every hash (flip-rulings:
  "stays open for later").

## The end state

After step 9 (proposed, drawn from the rulings; nothing run):

| Thing | Today (read or measured) | After |
| --- | --- | --- |
| a `fields/2` statement | `field`, `legacy`, `source_outcome` (`core/claim/_fields.py:85-91`) | `field` and `source_outcome`; a statement with `legacy` is one with a key the schema lacks |
| the comment line | three prefixes: the old and the claim form's, and, since #705, `Source outcome/1: ` (`assemble/spdx3/_provenance_comment.py:38-43`) | `Metadata provenance/2: ` for an entry (ruled 2026-12-08: the prefix marks the new form; it keeps its `/2`) and `Source outcome/1: ` for an outcome (ruled 2026-12-09); no old prefix (Q16 may renumber both, see [questions-12-to-18.md](questions-12-to-18.md)) |
| a `fields/1` statement | read in a merge and by the credential scan ([inventory.md](inventory.md#the-version-1-readers)) | not read (ruled); the merge says nothing of it (ruled, Q1) |
| entries | strings from `provenance_source` and `provenance_segment`, parsed by `parse_provenance_value` | every entry a `ClaimText` from `claim_entry`; the three functions gone |
| `core/legacy_entry.py`, `core/claim/_legacy*.py` | 265 and 1,056 lines (`wc -l`) | the first renamed without `LegacyForm`; the mapping gone from `src` (it stays readable in the history and in [renames-and-migration.md](../renames-and-migration.md)) |
| markers written | `fields/2`, `run/1`, `conflict/1`, `enrichment/1`, `unification/2` (since #703), `artifact-metadata/3` (since 8.3b) ([inventory.md](inventory.md#schema-markers)) | `fields/2`, `run/1`, `conflict/2`, and step 8's forms of the other three; each with a published schema (Q4) |
| the terms | `https://pitloom.dev/provenance/terms/` in the mapping set (`mappings/pitloom-provenance.sssom.tsv:2`) | `https://bact.github.io/pitloom/provenance/terms/<term>` (ruled, M-2) |

An example of an old-form entry, real (measured, the run above; a
file's copyright line):

```text
before  Metadata provenance: copyright_text: Source: src/sampleproject_setuptools/__init__.py | Field: SPDX-FileCopyrightText
after   Metadata provenance/2: copyright_text: Source: src/sampleproject_setuptools/__init__.py | Kind: <kind> | Location: SPDX-FileCopyrightText | Asserter: originator | Basis: declared
```

The "after" line is drawn by hand from the keys of
[README.md](../README.md) ("Keys"); the kind is Q2's (its pick:
`artifact-content`, by the definition of source.md), and whether
`minimal` keeps the entry follows that kind. The field is step 7's
(PR 7.1); the line stands here as an example of the old form, not as
step 9's own work.

## The order in short

Three groups ([pull-requests.md](pull-requests.md)):

1. **Now, beside steps 3 to 8** (no file of theirs): a report script
   of the remainder, the probe corpus of old-form input, the generator
   of the schema and term pages, and the questions.
2. **After their area**: the file-header and loom-library writers
   (output-neutral, then the output change), the labels of no one area
   and the skill's marker lines, the three renames, the document id
   seed and, after step 8, the record ids and the lossless `|`.
3. **After the last output change of steps 2 to 8**: the removal (the
   writer side proved byte-identical, then the reader side), the
   names ledger and the term namespace, the published schemas, the
   docs and skills sweep, then the release gates.

Output-changing: the file-header and loom-library flip, the labels,
the lossless `|` (only a value that holds one), the document id seed,
the record ids, the answers to the run-record points where one
changes a record, the reader-side removal (only for a merge of
old-form input). The three renames change a flag, a config key, a
stdout key and an API name, no SBOM byte.
The writer-side removal is planned as no change of output and is
proved so by the sweep; if it is not byte-identical, an area still
writes an old entry and the removal waits.

## Risks this plan is built around

- **A removal hides a lost record.** Each step's sweep compares the
  tree with its own base. Nothing yet compares the end of step 8 with
  the last release. Gate: one cumulative sweep, `v0.25.2` against the
  release candidate, listing every input that lost every record
  ([release-gates.md](release-gates.md#sweeps); the AGENTS.md rule on a
  ruling that reverses a reading).
- **Removing a reader removes a side effect.** The readers of the old
  comment line also let a fragment replace a generated value, drop a
  superseded `not_measured` entry and point the credential scan at a
  field ([inventory.md](inventory.md#the-old-comment-line)). Ruled
  since (Q1): no old form is read, so the first two effects go with
  the readers (this plan's inference); the test on old-form input is that nothing
  crashes and its notes stay as text, which nothing reads (RG-C4, as changed by
  the owner's ruling of 2026-12-29, [removal.md](removal.md#nothing-reads-0252)).
- **A name freezes by default.** Names "taken, not ruled" or
  "proposed" are in the code and the pages (measured: 100 lines in 36
  pages of this folder, the pages of step 9 left out, hold "not ruled"
  or "provisional"; `grep -rhE`; a line is not a name, and some are
  ruled since). Gate: a ledger
  of every written name with its ruling, signed by the owner (Q6).
- **Step 9 starts late and long.** It waits for six areas. The work
  that needs no area is listed so that it can run now.
