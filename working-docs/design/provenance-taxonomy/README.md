---
Created: 2026-11-14
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Provenance taxonomy: the claim model

On one page, for a first read: [summary.md](summary.md).

See also: [asserter.md](asserter.md) (with
[asserter-licence.md](asserter-licence.md) for the licence field, its
points in [asserter-licence-points.md](asserter-licence-points.md) and
its measurement in
[asserter-licence-measurement.md](asserter-licence-measurement.md)),
[source.md](source.md),
[method.md](method.md) (with
[method-model-techniques.md](method-model-techniques.md)),
[basis.md](basis.md) (with [basis-mappings.md](basis-mappings.md) and
[basis-open-points.md](basis-open-points.md)),
[reason.md](reason.md) (why a source gave nothing),
[value-strength.md](value-strength.md), [change.md](change.md),
[conflict.md](conflict.md),
[wiring-step-3/model-readers.md](wiring-step-3/model-readers.md) (the
plan for wiring step 3, model readers) and
[wiring-step-3/rulings.md](wiring-step-3/rulings.md) (its rulings),
[wiring-step-4/project-metadata.md](wiring-step-4/project-metadata.md)
(the plan for wiring step 4, project metadata),
[wiring-step-5/dependencies.md](wiring-step-5/dependencies.md)
(the plan for wiring step 5, dependencies and lock files),
[wiring-step-6/remote-routes.md](wiring-step-6/remote-routes.md)
(the plan for wiring step 6, the Hub, Git and PyPI address routes),
[handover-0-25-2.md](handover-0-25-2.md#built-2026-12-08-the-claim-model-as-code)
(the claim model built as code, 2026-12-08),
[wiring-step-2/content-facts.md](wiring-step-2/content-facts.md) (the code
stage, step 2; its flip in [wiring-step-2/flip.md](wiring-step-2/flip.md),
the rulings on the flip as recorded in
[wiring-step-2/flip-rulings.md](wiring-step-2/flip-rulings.md)),
[wiring-step-7/licences.md](wiring-step-7/licences.md) (the plan of
step 7, licences),
[wiring-step-8/conflicts.md](wiring-step-8/conflicts.md) (the plan of
step 8, the conflict record and the other statement kinds),
[resweep-rulings.md](resweep-rulings.md) (the rulings of 2026-11-28,
C1 to C10),
[rulings-2026-12-09-late.md](rulings-2026-12-09-late.md) (four late rulings
of 2026-12-09, ruled, not built),
[handover-0-25-2.md](handover-0-25-2.md) (the licence rules 0.25.2
built, the rulings of 2026-12-03 and what they leave to reconcile),
[reconcile-0-25-2.md](reconcile-0-25-2.md) (those points, ruled
2026-12-04: D1 to D11),
[reconcile-0-25-2-plan-inputs.md](reconcile-0-25-2-plan-inputs.md) (what
those rulings leave to the plan; the thresholds and rule X, ruled
2026-12-05 after the sweep),
[talk-outline.md](talk-outline.md) (a 12-minute talk on the model,
slides with speaker notes),
[alignment.md](alignment.md) (the model in PROV-O, SOSA, SSN and SIO;
ODRL for licence claims),
[vocabularies-considered.md](vocabularies-considered.md) and
[vocabularies-considered-sbom.md](vocabularies-considered-sbom.md) (every
external vocabulary weighed, and how each is used or not),
[renames-and-migration.md](renames-and-migration.md) (its sweeps:
[renames-and-migration-sweeps.md](renames-and-migration-sweeps.md)),
[findings-to-fix-first.md](findings-to-fix-first.md) (what to fix in
LicenseID and Pitloom before the code stage; its hand-over prompts in
[findings-to-fix-first-prompts.md](findings-to-fix-first-prompts.md),
its earlier looks in
[findings-to-fix-first-looks.md](findings-to-fix-first-looks.md)),
[examples/](examples/README.md) (the Asserter and Basis matrix on real
inputs),
[mappings/](mappings/pitloom-provenance.sssom.tsv) (SSSOM), and what this
replaces: [provenance-enrichment-vocabulary.md](../provenance-enrichment-vocabulary.md),
[role-vocabulary.md](../../implementation/provenance/role-vocabulary.md),
[evidence-levels.md](../evidence-levels.md),
[license-rules.md](../license-rules.md) (sections 1, 2, 4; questions 5, 13,
14), [generic-multi-candidate-fields.md](../generic-multi-candidate-fields.md).

**Status:** agreed as a whole on 2026-11-23 (stage (c): the taxonomies as
design documents; drafted from 2026-11-14). "Draft" in the status line of
another page of this folder is from before that day. On `main` at
c6f17f99 (2026-12-09) the output is in the claim form for content facts
(#694) and source outcomes (#705, #728), model readers (#717, #726,
#728), project metadata (#707), dependencies (#721, in part; the
attribution-text follow-up built in part (#739): the fetched claim and
the failed outcome; the run-record default is OPEN, see
[dependencies.md](wiring-step-5/dependencies.md#the-attribution-text-follow-up)) and the remote routes (#715, in
part; 6.3, a Git address's commit and ref, built). Of licences, the
output-neutral half is built (#709, #719) but for what
[typed-claims-rest-built.md](wiring-step-7/typed-claims-rest-built.md#not-built)
lists (W14, W18, W19 not typed; W12, W15 to W17 left to steps 3 and 6);
the output change 7.2, 7.3 is left; conflicts on a
project's name and version (#725) and on a dependency's version (#731)
are held as typed records and still written as `conflict/1`; enrichment
is in the old form. Since then (38bd8a32) a project version `UNKNOWN`
is never written (step 8 Q15, #732). Of step 9: three renames (#712), the old-form report
(#716) and the schema and term-page generator (#723). Nothing is
released; no release before step 9
([wiring-step-2/content-facts.md](wiring-step-2/content-facts.md) holds
the step table; [wiring-step-2/flip.md](wiring-step-2/flip.md) the flip;
[summary.md](summary.md#status) the status table). Ten
rulings of 2026-11-28 changed the draft; their open points are in
[resweep-rulings.md](resweep-rulings.md#open-under-these-rulings).

Ruled on 2026-11-23, after a last look before the code stage: the
names stand. They are the facet `Asserter` and its five values;
`Basis` (named `Evidence` until 2026-11-22; [basis.md](basis.md),
"The name") as the home of the released `Role`'s "how" words, with
six values; the conflict rule `basis-order` and the grades
`compatible` and `incompatible` ([conflict.md](conflict.md)). Each
was ruled "for now" before (2026-11-16, 2026-11-18, 2026-11-22).
The casing is ruled: values kebab-case (2026-11-14), property names
snake_case (2026-12-08; design rule 3 below).

## Why

Pitloom grew eleven vocabularies that describe where a recorded value came
from. They overlap: `declared` meant three things, `role` three, `method`
two; a `Method` value could say who, how or how sure; the licence code
decided "declared or concluded" by two different rules. This folder defines
one model and one vocabulary per question.

## The model

A **claim** is one value recorded for one field of one element. Provenance
describes a claim through **facets**. Each facet answers one question and has
one vocabulary.

Provenance here is of a claim: where a recorded value came from. It is not
the provenance of an artefact: how a model or a package came to exist (a
base model, training data, a build). That lineage, where Pitloom records
it, is elements and relationships of the SBOM (`trainedOn`, a dependency),
and such a relationship is a claim with provenance of its own (ruled
2026-11-22; [basis.md](basis.md), "The name").

| Facet | Question | Values | Page |
| --- | --- | --- | --- |
| Source | Where did Pitloom read it? | a label, with a closed `kind` | [source.md](source.md) |
| Asserter | Who brought the value in: whose determination is it? | 5, closed | [asserter.md](asserter.md) |
| Basis | How did the asserter come to the value? | 6, closed, with reason codes | [basis.md](basis.md) |
| Method | What did Pitloom do to get the value? | 5 classes, closed; registered techniques | [method.md](method.md) |
| Change | How does the value differ from what was written? | step kinds | [change.md](change.md) |

Two more vocabularies are about several claims, not one:

| Vocabulary | Question | Page |
| --- | --- | --- |
| Value strength | Is this a real statement, a placeholder or an explicit "none"? | [value-strength.md](value-strength.md) |
| Conflict | Several claims for one field: which one stands, by which rule, and can two of them both be true? | [conflict.md](conflict.md) |

The facets are independent. A value from the PyPI JSON API is
`Source: PyPI JSON API` (kind `registry`) and `Asserter: originator`: Pitloom
read it from the registry, and it is the project's own uploaded statement.

Asserter and Basis are the two axes the released `Role` held in one
word. Asserter serves provenance and trust by proxy (how good is the party
that brought the value in); Basis serves trust by the nature of the
information itself. They vary apart: a hosting service's licence detector
is `other-party` with `detected`; a paper's statement is `other-party` with
`declared`.

The model can be read in existing vocabularies
([alignment.md](alignment.md)). A recorded value is a `prov:Entity`
derived from a statement. Asserter reads as the statement's
`prov:wasAttributedTo`. Basis says whether the asserter's own act is
known, and of what kind. Method names the plan (`prov:Plan`,
`sosa:Procedure`) of Pitloom's act, which `prov:used` the Source. Change
reads as `prov:wasRevisionOf`. SIO has relations for two claims that
agree, differ or exclude each other, the base of the grade of a conflict in
[conflict.md](conflict.md). ODRL, read for the licence field only, tells a
licence proposed by its issuer from one that is only claimed. All are
mapping targets; none is written into an SBOM.

## Rules for every vocabulary

1. **One question per facet.** A term that answers another facet's question
   moves there (`Method: lfs_pointer` said what kind of source was read;
   `Method: repository_owner` was a location; `Method: latest-release` was a
   selection rule).
2. **One grammar per facet, and no word in two vocabularies.** Asserter
   values are nouns that name a party (`other-party`). Method classes say
   what Pitloom did (`parsed`). Basis values say how the value is known
   (`measured`).
3. **One casing.** Values are kebab-case (ruled 2026-11-14): lower-case
   words joined by one hyphen, matching `^[a-z0-9]+(-[a-z0-9]+)*$`, so an
   abbreviation has one spelling (`ai-agent`, `sbom-author`). They are
   spelled as identifiers are, the American way (`synthesized`,
   `artifact-content`). A `Reason` is a term of the taxonomy's own
   closed list, kebab-case like every value; a message catalogue code
   maps to it, by one table held by a test, and a catalogue variant
   never enters the SBOM; the reason's class is written beside it
   (the class: ruled 2026-12-09, not built; the rest: ruled 2026-11-28,
   [resweep-rulings.md](resweep-rulings.md), C2;
   [reason.md](reason.md)).
   A term of another vocabulary keeps its own spelling
   (`hasDeclaredLicense`, `trainedOn`). In Python the member name is the
   value with `-` as `_`.

   **A word that names a field, a slot or a setting keeps its key
   spelling also where it is written as a value** (restated by the
   owner, 2026-12-09, with: a key name is snake_case and singular, a
   vocabulary value kebab-case): `"field": "verified_using"`,
   `"slot": "license_declared"`, because it is a key elsewhere (the
   `field`, `rule` and `setting` maps). A slot word is Pitloom's own,
   never a name of SPDX
   ([wiring-step-8/questions.md](wiring-step-8/questions.md), Q2 g).

   **A fact value is not provenance vocabulary.** Ruled (owner,
   2026-12-09, "A"): kebab-case is for provenance vocabulary. A fact
   value keeps the form of its source; a word Pitloom coins for a fact is
   plain lower-case English, listed in one table (`linear model`,
   `natural language processing`; the table: the section "Words Pitloom
   writes" of the user page "AI model formats, fields read",
   `docs/ai-model-formats-fields.md`; the ruling:
   [wiring-step-3/questions.md](wiring-step-3/questions.md#ruled-for-pr-35-726)).
   The claim beside it keeps kebab-case facets.

   **Property names are snake_case** (ruled 2026-12-08; it replaces "a
   key of a JSON record is kebab-case too", `value-type`): every key of
   a JSON record (`value_type`, `applies_to`), every field name
   (`verified_using`, `parameter_count`, as written today) and every
   setting name of the run record (`dataset_hash_size`). A name is typed
   as an identifier, where a hyphen reads as a minus (JavaScript, jq,
   Python); a value is compared as a string. So no hyphen is in a name
   and no underscore in a value of the taxonomy. Where a value is made
   from a name, `_` is written as `-`: the reason for the setting
   `dataset_hash_size` is `over-dataset-hash-size`. A key of the string
   form stays one capitalised word (`Source`, `Method`), a numbered one
   as it is (`Resolution-1`). A part of a field name quoted from a source
   keeps the source's spelling (`properties.tokenizer.ggml.tokens.length`).
   Settled: the JSON form of a claim has single-word keys (`source`,
   `technique`, ...) and numbered keys as objects by number
   (`resolution: {"2": ...}`; a list until 2026-12-25), so no key needs an
   underscore; the setting names and `applies_to` are snake_case. Not taken: kebab-case for field names too (the owner's first
   answer that day, withdrawn by the owner for this rule).

   **A name is singular** (ruled 2026-12-09): a Pitloom key is singular,
   snake_case, also when it holds a list or a map (`field`, `setting`,
   `default`, `model_reader`, `scope.element`). The scope is every key
   Pitloom writes into the SBOM: provenance field keys and the keys of its
   JSON records. Python attributes are renamed only where a key is taken
   from the attribute name; config keys, CLI flags and stdout keys stay.
   Each key changes in its own area's output-change PR, so keys of areas
   not yet flipped and of `fields/1` keep their spelling until then
   (`properties.*`, `hyperparameters.*` and `authors` are singular in the
   SBOM since #707, #717 and #721, and in the loom library's fragment since
   the loom half of step 9 PR 9.1b). The ruling as recorded:
   [wiring-step-5/questions.md](wiring-step-5/questions.md), "Names are
   singular". A value's kebab-case is checked in the code (problem
   `vocabulary-not-kebab`). The code's two slot constants
   (`LICENSE_DECLARED_SLOT`, `LICENSE_CONCLUDED_SLOT`, `core/claim/_vocab.py`)
   hold `license_declared` and `license_concluded` since 2026-12-24
   (from 2026-12-09 `declared_license`, `concluded_license`; before, the SPDX
   names `hasDeclaredLicense`, `hasConcludedLicense`).

   The keys written today (read in the code on 2026-12-09, held to it by
   `tests/core/claim/test_key_names.py`):

   | Statement | Key | Holds |
   | --- | --- | --- |
   | `fields/1` | `field` | a map: field to claim record |
   | `fields/1` | `source_outcome` | a list: outcome strings |
   | claim record | `change` | a list: step kinds |
   | run record | `setting` | a map: setting to value |
   | run record | `default` | a map: field to default record |
   | run record | `scope.element` | a list: element ids |

   `fields` is the statement kind (`"kind": "fields"`), not a key; a
   statement of 0.25.2 (under the earlier marker host, not read) has the plural
   map `fields`. The marker was `fields/2` until the last step of the wiring.
4. **Closed lists.** Every vocabulary is a closed list, checked by the one
   builder that writes it. Method techniques are a registered list: adding
   one is a code change with a docs row, never free text.
5. **Every term has** a definition in one sentence; no term is defined by
   example only. Before the taxonomy is final each also gets a decision
   question, an example and a mapping. Missing today: source kinds,
   techniques, conflict rules and statuses, value-strength classes.
6. **No tool, format or product name inside a value.** The tool goes in
   `Tool`; the format is known from the source.
7. **Three facets are always written; one default is not.** Ruled
   2026-11-23: `Asserter`, `Basis` and, on a claim that has a source,
   `Kind` are written on every claim, in the string and in the JSON
   record. A hand-written fragment that omits `Asserter` must not be
   read as the originator's own claim, and a reader that had to work
   out a missing `Basis` would need the table of defaults by asserter
   and method class. Each facet still states its default: it says
   which value Pitloom writes when nothing says otherwise. The one
   default that is not written is `Method: read`
   ([method.md](method.md)).
8. **A word of the same nature is the same word.** `declared` means "a
   party said so", as a basis value and in SPDX's declared licence;
   the released word stays. `concluded` is an SPDX word only.
9. **The grammar stays.** `Key: value | Key: value` strings and the
   Annotation envelopes keep their shape. Keys and values change.
10. **A released term is never renamed or reused.** A term that can no
    longer occur is marked retired and stays in its list, with its
    definition. This holds from the first release that writes the new
    vocabulary (ruled 2026-11-28,
    [resweep-rulings.md](resweep-rulings.md), C10); until then the
    renames of [renames-and-migration.md](renames-and-migration.md)
    apply.

## Keys

| Key | Holds | Was |
| --- | --- | --- |
| `Source` | label of what Pitloom read | `Source` |
| `Kind` | source kind | (looked up from the label) |
| `Location` | where inside the source | `Field` (JSON `location`) |
| `Container` | archive, repository or directory that holds the source | `File` (one of its four meanings) |
| `Asserter` | who brought the value in | `Role` (`externalReported`, `sbomAuthorSupplied`, and the party the other three implied) |
| `Method` | method class | `Method` |
| `Technique` | registered technique | `Method` |
| `Tool` | tool and version that did it | `Tool` |
| `Basis`, `Reason` | how the asserter came to the value; why a source gave nothing ([reason.md](reason.md)) | `Evidence`; `Role` (`declared`, `detected`, `inferred`) |
| `Reason-Class` | the class of the reason beside it, always written with it (ruled 2026-12-09, step 9 Q12; JSON key `reason_class`; names ruled, Q17; built 2026-12-24) | (new) |
| `Written`, `Change` | value as written; step kinds | `Normalized-From`; `Resolution-n`, `Expansion-n` stay for licence operands |
| `Superseded` | a retired identifier the source used, with its successor | `Deprecated-License-Id` |
| `Rule` | one key with two groups of values, no value in both (ruled 2026-12-08): selection rules, when a claim stands because others were passed over ([conflict.md](conflict.md)), and the rules of a conclusion (`variant-default`, ...; [asserter-licence.md](asserter-licence.md)) | `Method: latest-release`, `Note: supersedes ...` |
| `Eligibility-Rule` | the rule by which a candidate was shut out before any selection (`not-comparable`); JSON key `eligibility_rule`; on a candidate `Rule` and `Reason` are the claim's own (ruled 2026-12-09, step 8 Q13-b: A; built, in no SBOM yet) | (new) |
| `Package`, `Value`, `Note`, `Budget`, `Count` | unchanged; `Package` also names a release (`requests==2.32.3`) when the claim was read at a state that is not the element's ([source.md](source.md), B1) | same |

A one-line key is the JSON key with `_` written as `-` and each word
capitalised (`value_type` is `Value-Type`); JSON keys stay snake_case
(ruled 2026-12-09, step 9 Q12; not built).

An entry is about a value the SBOM holds (ruled by the owner; recorded
on the step 4 page under 2026-12-08): a field that no element carries gets no entry, in any area, and
no conflict record (ruled for `requires_python`, then confirmed for
any such field, 2026-12-09)
([wiring-step-4/questions.md](wiring-step-4/questions.md), Q8;
[wiring-step-3/rulings.md](wiring-step-3/rulings.md)).
An entry not written, and a run-record default: the two layers and how
a reader looks a field up are in [default-lookup.md](default-lookup.md).

## Worked examples

Old and new form of the same claim. The new strings are illustrations of the
vocabulary; the final string layout is a code-stage decision. A tool
version is an illustration too: `main` at dfa11c14 pins
`licenseid>=0.10.0,<0.11` (`pyproject.toml:68`, read).

| Claim | Old | New |
| --- | --- | --- |
| Licence from the manifest | `Source: pyproject.toml \| Field: project.license` | `Source: pyproject.toml \| Kind: manifest \| Location: project.license \| Asserter: originator \| Basis: declared` |
| Licence matched from `LICENSE` | `Source: LICENSE \| Method: licenseid_detection \| Tool: licenseid==0.10.0` | `Source: LICENSE \| Kind: package-file \| Asserter: originator \| Method: matched \| Technique: license-text \| Tool: licenseid 0.10.0 \| Basis: declared` (form ruled 2026-11-21: [asserter-licence.md](asserter-licence.md)) |
| Dependency licence from PyPI | `Source: PyPI JSON API \| Package: requests` | `Source: PyPI JSON API \| Kind: registry \| Package: requests \| Asserter: originator \| Basis: declared` |
| Parameter count summed from tensors | `Source: model.safetensors \| Method: tensor_element_sum` | `Source: model.safetensors \| Kind: artifact-content \| Asserter: sbom-tool \| Method: derived \| Technique: tensor-element-sum \| Basis: declared` |
| Hash from a Git LFS pointer | `Source: weights.bin \| Method: lfs_pointer` | `Source: weights.bin \| Kind: pointer \| Location: oid \| Asserter: originator \| Basis: declared` |
| Hash not computed, file over the cap | `Source: data.bin \| Evidence: not_measured \| Reason: over-cap` | `Source: data.bin \| Kind: artifact-content \| Asserter: sbom-tool \| Method: derived \| Technique: content-hash \| Basis: not-measured \| Reason: over-<setting>` (`over-cap` is today's code; the reason is `over-` and the setting's name, for a dataset's hash `over-dataset-hash-size`: [reason.md](reason.md), `core/claim/_vocab.py`) |
| Dataset named by an agent from README prose | `Source: AI agent \| Role: inferred` | `Source: README.md \| Kind: card \| Asserter: ai-agent \| Tool: <agent> <version> \| Basis: inferred` |
| Parameter total the Hub reports | `Source: Hugging Face Hub \| Field: model_info safetensors.total \| Method: tensor_element_sum` (`hub_producer_and_count` in `extract/remote/huggingface_hub_info.py`) | `Source: Hugging Face Hub API \| Kind: registry \| Location: safetensors.total \| Asserter: other-party \| Basis: detected` (the Hub computed it; Pitloom did not) |
| Content type from `[tool.pitloom]` (built) | `Source: a.bin \| Role: sbomAuthorSupplied` | `Source: pyproject.toml \| Kind: config \| Location: tool.pitloom.content-type.override \| Asserter: sbom-author \| Basis: declared` |

## Use cases the model serves

- **Triage by a consumer:** by the information (keep `declared` and
  `measured`, review `inferred`), by the party (review `other-party` and
  `ai-agent`), or both. Two keys, one question each.
- **Licence relationships:** one table from Asserter to
  `hasDeclaredLicense`/`hasConcludedLicense` ([asserter-licence.md](asserter-licence.md)).
- **Merge rules:** a fragment replaces a `synthesized` value; a value drops a
  `not-measured` entry. The code branches on a closed class, not on a list of
  method names.
- **Detail levels:** the present rule (parity with the old one; to
  revisit after step 9, ruled 2026-12-08): `minimal` drops a claim entry
  only when its asserter is `originator`, its basis is `declared`, it
  has no method, technique, change step or superseded value, its source
  is a transparent source and it is not read from the `classifiers`;
  it keeps every other entry.
- **Skills:** read `Asserter` and `Basis` to choose what to enrich; write
  `Asserter: ai-agent` or `sbom-author`.
- **Minimum-elements reports:** a known unknown that says why:
  `not-measured` with a reason for a content fact, and, for any
  field, the recorded outcome of a source that `failed` or was
  `refused`, with its reason (ruled 2026-11-28,
  [resweep-rulings.md](resweep-rulings.md), C1;
  [basis.md](basis.md#outcome-of-a-source); not built). A field with
  no claim stays silent.
- **An SPDX proposal** (issue #110): the facets are the properties a
  provenance profile would need.

## Out of scope

Lifecycle scope for extras, extraction and recording gap kinds, the
minimum-elements status words, the names of the Annotation kinds, and the
licence resolution categories (LicenseID owns them; [change.md](change.md)
maps them). A BSI-style stage facet (original, distribution, effective) is
deferred; [conflict.md](conflict.md) reserves its slot.

## Open questions

1. Closed 2026-11-23: the names that were ruled "for now" and the six
   basis values stand (the list is under "Status", above). Looked at
   and not taken: the grades as `consistent` and `inconsistent`,
   since `compatible` can be read as licence compatibility in the
   legal sense; [conflict.md](conflict.md), G2, says it is not.
2. Closed 2026-11-23: `Kind` is its own key, written on every claim that
   has a source ([source.md](source.md), rule 8). Not taken: looked up
   from the label for fixed labels and written only for file names.
3. Closed 2026-11-23: rule 7's exception stands, `Asserter` is always
   written. Not taken: omitted when `originator`.
4. A library caller's metadata is ruled (2026-11-23: `originator`;
   [asserter.md](asserter.md)). Closed 2026-11-23: the licence work
   parked on 2026-11-16; every point has a ruling in
   [asserter-licence-points.md](asserter-licence-points.md), one of them a
   deferral (the scope of a licence file). Closed
   2026-11-23: the open point of [basis.md](basis.md) (`Basis` is
   always written) and that of
   [renames-and-migration.md](renames-and-migration.md) (three names).
5. Closed 2026-11-23: the grade of a conflict (`compatible`,
   `incompatible`; [conflict.md](conflict.md)) is written as `grades` (the key is
   `grade` since the ruling of 2026-12-09, [conflict.md](conflict.md), G1), a
   list of pairs on the record, and Pitloom decides it for a licence
   pair by a closed test.
6. Closed 2026-11-23: the field-table rows that "acting on behalf of"
   bears on ([alignment.md](alignment.md)). `pipdeptree` is `sbom-tool`,
   `measured`; a registry's record of a maintainer's act (a yank, a
   gate, an owner's namespace) stays `other-party`, `declared`.
7. Closed 2026-11-23: the review points the examples raised
   ([examples/README.md](examples/README.md), "What the examples show").
   Eight of the fourteen have an answer there (1 to 4, 10, 12 to 14);
   point 5 is open again since 2026-11-28.
   Points 6 to 9 and 11 ask for no ruling: each is a note for the field
   table or for the code stage.
