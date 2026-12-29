---
Created: 2026-12-09
Last-Modified: 2026-12-24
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

Nineteen questions. Ruled (owner, 2026-12-09): Q1 to Q16
(Q1 and Q16 first, Q2 to Q15 later the same day; Q12 by an option the
owner opened beyond the page's two), then Q17 and Q18, which the ruling
on Q12 added the same day. Q19, added by the review of the schema
generator (9.0c), is ruled (owner, 2026-12-21): B.
Nothing ruled here is built but the rows marked built in
[pull-requests.md](pull-requests.md) (9.0a, 9.0c, 9.2c). The questions of this page are split over
three files: Q1 to Q6 here, [Q7 to Q11](questions-7-to-11.md), and
[Q12 to Q19](questions-12-to-18.md) with what was not checked.
Rulings of 2026-12-09 on step 8
that this page cites were relayed by the coordinator; they are
recorded since in
[step 8, questions.md](../wiring-step-8/questions.md) and
[questions-7-to-12.md](../wiring-step-8/questions-7-to-12.md);
[deferred.md](deferred.md) lists them. Before each was listed, its words
were searched by `grep` in this folder's pages and the sections found
were read. Blocking ones first; each names the PR it holds up. A
"pick" is this plan's recommendation, not a ruling; a "Ruled" paragraph
under a question is the owner's, and says which options were not chosen.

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
  today (O-8; changed 2026-12-24: the credential scan reads it);
- a statement written by `main` between step 2 and now, never
  released (measured, the run of final-switch.md):
  `{"kind":"fields","legacy":{"originatedBy":{"package":"requests","source":"installed metadata"}},"schema":"https://bact.github.io/pitloom/provenance/fields/2"}`;
- an old comment line, of either
  (`Metadata provenance: version: Version resolved: Build-time
  environment (importlib.metadata)`, measured, the same run).

| Option | What a merge does with the three |
| --- | --- |
| A. Not read, kept as text, said once per fragment | the Annotation and the comment stay as they are; one `WARNING:` per fragment with `[fragment-invalid/provenance]` (the code a `fields/2` statement with an unknown key has today: flip-rulings.md, "Built", (c)); a generated value in such a fragment is no longer replaced by rule, a superseded `not_measured` entry no longer dropped |
| B. Not read, kept, silent | as O-8 did for the credential scan, until changed |
| C. Read for one release (hazard 5) | the readers V1 to V5 and C2 to C4 stay; the release ships two parsers |

Pick: A, which is the ruling for `conflict/1` applied to every old
form. The ruling says "not read"; AGENTS.md says no silent
deviation, and a fragment whose provenance is ignored is one. In every
option the credential scan still searches the text of an old line and
statement (gate RG-C4): it looks for secrets, it does not read
provenance. (Not since 2026-12-29: it reads an old one as any other text,
[removal.md](removal.md#nothing-reads-0252).)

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

Blocks 9.1a, and through it the removal. Ruled, at the end of this
question; the text up to there is the question as asked.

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

**Ruled (owner, 2026-12-09): "accept"**, all four points as the picks
stand. Not chosen: B and C of a; B of b, as the rule (9.1a takes U1 only
if 7.1 does not); B of c.

- a. Step 9 wires `file_type`, `content_type`, `file_contributors` and
  the loom library's caller entry and `hyperparameters.<key>`: one
  output-neutral PR (9.1a), one output change (9.1b).
- b. File-header `copyright_text` (U1) is step 7's (PR 7.1); step 9
  takes it only if 7.1 does not.
- c. An entry read from a file's own header, for that file's own
  element, has kind `artifact-content`; `package-file` only where a
  package's claim is read from a file's header. This settles the
  overlap of the two rows of [source.md](../source.md) (the rule is
  added there, rule 10).
- d. A content type detected from content: method `matched`. Guessed
  from the extension: `synthesized`, kind `artifact-name`. Set in
  config: kind `config`, asserter `sbom-author`.

Not ruled: the spelling of the technique words and the exact keys of
the printed lines (`content-type`, `file-extension`), which this page
took from method.md. Not built.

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

**Ruled (owner, 2026-12-09): "accept"**, all five points as the picks
stand. Not chosen: B of a, b and d; B of c (a `Rule` word).

- a. The line an agent writes is a claim string in the new form, the
  source being what the agent read, with `Asserter: ai-agent`.
- b. `Date` is dropped: the fragment's `creationInfo.created` holds it.
- c. The agent's why goes in `Note:`. There is no `Overrides` and no
  `Reason` in the line: when a fragment's value differs from the base,
  the merge itself writes the conflict record (step 8, Q5 and Q9 b).
- d. `loom fragment validate` warns on a claim string it cannot read,
  if that is cheap; otherwise it is a roadmap item. (The "if cheap" is
  the owner's; whether it is cheap is not checked.)
- e. `Tool: <agent> <version>`; `Asserter: ai-agent` alone when the
  agent is not known.

Built: the skill and the check (`loom fragment validate`, code
`fragment-invalid/claim-string`).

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

**Ruled (owner, 2026-12-09): A.** The owner's words: "A - i think there
are existing tools that can help us on that as well. for example
https://github.com/coveooss/json-schema-for-humans or there can be
better tools. we can also use existing json schema validator or linter
too." So: a page per marker, with a generated JSON Schema beside it,
and a page per term, with a `--check`. Not chosen: B, C. Read from the
words, not further ruled: existing tools are to be evaluated before a
generator is written. This plan's reading of that (not ruled): measure
one tool on one real schema first, and keep any such tool a docs-only
dependency (a new dependency: asked first, AGENTS.md "Boundaries").
Whether a JSON Schema validator joins the tests (gate RG-S2) follows
that evaluation. Not built; the tool named is the owner's example, not
a choice.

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

**Ruled (owner, 2026-12-09): C.** After the release a new setting or
closed-list word keeps the schema version: an older reader skips it
with one `INFO:`, and the record is still used. A new or changed key is
a new version. This release must ship that skipping (so the check of
the merge is loosened for settings and words before the tag; flip-rulings
"Built", (a) and (c), is what changes). Not chosen: A, B. Built for a
setting (slice 4a of [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md))
and, in the generated schemas, for a word (slice 12a); not for a word in
the merge (slice 12b).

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

**Ruled (owner, 2026-12-09): "your pick"**, so the picks stand. a. One
generated ledger of every written name, with its ruling or "taken"; the
owner rules the taken ones in one pass. b. A definition for every term
gates the release; the decision question, the example and the mapping
come after, on the roadmap with an owner, not dropped. Not chosen: B of
each. The ledger includes the reason classes since Q12. Not built.
