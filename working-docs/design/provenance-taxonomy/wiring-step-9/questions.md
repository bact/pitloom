---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: questions for the owner, and what was not checked

See also: [final-switch.md](final-switch.md) (the plan),
[pull-requests.md](pull-requests.md) (which PR each question holds up),
[inventory.md](inventory.md) and [deferred.md](deferred.md) (the
facts, by id), [release-gates.md](release-gates.md),
[flip-rulings.md](../wiring-step-2/flip-rulings.md),
[default-lookup.md](../default-lookup.md),
[questions.md of step 8](../wiring-step-8/questions.md).

Sixteen questions; two are ruled (owner, 2026-12-09): Q1, and Q16,
which was added the same day. The other fourteen are not answered. Rulings of 2026-12-09 on step 8
that this page cites were relayed by the coordinator; they are
recorded since in
[step 8, questions.md](../wiring-step-8/questions.md) and
[questions-7-to-12.md](../wiring-step-8/questions-7-to-12.md);
[deferred.md](deferred.md) lists them. Before each was listed, its words
were searched by `grep` in this folder's pages and the sections found
were read. Blocking ones first; each names the PR it holds up. A
"pick" is this plan's recommendation, not a ruling.

## Q1. Old-form input after the switch

Blocked 9.3b; sets the expected results of 9.0b. Ruled, at the end
of this question; the text up to there is the question as asked.

Nearest rulings: "the first version is neither written nor read"
(2026-12-08, content-facts.md, question 1); "no backward compatibility
is kept for them" (2026-12-08, flip-rulings.md, the markers); O-8
(flip.md): the credential scan reads "the new host only; an old-marker
statement is not read, silently". Against them, older and not
withdrawn: hazard 5 of renames-and-migration.md, "Read the old keys
and values for one release". Ruled since for a conflict record
(owner, 2026-12-09, step 8 Q9 a): a fragment's old
`conflict/1` passes a merge unchanged, with one coded `WARNING:` per
fragment. So this question asks to extend a treatment already ruled
for one record kind to the other old forms. Its answer must also
settle what a merge does today with `fields/1`: it reads it and may
keep the `fields/2` statement in its place
(`assemble/spdx3/_fragments_flip.py`; `docs/fragments.md:64`).

Three inputs a merge can meet:

- a statement of 0.25.x, with a marker under `pitloom.dev`: not read
  today (O-8);
- a statement written by `main` between step 2 and now, never
  released (measured, the run of final-switch.md):
  `{"kind":"fields","legacy":{"originatedBy":{"package":"requests","source":"installed metadata"}},"schema":"https://bact.github.io/pitloom/provenance/fields/2"}`;
- an old comment line, of either
  (`Metadata provenance: version: Version resolved: Build-time
  environment (importlib.metadata)`, measured, the same run).

| Option | What a merge does with the three |
| --- | --- |
| A. Not read, kept as text, said once per fragment | the Annotation and the comment stay as they are; one `WARNING:` per fragment with `[fragment-invalid/provenance]` (the code a `fields/2` statement with an unknown key has today: flip-rulings.md, "Built", (c)); a generated value in such a fragment is no longer replaced by rule, a superseded `not_measured` entry no longer dropped |
| B. Not read, kept, silent | as O-8 does for the credential scan |
| C. Read for one release (hazard 5) | the readers V1 to V5 and C2 to C4 stay; the release ships two parsers |

Pick: A, which is the ruling for `conflict/1` applied to every old
form. The ruling says "not read"; AGENTS.md says no silent
deviation, and a fragment whose provenance is ignored is one. In every
option the credential scan still searches the text of an old line and
statement (gate RG-C4): it looks for secrets, it does not read
provenance.

**Ruled (owner, 2026-12-09, later than the step 8 answers).** The
owner's words: "we don't have to care about old form of provenance annotation".

The owner wrote again the same day:

> "to make things clean and easy and quicker to implement, don't care
> about backward compatilibity [sic] of provenance annotation, nobody use
> it before, to be honest. we can even restart every schema version to 1"

Ruled by those two statements (the points below were first this
session's reading, told to the owner; the second statement, given in
reply, is consistent with them and names none of them one by one):

- No code recognises or reads any old form of a provenance
  annotation: a statement of 0.25.x under the old marker host,
  `fields/1`, `conflict/1`, `enrichment/1`, `unification/1`, the old
  one-line comment forms, and the shapes `main` wrote between steps.
  At a merge they pass as any text Pitloom does not know: kept, not
  read, nothing said about their form.
