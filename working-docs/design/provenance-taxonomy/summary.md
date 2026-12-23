---
Created: 2026-12-09
Last-Modified: 2026-12-23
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
(`fields/2`), and as one line `Key: value | Key: value` in the
element's `comment` (`Metadata provenance/2:`). It is the provenance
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
| Reason: `Reason`, `Reason-Class` | why a value is missing or partial | registered reason words, each in one of 6 classes: `fault`, `limit`, `policy`, `denied`, `reference`, `unable` (names ruled 2026-12-09, recorded in PR 715); the class: ruled, not built | Why no value, or only part? |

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
4. A reason never travels without its class (step 9 Q12; not built).
5. Closed lists; a released term is never renamed or reused; a new key
   is a new version (README rules 4, 10; step 9 Q5).
6. No tool or format name in a value; a technique says how, the source
   where (README rule 6; [typed-claims.md](wiring-step-2/typed-claims.md), 1).
7. Keys snake_case and singular; values kebab-case (README rule 3).
8. The taxonomy leads; messages follow (renames-and-migration.md, 17).

## Status

Nothing is released; no release before step 9. As on `main` at
38bd8a32 (2026-12-09); #732 (a project version `UNKNOWN` is never
written, step 8 Q15) merged after the review's commit c6f17f99. Findings of the combined
review of that commit:
[combined-review-2026-12-09](../../implementation/combined-review-2026-12-09/README.md).

| Area (step) | On `main` | Ruled, not built |
| --- | --- | --- |
| Content facts, run record (2) | claim form (#679 to #683, #694) | - |
| Source outcomes (2.4) | a refused model file (#705); a model's limits and failures (#728); a lock entry `partial` (#721); the Hub route (#715) | the other areas' |
| Model readers (3) | typed claims (#699, #706); output in the claim form (#717); the type only when observed (#726); limits and failures (#728) | - |
| Project metadata (4) | output in the claim form (#691, #707) | - |
| Dependencies (5) | typed claims (#693); output in the claim form, in part (#721) | the rest of 5.2; the attribution-text follow-up built in part (#739): the fetched claim and the failed outcome; the run-record default is OPEN, see [dependencies.md](wiring-step-5/dependencies.md#the-attribution-text-follow-up) |
| Remote routes (6) | typed claims (#701); the sweep's offline drivers (#724); output in the claim form, in part (#715); 6.3, a Git address's commit and ref | the rows left in [deferred-state.md](wiring-step-6/deferred-state.md) |
| Licences (7) | typed modules (#676 to #678); the output-neutral half (#709, #719) but for what [typed-claims-rest-built.md](wiring-step-7/typed-claims-rest-built.md#not-built) lists: W14, W18, W19 not typed; W12, W15 to W17 left to steps 3 and 6 (`classifier_provenance` stays for W12) | 7.2, 7.3 (the output) |
| Conflict, other records (8) | `conflict/1` escape (#702); `unification/2` (#703); typed `conflict/2`: printer, parser, checks, not written (#714); typed records held for a project's name and version (8.1a, #725) and a dependency's version (8.1b, #731), output-neutral; a project version `UNKNOWN` never written (Q15, #732); an empty value no candidate (Q16, #795); no placeholder ever conflicts (#796); a candidate holds its claim (Q13, Q17), output-neutral | `conflict/2` in SBOMs (8.2a-c) |
| Final switch, release 0.26.0 (9) | three renames (#712); old-form report (#716); schema and term-page generator (#723); a `\|` kept (#736) | the rest of step 9, [in slices](steps-8-and-9-remaining.md); Q1 to Q19 ruled (Q19: 2026-12-21) |

Beside the steps: the manual check compares model facts across wheel
routes (#729); flaky-test fixes (#727, #730).

Open: the owner's pass over the "taken" names of the ledger (step 9 Q6;
no ledger yet); the code of the tool-version warning and a check before
the merge-made id (late rulings 1, 2); where the source-outcome text
goes (late 4); not both `eligibility_rule` and `reason` (step 8 Q13): taken,
to confirm.
