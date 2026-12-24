---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflict record of a merge, as built

See also: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (slice
7b, first site), [questions.md](questions.md) (Q5 A),
[questions-7-to-12.md](questions-7-to-12.md) (Q9 b),
[metadata-conflicts-as-built.md](metadata-conflicts-as-built.md) (the records a
build makes) and, for users, `docs/fragments.md` ("A field two files state
differently").

Built 2026-12-24 (PR 8.4, `fragment-conflict` alone). Where two documents of a
merge state a field of one element differently, the value written stays
today's, with today's `WARNING:`, and the element gets a `conflict/2` record.

## Code

| Module (`assemble/spdx3/`) | What it does |
| --- | --- |
| `_fragments_props.py` | tells the fold (`PropertyFold`) of each value taken (`filled`) and each dropped (`differs`) |
| `_fragments_conflicts.py` | `MergeConflicts`: which document gave each value, the candidates, the records written at the end, the join at a re-merge |
| `_fragments_candidates.py` | the candidates of one record, each value once; which one is `selected` |
| `_fragments_stated.py` | one candidate: the field's name, the value as text, the document's own claim |
| `_fragments_model_names.py`, `_fragments_generated.py` | tell it of a base model's name, and of a generated value replaced |
| `core/claim/_check_conflict.py` | a value nobody is known to state is allowed in a merge's record |

## Rules

- **The rule.** `source-order` when the value of the document merged into
  stands, or the fragment configured first; `tie-break` when a file of
  `loom merge` stands over another. It is in the record's `rule` map alone: the
  candidate prints its claim as its own SBOM states it, and no provenance entry
  of the element is edited.
- **Whose claim.** A candidate has its document's claim of the field when that
  document has exactly one, whole, and of that value; claims are read from the
  document's own comment and Annotations, before the merge joins them.
- **What is no candidate.** `UNKNOWN`, `NOASSERTION`, `noAssertion`, and a
  value its document marks as a stand-in. When the element keeps one of these,
  nothing is `selected` and no rule is named. Fewer than two candidates: no
  record.
- **No conflict.** Lists (a union), comments (joined), an empty value, the same
  JSON spelt differently, two paths one of which ends in the other, and a base
  model's name or generated value that the fragments agree to replace.
- **Masking** is the exporter's, as for every conflict record. At a re-merge a
  value is the same as its masked form, so a file with the credential and the
  merged SBOM without it are one candidate.
- **When.** The records are written last, after the relationships and the run
  records fold: a record of an element the merge dropped would dangle, and two
  relationships that fold would leave two. Each is settled against the value
  the element then has, so a held record follows a generated value replaced.
- **One record.** A record is the merge's when a candidate names a `fragment`.
  Such records of one element and field are joined. Of two candidates of one
  value the document merged into goes first, then one with a claim, then one
  held, so a value keeps the name of the file it first came from. When one held record
  already has every value and selects the element's, that Annotation stays as
  it is, id included; else a new one replaces them. References to a dropped one
  point at the one kept.

## Taken, owner to confirm

1. **A side with no claim.** Its candidate has a value and, of a fragment, the
   file as `source` with `kind: fragment`; no `asserter` and no `basis`, as
   [asserter.md](../asserter.md), rule 7, assumes none. Only a merge's record
   may hold one; the check and the schema refuse it elsewhere. The other
   choices were to write no record (most fragments written by hand have no
   claim) or to make up an asserter.
2. **Joining at a re-merge**, above, in place of one record per run. The rule
   of an earlier run is lost when its record is joined.
3. **The field's name** is that of the provenance entry of the property, else
   the property's name in snake_case; one record for each key of
   `ai_hyperparameter` (`hyperparameter.<key>`) and `ai_metric`
   (`metric.<key>`).
4. **A build's record is never touched**, so after a merge it can select
   another value than the element has; the merge's own record is the current
   one, and the user page says so.

## Known limits

- At `detail = "minimal"` a project's SBOM states no claim for its own name or
  version, so the project's candidate has none either.
- A masked URL and one with another credential are one candidate at a re-merge:
  the merged SBOM no longer tells them apart.
- A credential in the key of an `ai_hyperparameter` entry is masked in the SBOM
  too, so at a re-merge with the first file the element has two entries, and
  two records.
- The widest line of the generated schemas is 140 characters, from 130:
  `conflict-2.schema.json` is under 500 lines only so.
