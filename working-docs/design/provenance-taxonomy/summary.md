---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Provenance taxonomy on one page

See also: [README.md](README.md) (the full model: rules, keys, examples),
[talk-outline.md](talk-outline.md) (the 12-minute talk).

## Why, and what it is

Writing an SBOM is deciding under imperfect input: information missing,
sources competing or in conflict, files too big or unsafe to read. A
reader needs the source, the decision, its rule, and why nothing was got.
A **claim** is one value recorded for one field of one element. Its
provenance says who says this value, from what, how, and how sure. In
SPDX 3 a claim is written, by default in both forms, in an
`Annotation` that holds a JSON statement with a versioned `schema`
(`fields/1`), and as one line `Key: value | Key: value` in the
element's `comment` (`Metadata provenance/1:`). It is the provenance
of a value, not the lineage of an artefact.

## Structure

Six facets; each answers one question with one vocabulary. `Reason` is
the sixth (ruled 2026-12-09,
[rulings-2026-12-09-late.md](rulings-2026-12-09-late.md), item 4).

| Facet: keys | Holds | Values | Question |
| --- | --- | --- | --- |
| Source: `Source`, `Kind` | what Pitloom read | a label; 19 kinds (`manifest`, `registry`, `config`, ...; `companion-file` final 2026-12-17, no writer yet) | Where was it read? |
| Asserter: `Asserter` | whose statement it is | 5: `originator`, `sbom-tool`, `sbom-author`, `other-party`, `ai-agent` | Who brought it in? |
| Basis: `Basis` | how the asserter knows it | 6: `declared`, `measured`, `detected`, `inferred`, `lower-bound`, `not-measured` | How is it known? |
| Method: `Method`, `Technique`, `Tool` | what Pitloom did | 5 classes: `read`, `parsed`, `matched`, `derived`, `synthesized`; registered techniques | What did the tool do? |
| Change: `Change` | how the written value differs | 6: `form`, `respelled`, `expanded`, `cut`, `escaped`, `split` | Is it as written? |
| Reason: `Reason`, `Reason-Class` | why a value is missing or partial | registered reason words, each in one of 6 classes: `fault`, `limit`, `policy`, `denied`, `reference`, `unable` (names ruled 2026-12-09, recorded in PR 715); the class: built | Why no value, or only part? |

Beside the claim:

- **Value strength**: `absent`, `placeholder`, `none`, `real`.
- **Source outcome**: one record per source that was `refused`,
  `failed`, `inconclusive` or `partial`, with a reason and no basis;
  `used` is the claim, `unavailable` stays silent.
- **Run record** (`run/1`, one per SBOM): the settings in force and a
  `default` per field. Lookup: own entry, else default, else silent.
- **Conflict record**: several claims for one field; which stood, by
  which `Rule`; grade `compatible` or `incompatible`.
- **Enrichment**, **unification**, **artifact metadata**: a field a
  fragment changed; elements a merge made one; a model file's own
  metadata, kept as read.

## Examples

Real output for `stories260K.gguf` (the `field` map, then the line;
[flip-example.md](wiring-step-2/flip-example.md), (iii); #694):

```text
"parameter_count":{"asserter":"sbom-tool","basis":"declared","kind":"artifact-content","location":"tensor_infos","method":"derived","source":"stories260K.gguf","technique":"tensor-element-sum"}
parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: declared
```

A version a build backend computed (`sampleproject-flit`, before and
after #707; `asserter`, `basis` cut;
[output-change-examples.md](wiring-step-4/output-change-examples.md)):

```text
before  "version": {"method": "flit_dynamic_metadata", "source": "pyproject.toml"}
after   "version": {"kind": "package-file", "location": "__version__", "method": "parsed", "source": "src/sampleproject_flit/__init__.py", "technique": "module-attribute", "tool": "flit-core 4.2.0"}
```

## Design principles

1. One question per facet; no word in two vocabularies; facets vary
   apart (README rules 1, 2).
2. `Asserter`, `Basis` and `Kind` are always written (README rule 7).
3. An entry is about a value the SBOM holds; absent is silent; a source
   tried and not read leaves a record with its reason (README, "Keys";
   [basis.md](basis.md#outcome-of-a-source)).
4. A reason never travels without its class (step 9 Q12).
5. Closed lists; a released term is never renamed or reused; a new key
   is a new version (README rules 4, 10; step 9 Q5).
6. No tool or format name in a value; a technique says how, the source
   where (README rule 6; [typed-claims.md](wiring-step-2/typed-claims.md), 1).
7. Keys snake_case and singular; values kebab-case (README rule 3).
8. The taxonomy leads; messages follow (renames-and-migration.md, 17).

## Status

As of 2027-01-01: released in 0.26.0 (2026-12-30). Every area writes the
claim form, and every marker is at version 1.
0.26.0 reads no provenance form of 0.25.2 or earlier, the credential check
included ([removal.md](wiring-step-9/removal.md#nothing-reads-0252)).

| Area (step) | Built | Left |
| --- | --- | --- |
| Content facts, source outcomes, model readers, project metadata, dependencies, remote routes (2 to 6) | claim form | see each step's page |
| Licences (7) | claim form; typed conflict record | see [licences.md](wiring-step-7/licences.md) |
| Conflict, other records (8) | `conflict/1` (new shape) for metadata, dependencies, base models, licences and `loom merge`; `unification/1`, `enrichment/1`, `artifact-metadata/1`; one run-record scope per element; for 0.26.1, a record at the other ties (8.4) | see [what remains](steps-8-and-9-remaining.md) |
| Final switch (9) | old form removed; ids by kind; markers to 1; schemas and term pages published; released in 0.26.0 | see [what remains](steps-8-and-9-remaining.md) |

Open, not checked here: the code of the tool-version warning and a check
before the merge-made id (late rulings 1, 2); where the source-outcome text
goes (late 4); not both `eligibility_rule` and `reason` (step 8 Q13): taken,
to confirm.