- So neither A's special `WARNING:` nor C's readers: the old-form
  handling is simply absent (nearest to B). The merge's present
  reading of `fields/1` and its rewrite to `fields/2`
  (`assemble/spdx3/_fragments_flip.py`, `docs/fragments.md:64`, from
  PR 694) is removed in step 9.
- Hazard 5 of renames-and-migration.md ("Read the old keys and values
  for one release") is withdrawn.
- The generic checks of a statement under the **new** marker stay as
  built (an unknown key gives `fragment-invalid/provenance`): that is
  validation of the current form, not old-form handling.
- It supersedes the second half of step 8's Q9 a, ruled earlier the
  same day: an old `conflict/1` still passes a merge unchanged, with
  **no** coded `WARNING:` per fragment
  ([questions-7-to-12.md](../wiring-step-8/questions-7-to-12.md)).

Not ruled: whether `loom fragment validate` says anything about an
old-marker statement. Not built: the readers V1 to V5 and C2 to C4
exist until 9.3b.

## Q2. The file-header and loom-library writers

Blocks 9.1a, and through it the removal.

Facts (inventory U1 to U4, read). On no step page (`grep`): a file's
`file_type`, `content_type` and `file_contributors`
(`assemble/spdx3/_document_files.py:174-203`), and the loom library's
caller entry and `hyperparameters.<key>` (`_loom_caller.py:125-147`,
`:190`). Not an orphan: `copyright_text` (`:155-166`) is step 7's
field, "wired in PR 7.1 as any writer" (step 7, licences.md:102), and
step 7 says its "copyright writers were not inventoried" (step 7,
questions.md:378). Real, measured:

```text
Metadata provenance: copyright_text: Source: src/sampleproject_setuptools/__init__.py | Field: SPDX-FileCopyrightText
```

| Point | Options | Pick |
| --- | --- | --- |
| a. U2 to U4 | A. step 9 wires them: 9.1a (output-neutral), 9.1b (the change); B. each goes to the nearest area (file headers to step 4 or 7, the loom library to step 3); C. they keep the old form, against the step table | A: the areas' plans, being built, are not reopened |
| b. U1 | A. PR 7.1 inventories and wires the file writer with its other copyright writers, as its plan says; B. 9.1a wires it with U2 and U3, which share its lines | A, and 9.1a takes it only if 7.1 says it will not |
| c. The kind of an entry read from a file's own header, on that file's element | A. `artifact-content`: "The bytes of the one file the element *is*: its header, its embedded metadata, its content" (source.md:60); B. `package-file`, whose row lists "a source file's header tags" among its labels today (source.md:59) | A for U1 to U3, as the definition decides and each entry sits on the file's own `software_File` (read: `_document_files.py:155-203`); B's label then holds only where a package's claim is read from a file's header. The two rows of source.md pull apart: to confirm |
| d. A content type by method | detected by content: `matched`, `content-type`, kind as c; guessed from the extension: `synthesized`, `file-extension` (method.md:147, `:158`), kind `artifact-name` (source.md: "The described file's name"); set in `[tool.pitloom]`: `Kind: config`, `Asserter: sbom-author` (README.md, "Worked examples", the last row, an example, not a rule) | as listed; proposed, none ruled |

## Q3. The enrichment skill's marker lines

Blocks 9.2a.

Ruled since (owner, 2026-12-09, step 8 Q7): the
enrichment record Pitloom writes, `enrichment/2`, has the shape of a
`fields` statement, a `field` map of claim records, with no `before`,
no `role` and no list of changes. That rules the record; the lines an
agent writes by hand are still open, and point a below follows the
same shape.

Facts (read): the skill tells an agent to write, in a fragment's
`comment`, `Source: <agent> (<vendor>) | Role: inferred | Date: <date>`,
or `Source: AI agent | Role: inferred`, or `Source: SBOM author | Role:
sbomAuthorSupplied | Date: <date>`, and for an override `... |
Overrides: <value> | Reason: <why>` (`skills/sbom-enrich/SKILL.md:83-87`;
`references/provenance-roles.md:20-74`). No code in `src` reads `role`
from a comment (`grep '"role"'`: conflict candidates and config keys
only), so hazard 5's "must still be read (as `Asserter: ai-agent`)"
names a reader that does not exist. README.md's worked example gives
the new form: `Source: README.md | Kind: card | Asserter: ai-agent |
Tool: <agent> <version> | Basis: inferred`.

| Point | Options | Pick |
| --- | --- | --- |
| a. The line | A. a claim string as README.md shows, the source being what the agent read; B. the old line kept, as free text | A |
| b. `Date` | no claim key holds a date. A. dropped (the fragment's `creationInfo` has `created`); B. a new key | A |
| c. `Overrides: ... \| Reason: ...` | `Reason` now means why a source gave nothing (reason.md). A. `Note:` text until the skill reads conflict records (step 8, Q11); B. a `Rule` word | A |
| d. Who checks the line | A. `loom fragment validate` reports a claim string in a fragment that does not read (a new check); B. nobody, as today | A, as a `WARNING:`, if cheap; else B and a roadmap item |
| e. An agent's name | `Tool: <agent> <version>`; `Asserter: ai-agent` with no tool when unknown | as README.md |

## Q4. What is published at the marker and term addresses

Blocks 9.0c, 9.5a, 9.6.

Facts: ruled (2026-12-08) that the schema files "can be published"
under `https://bact.github.io/pitloom/` and that a term is
`.../provenance/terms/<term>`. Measured: no schema file exists in the
repository. Read: `site_url` is `https://bact.github.io/pitloom/`
(`mkdocs.yml:7`); a marker has no file extension
(`.../provenance/fields/2`).

| Option | At `.../provenance/fields/2` | At `.../provenance/terms/measured` |
| --- | --- | --- |
| A. A page per marker that links a generated JSON Schema beside it; one generated page per term | a page; `.../fields/2/schema.json` | a page with the definition, the decision question, an example, the mappings |
| B. Pages only, written by hand | a page | one page for all terms; a term's address does not resolve on its own |
| C. Names only | nothing resolves | nothing resolves |

Pick: A, generated from `core/claim` with a `--check`, so that the
page cannot drift from the code. Not checked: that MkDocs serves a
page at exactly the marker's address, with or without a final `/`.

## Q5. What an addition does to a marker's version after the release

Blocks gate RG-S3; left for this step by flip-rulings.md ("asked at the
last step").

Facts: rule 10 forbids a rename or reuse, so only additions can come.
Read: today a run record with an unknown setting, and a `fields/2`
statement with an unknown key, are refused by the merge
(flip-rulings.md, "Built", (a) and (c)).

| Option | A release later adds the setting `hub_file_timeout` |
| --- | --- |
| A. The version stays for any addition; a reader skips what it does not know | the older Pitloom must already skip an unknown setting, word or key: the check is loosened before this release |
| B. Any addition is a new version (`run/2`) | the older Pitloom does not read `run/2` at all: every default of that fragment is lost to it |
| C. A new setting or closed-list word keeps the version (skipped with one `INFO:`, the record adopted); a new or changed key is a new version | the check is loosened for settings and words only |

Pick: C. A setting is added by nearly every area (measured from the
rulings: 4 after step 2, more in steps 3, 5 and 6), a key rarely.

## Q6. The sign-off on names, and how much of rule 5 the release needs

Blocks gates RG-N2 and RG-N3, and so the tag.

Facts: every written name freezes at this release (rule 10). Names
"taken, not ruled" exist ([deferred.md](deferred.md#proposed-names-still-not-ruled-as-found)).
Rule 5 of README.md asks, "before the taxonomy is final", a decision
question, an example and a mapping for each term, and lists four
vocabularies where they are missing.

| Point | Options | Pick |
| --- | --- | --- |
| a. The sign-off | A. one generated ledger, each name with its ruling or "taken"; the owner rules the taken ones in one pass; B. each asked on its own page | A |
| b. Rule 5 | A. a definition for every term is a gate; the decision question, example and mapping come after, as they add nothing a release freezes; B. all four are a gate | A |

## Q7. The document id seeded from typed facts only

Blocks 9.4a.

Facts: ruled 2026-11-28 (hazard 1, step (b)): "built in the code
stage", ids "change once, in the release of the code stage". Read:
`compute_doc_uuid` still takes a seed text
(`core/models.py:164-202`). No step page plans (b). Ruled since
(2026-12-08, step 4, Q4): the `"unknown"` version "that feeds the
document id stays".

Options: A. in step 9, before the release (ids move once, with the
release that already moves the provenance); B. after the release (ids
move in a second release). Pick: A, as ruled. Asked with it: does the
seed of a library caller who set the `locked_dependencies` provenance
text by hand stop counting, as (b) says ("whoever wrote the text")?
Pick: yes.

## Q8. The open points of the run record and the lookup

Blocks gate RG-N5; some block 9.5b.

P1 to P12 of [deferred.md](deferred.md#open-points-no-step-holds).
Step 8's Q6 is ruled since (owner, 2026-12-09): an
element lies in at most one run-record scope, and in two differing
scopes its entries are written out, with an `INFO:` line. This plan
reads no P point as answered by it; P9's pick below follows its
manner. Picks, each one line:

| Point | Pick |
| --- | --- |
| P1, no run record from the loom library | its fragment gets a run record on a document element of its own, or its measured hash gets its own entry; the second is smaller and needs no new element: pick the entry |
| P2, a merge's record lists settings it did not use | keep (O-5: "listed all the same, with what was in force") |
| P3, no bound on a scope's `element` list | no cap on what is written (a cap bounds reading, never reporting); a `WARNING:` over a size, not now |
| P4, a stated number over the limit with no entry | an entry `not-measured`, `over-size-number-limit`, as a measured one has |
| P5 to P8, the checks per default | fixed in the PR that adds the second default (5.2 or 6.2); a gate here that they are |
| P9, a fold that changes another field | with the second default, as P5; the element's entry for that field is written out, as Q6 of step 8 rules for two scopes |
| P10, per field or per value | per field, except where a ruling says per value (the hash, RR-8) |
| P11, P12, the comment line and the consumer's lookup | the user page says it (gate RG-D2); no code |

## Q9. The release: its number, and what comes before the tag

Does not block a PR; blocks 9.7's list.

Facts (read): six catalogue lines say `since="0.26.0"`; the version is
`0.25.2` (`src/pitloom/__about__.py:8`). The roadmap puts the mutation
backfill after "the provenance taxonomy code stage lands".

| Point | Options | Pick |
| --- | --- | --- |
| a. The number | 0.26.0; another | 0.26.0 |
| b. The mutation backfill | A. after the tag, as its own work, with gate RG-R3 (the frozen modules only) before it; B. all of it before the tag | A |
| c. A release candidate on PyPI first | A. none (private alpha); B. `0.26.0rc1` | A |

## Q10. Renames outside the SBOM: when, and which flags beyond the ruled one

Does not block a PR; decides whether 9.2c is before the tag.

Ruled 2026-11-23 (renames-and-migration.md:41-47, "the three words
stand"): `DatasetReference.role` becomes `relationship_type`, the
fragment key `role` (`ROLE=`) becomes `describes`, and
`--content-type-method` becomes `--content-type-detector`. No step
holds them (inventory X1 to X3). Ruled 2026-12-08 (RR-7): a flag "may
later be renamed to match its setting's name"; "not decided per flag
yet".

| Point | Options | Pick |
| --- | --- | --- |
| a. The three ruled renames | A. in this release (9.2c), while the release already changes what a user reads; B. a later release | A: they are ruled, and "the project keeps no backward compatibility yet" (the same page) |
| b. The flags with no ruling, as `--max-dataset-hash-bytes` beside the setting `dataset_hash_size` | A. none in this release, filed on the roadmap; B. renamed now | A: a flag is no term of the SBOM, and B costs the option matrix and every skill that names a flag |

## Q11. "After step 9": after the release?

Does not block. "High signal" for `minimal` is "decided after step 9"
(2026-12-09). This plan reads it as after the release: the release
ships the amended R-3 rule (an area may keep more, never fewer).
Options: A. so; B. decided inside step 9. Pick: A. The detail level
is a setting, not a term; changing what it keeps later renames
nothing.

## Q12. The reason classes

Does not block. The six class names are "provisional"
(handover-0-25-2.md); a class is not written in the SBOM. Options:
A. the classes stay off the term pages and out of the ledger, free to
change; B. settled and published now. Pick: A.

## Q13. A `|` in a value, without loss

Blocks 9.2b.

Ruled (owner, 2026-12-09, step 8 Q3): a conflict record's candidates are sanitised exactly as
claims are, `|` becoming `/`, stated as a loss; lossless handling is
an open point for step 9. Its design is not ruled: every row below is
this plan's proposal. Read: `sanitize_provenance_text` writes `|` as
`/` (`core/provenance.py:215`) for the string and for the JSON record
(`core/claim/_string.py:275`, `:289`). Step 8's page probed it:
`MIT | Apache` gives `MIT / Apache`.

| Point | Options | Pick |
| --- | --- | --- |
| a. The JSON record | A. the value as read: a pipe separates nothing there (display controls still escaped); B. as today, `/` | A |
| b. The one-line form | A. the six characters `\u007c`, in the style the comment writer already uses for `;`, CR and LF (`core/provenance.py:134-141`); B. a backslash before the pipe; C. the percent form `%7C` | A: one escape style, one unescape |
| c. A literal `\u007c` in a value | the backslash is escaped first, or the two read alike; how the comment writer treats a literal `\u003b` today was not read | to settle in the PR, with a test |
| d. Scope | every value of a claim and of a candidate, labels and locations too; or `Value` and `Written` only | every value: one rule |
| e. The sanitiser | `sanitize_provenance_text` is called by the claim printer (`_string.py:275`, `:289`) as well as by the old builders, so it does not go with them: 9.2b changes it, or gives the claim printer its own and lets the old one go in 9.3a | its own for the claim form, in `core/claim` |

## Q14. The ids of the records: the order of the two id changes

Blocks 9.4b.

Ruled (owner, 2026-12-09, step 8 Q4): every record
kind takes `Annotation-<kind>-<n>`, one counter per kind, the word
being the record's `kind`; conflict records move in step 8 (8.2), all
other kinds together in one step 9 PR. Facts: inventory X4.

| Point | Options | Pick |
| --- | --- | --- |
| a. Beside the document id seed (Q7) | A. two PRs, 9.4a and 9.4b, merged back to back, one sweep report of moved ids; B. one PR for both | A: the ruling names one PR for the record ids, and the seed moves every id of some documents, a different proof |
| b. Artifact metadata | its `kind` is `artifact-metadata` (`_provenance_artifact_metadata.py:88`): `Annotation-artifact-metadata-<n>`; or a one-word form | the `kind` as it is, as the ruling says |
| c. A run record moved onto a merged document, today `RunRecord-<16 hex>` (`_run_record_merge.py:18`) | `Annotation-run-<16 hex>`; or left | `Annotation-run-<16 hex>`: the hash keeps equal records one element |
| d. The Annotation the loom library mints (`_loom_dataset.py:214`) | by its record's kind | which record it is was not read |

## Q15. The three hash comments that are not provenance

Does not block. Step 8's plan leaves them to "step 9 and the areas"
(conflicts.md:336-338); content-facts.md lists them ("Also found") and
says the legacy mapping has "no family for the hash comment texts".
Real (read, `_loom_dataset_keys.py:75-79`): `SHA-256 Merkle root over
... (path and content) in ...`, with `; Git LFS pointer oid for ...;
content not read` when files are pointers. Options: A. they stay as
they are, free text on the hash, described on the user page; B. each
becomes a claim (a technique for a Merkle root, `pointer-oid` for the
pointer). Pick: A for the release; the pointer case is already said
by the element's `verified_using` claim (W6, W7), and a Merkle
technique is a new term better ruled on its own.

## Q16. Every marker restarts at version 1: when

Blocked 9.4c. The owner's words (2026-12-09, quoted in full under Q1)
end: "we can even restart every schema version to 1". That was a
permission; the timing was asked here and is ruled, at the end of
this question.

Facts (read on `main` at 75c83e99, the unification line again at
2ddbabf4): the markers sit behind constants
([inventory.md](inventory.md#schema-markers), M8). Under the present
host are written or defined `fields/2` (and `fields/1`, read only),
`run/1`, `conflict/1` and `conflict/2`, `unification/2`,
`enrichment/1`, `artifact-metadata/2`; the comment line is
`Metadata provenance/2:`. Step 8 plans `enrichment/2` and
`artifact-metadata/3`. After Q1 no code reads an older number.

| Option | Example |
| --- | --- |
| A. One mechanical PR in step 9 (9.4c) sets every marker to 1: `fields/1`, `conflict/1`, `unification/1`, `enrichment/1`, `artifact-metadata/1`, `run/1` (already 1), and the comment lines `Metadata provenance/1:`, `Source outcome/1:` (as planned, already 1). In-flight PRs keep the numbers they have until then | an SBOM of the release holds only version 1 markers |
| B. Each PR that changes a record writes version 1 at once | `conflict/1` in 8.2a: the same marker as today's old record while both are on `main` |
| C. The numbers stay as built | the first release of the claim model writes `fields/2` and `artifact-metadata/3` with no version 1 published |

Pick: A, placed beside the id PRs (9.4a, 9.4b) so that the forms
change once, and after 9.3b, so that no reader of the old `fields/1`
is left to take the new `fields/1` for it (the order is this plan's,
not ruled). To verify in the PR, not asserted here: that no version 1
marker under the present host, and no comment prefix, equals a form
0.25.x released (0.25.x wrote under the old host `pitloom.dev`). Q5
(what an addition does to a version after the release) is unchanged.
The `/2` and `/3` spellings on the pages stay: they say what is built
or planned until 9.4c.

**Ruled (owner, 2026-12-09): A.** The owner's words: "restart timing
A". Every marker and comment-line kind goes to version 1 in one
mechanical step 9 PR (9.4c), placed with the other id changes;
in-flight PRs keep the numbers they have until then. Not chosen: B,
C. Not ruled, this plan's own: the order after 9.3b. Not built.

## Settled by a page (no question)

| Point | Ruling |
| --- | --- |
| The `/2` in the comment prefix stays | flip-rulings.md, the read side (2026-12-08): the prefix marks the form |
| `pitloom/1` is refused; `pitloom/2` is the one encoder | O-10 |
| The `legacy` map and the first version go | content-facts.md, question 1; flip-rulings.md (2026-12-08) |
| The term namespace's address | M-2 (2026-12-08) |
| Names are singular snake_case; values kebab-case | step 5, questions.md, "Names are singular" (2026-12-09); flip-rulings.md; O-14 |
| Three names that only shared a word are renamed | renames-and-migration.md:41-47 (2026-11-23); Q10 asks only when |
| Record ids are `Annotation-<kind>-<n>`; slot words are Pitloom's own; a candidate's pipe is written `/` for now | owner, 2026-12-09, step 8 Q4, Q2 g, Q3 (its questions.md) |
| The taxonomy leads, a message is reworded to fit it | renames-and-migration.md, hazard 17 (2026-11-28) |
| A unification is step 8's | the step table; conflicts.md of step 8 |
| The message code `over-cap` stays, with variants | O-9, O-12 |

## Not checked

- **Nothing was built or run but one project SBOM** (one fixture, one
  run). No model, wheel, environment, merge, Hub, Git or PyPI run; the
  counts of entries under `legacy` are that one SBOM's.
- **No network. macOS only.** No Windows or Linux run; no Windows dry
  run of the proposed tests.
- **Tests**: counted by `grep`, not read; which assertion pins which
  form is not known. `tests/fixtures` was not searched at all (golden
  files there may hold old forms); the hostile folder was not opened.
- **Counts of lines are not counts of sites**: a docstring that names
  a function is counted. Line numbers are of 75c83e99 and move with
  every merge.
- **"No step page names it"** rests on `grep` for file names and
  method words; a page that plans a writer under another name would be
  missed (U2 to U4, K2, N6, G1, X1 to X5); a review found one such
  miss in the first draft (U1, step 7's field).
- **The plans of steps 3 to 7** were read in part: their PR tables,
  the passages a search found, the "Left out" sections. Their
  questions pages were not read whole, so a deferral worded otherwise
  may be missing from [deferred.md](deferred.md).
- **Branches not on `main`** (2.4, 3.2, 4.2, 5.2, the step 8 answers)
  were not read; an item listed here may already be gone there.
- **The rulings of 2026-12-09 on step 8** (Q1 to Q6 as cited) reached
  this session as relayed messages; step 8's questions pages hold
  them since.
- **X1 to X5**: the surfaces of the three renames were found by `grep`
  for the old names, not read; the count of `generate_spdx_id` sites
  may miss a call; two of the three hash comments were not located.
- **The credential scan** on an old-form line once its prefix is no
  longer parsed (gate RG-C4): not traced whether the whole comment is
  searched as text.
- **MkDocs**: whether a page can sit at a marker's exact address; how
  `docs.yml` builds; whether a JSON Schema validator is already a test
  dependency.
- **The enrichment skill**: read by `grep` hits, not in full; no
  fragment was written by following it.
- **`docs/`**: found by pattern; pages that describe the old form in
  prose with none of the patterns are missed.
- **The cumulative sweep's cost** on the shared machine, and whether
  `v0.25.2` still runs in the current `.venv`.
- No second session checked these numbers; each was run once.
