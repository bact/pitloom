---
Created: 2026-12-09
Last-Modified: 2026-12-20
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Late rulings of 2026-12-09

See also: [README.md](README.md) (the claim model),
[reason.md](reason.md), [wiring-step-9/pull-requests.md](wiring-step-9/pull-requests.md),
[wiring-step-9/inventory.md](wiring-step-9/inventory.md),
[wiring-step-7/licences.md](wiring-step-7/licences.md).

These are owner rulings of 2026-12-09 that no other page records yet.
Each is "ruled, not built". The pages they change are reworked in later
pull requests (named per ruling). Other open pull requests edit those
pages now, so the rulings are kept here until then.

## 1. A tool whose version cannot be read

**Question.** The ruled form of a tool is `<name> <version>` (space
form, for example `Tool: licenseid 0.10.1`). What is written when the
version cannot be read (package metadata missing or damaged; seen with a
blank `Version:` line)?

**Facts given.** Rule R9: an entry with `Method: matched` must carry
`Tool`. On `main` two helpers disagree: one omits `Tool`, the other
would print `licenseid==` (a logged bug:
`working-docs/design/known-bugs/licences-and-licenseid.md`). The same
holds for any tool named in a claim (`fickling`, `flit-core`).

**Options.**

- A: the name alone (`Tool: licenseid`).
- B: the name with a placeholder (`licenseid unknown`); against "a
  placeholder is not a claim".
- C: no `Tool`; breaks R9.

With A: one `WARNING:` per tool per run that its version could not be
read and it is written without a version, or silent.

**Owner's words.** "ool with unreadable version: A with one warning"
[sic; the first letter is missing in the owner's message].

**What follows.** `Tool: <name>` alone; one `WARNING:` per tool per run,
through the message catalogue (a code to be chosen by the catalogue
rules; not chosen here). To be built with the single tool helper after
PR 719, or in the licence output change (step 7, row 7.3).

**Not decided.** The catalogue code of the warning.

## 2. The id of a `fields` Annotation that a merge adds

**Question.** Item S1 of `wiring-step-9/inventory.md`: what is the id of
the `fields` Annotation that a merge adds?

**Facts given.** Step 9 Q14 ruled `Annotation-<kind>-<n>` with one
exception, the run record moved in by a merge,
`Annotation-run-<16 hex>`. The code has a third form,
`<root>#VerifiedUsing-<16 hex>`
(`assemble/spdx3/_run_record_write_out.py`; the digest is the first 16
hex of the SHA-256 of the element's id), for the `fields` Annotation
written out when a merge unifies an element two fragments describe under
different run records.

**Options.**

- A: a counter, `Annotation-fields-<n>`, continuing after the highest in
  the merged document (two fragments each bring `-1`, `-2`: renumbering,
  order dependence).
- B: content-derived with the kind in the name,
  `Annotation-fields-<16 hex>`.

**Owner's words.** "b".

**What follows, as put to the owner.** One rule: a record made by a
fresh run is counted (`Annotation-<kind>-<n>`); a record made or moved
by a merge is content-derived (`Annotation-<kind>-<16 hex>`). To be
built in step 9 row 9.4b.

**Not decided.** A check owed before building, stated to the owner: can
one element get two written-out `fields` Annotations in one merge? If
so, the hash must take more than the element's id.

## 3. The wording of the relationship fallback comment

**Question.** Today the comment reads (exact template, in
`src/pitloom/assemble/spdx3/dataset.py`):
`f"Intended relationship role '{relationship_type}' is not available "`
`f"in SPDX 3.0.1; "` `f"upgrade to SPDX 3.1 for native support."`.
The setting has been named `relationship_type` since PR 712. Which word
does the comment use?

**Options.**

- A: "relationship type".
- B: keep "relationship role".

**Owner's words.** "a".

**What follows.** The comment says
`Intended relationship type '<name>' is not available in SPDX 3.0.1; ...`.
The SBOM comment text changes for documents with such a fallback; a
CHANGELOG mention. To be built in the step 9 label pass (row 9.2a).

**Not decided.** Nothing further was said.

**Superseded (2026-12-20).** A later ruling maps `finetunedOn` and
`pretrainedOn` to `trainedOn`, `validatedOn` to `testedOn`, with a comment
that starts with the role (`finetunedOn: SPDX 3.0.1 has no such type;
trainedOn is the nearest true one`); an unknown role is `other` with
`<role>: SPDX 3.0.1 has no such type`. See format gap FG-44.

## 4. `Reason` as a facet of its own

**Question.** The README facet table has five facets (Source, Asserter,
Basis, Method, Change) and lists Basis as "6, closed, with reason
codes". `Reason` has its own question ("Why did a source give nothing,
or less than asked?"), its own vocabulary (registered reason words, each
in one of six classes: `fault`, `limit`, `policy`, `denied`,
`reference`, `unable`; the class written beside it), its own keys
(`Reason`, `Reason-Class`), and is written without a Basis on a source
outcome. Is it a facet?

**Options.**

- A: `Reason` becomes the sixth facet (a row "Reason | Why is a value
  missing or partial? | registered words in six classes | reason.md";
  the Basis row says "6, closed").
- B: it stays under Basis.

**Owner's words.** "a".

**What follows.** Docs only, no SBOM byte: the README facet table and
rule text, `basis.md` (the reason part moves or points to `reason.md`),
the one-page summary, the talk. To be done in one docs pull request
after PRs 715 and 717 merge.

**Folded in, as said to the owner ("I would fold in if A").** The page
text for a source outcome, which sits in `basis.md` today, moves to its
own page or under `reason.md`, since an outcome has no basis. This was
proposed with A and not separately ruled.

**Not decided.** Where exactly the outcome text goes (its own page or
under `reason.md`).

**Done so far (2026-12-09).** [summary.md](summary.md) and
[talk-outline.md](talk-outline.md) show `Reason` as the sixth facet.
**Still to do**, after the open pull requests that edit these pages
merge (README.md: PR 715; basis.md: PR 721; reason.md: PRs 715 and
721): the README facet table gains the `Reason` row and its Basis row
says "6, closed"; the README keys table splits `Basis, Reason`; the
reason part of `basis.md` ("Reason codes") points to `reason.md`; the
section "Outcome of a source" moves out of `basis.md`, with a stub that
keeps the anchor `basis.md#outcome-of-a-source` (about 20 links in this
folder use it).
