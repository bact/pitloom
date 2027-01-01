---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflict record of a merge, as built

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [steps-8-and-9-remaining.md](../../../design/provenance-taxonomy/steps-8-and-9-remaining.md) (slice
7b, first site), [questions.md](../../../design/provenance-taxonomy/wiring-step-8/questions.md) (Q5 A),
[questions-7-to-12.md](../../../design/provenance-taxonomy/wiring-step-8/questions-7-to-12.md) (Q9 b),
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
| `_fragments_renamed.py` | the id an element has now, for a held record's value that names it |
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
  document's own comment and Annotations, before the merge joins them. A
  document that holds a merge's record of the field has the claims of several
  files, few with a value, so its record alone says whose the value is.
- **What is no candidate.** `UNKNOWN`, `NOASSERTION`, `noAssertion`, of a
  dataset also `unknown` and `N/A` in any case (the words of
  `core/value_strength.py`: elsewhere `N/A` is a value), and a value its
  document marks as a stand-in. When the element keeps one of these,
  nothing is `selected` and no rule is named. Fewer than two candidates: no
  record.
- **No conflict.** Lists (a union), comments (joined), an empty value, the same
  JSON spelt differently, two paths one of which ends in the other, and a base
  model's name or generated value that the fragments agree to replace.
- **Masking** is the exporter's, as for every conflict record. At a re-merge a
  value is the same as its masked form, so a file with the credential and the
  merged SBOM without it are one candidate. That candidate takes the value with
  the credential, for the exporter to mask it wherever the SBOM has it, also
  when the element has the mask: the record is then written anew. The
  candidates of one held record stay apart, though two may be masked alike:
  joined, they would be no conflict, and the credential would come back.
- **A name's depth.** `x/p` and `p` are one name. Where the element has another
  depth of a held candidate's, the candidate of who gave it that name takes its
  place: the held one's file does not state it. Where nobody claims the
  element's (`UNKNOWN` beside `x/UNKNOWN`), nothing is `selected`.
- **An element's id** as a value (`supplied_by`, a relationship's `from`) is
  the one the element has now, in a held record too.
- **When.** The records are written last, after the relationships and the run
  records fold: a record of an element the merge dropped would dangle, and two
  relationships that fold would leave two. Each is settled against the value
  the element then has, so a held record follows a generated value replaced.
- **One record.** A record is the merge's when a candidate names a `fragment`
  and its field is neither `license` nor one that holds a list, whose slots
  take several values and which no merge writes: those stay as they are.
  Such records of one element and field are joined. Of two candidates of one
  value the document merged into goes first, then one with a claim, then one
  held, so a value keeps the name of the file it first came from. When one held
  record already has every value and selects the element's, that Annotation
  stays as it is, id included; else a new one replaces them. References to a
  dropped one point at the one kept.
- **Cost.** Linear in what the fragments state: a document's claims, a value's
  mask and JSON, a property's entries and the numbers of the ids are each gone
  through once.

## Taken, owner to confirm

1. **A side with no claim.** Its candidate has a value and, of a fragment, the
   file as `source` with `kind: fragment`; no `asserter` and no `basis`, as
   [asserter.md](../../../design/provenance-taxonomy/asserter.md), rule 7, assumes none. Only a merge's record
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
- A dropped placeholder's claim (`UNKNOWN`, of an `originator`) joins the
  element's, and a merge of that SBOM reads it as the claim of the value that
  was kept: no record says otherwise, as there was no conflict. So does the
  claim, without a value, of a name at another depth.
- A held record's `grade`, `no_conclusion`, `reason` of the candidate now
  `selected` and earlier `rule` are lost when it is joined.
- A record edited by hand to disagree with its element, or to state two
  credentials of one file, can be left as it is: joined, it would break a rule.
- A masked URL and one with another credential are one candidate at a re-merge
  (that of the same file when its name is the same): the merged SBOM no longer
  tells them apart. Two of one file that differ in the credential alone are one
  candidate from the start.
- A credential in the key of an `ai_hyperparameter` entry is masked in the SBOM
  too, so at a re-merge with the first file the element has two entries, and
  two records.
- The widest line of the generated schemas is 140 characters, from 130:
  `conflict-2.schema.json` is under 500 lines only so.
