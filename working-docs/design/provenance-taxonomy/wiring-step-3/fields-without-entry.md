---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: model fields with a value and no entry, and the reverse

See also: [model-readers.md](model-readers.md) (the step page),
[claims.md](claims.md), [rulings.md](rulings.md),
[questions.md](questions.md) (questions Q3, Q7; OP4 and OP5, ruled 2026-12-09),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#ruled-for-steps-3-to-5-a-value-the-tool-composes)
(the defaults for composed values),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (O-13).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

Measured on the 27 fixture SBOMs (script `no_entry_fields.py`; run
once on 2026-12-08 and once on 2026-12-09 on `main` 5b267982, each by
one sub-agent, same counts): for each property of the
`ai_AIPackage` element that has a value, is there an entry for a field
that feeds it? The map from property to field was read in
`assemble/spdx3/_ai_package.py`. Map properties (`ai_hyperparameter`)
were checked key by key.

## Values with no entry

| Property | Elements with a value | With no entry | Where the value comes from | Ruling |
|---|---|---|---|---|
| `software_packageUrl` | 27 | 27 | composed: `pkg:generic/<file name>?checksum=sha256:<hash>` | a run-record default (owner, 2026-12-08; field name `package_url` proposed, O-15 of [../wiring-step-2/flip-rulings.md](../wiring-step-2/flip-rulings.md)) |
| `verifiedUsing` | 27 | 27 | computed from the bytes | the hash default `verified_using`; it names `ai-model` among its element kinds (O-13, O-16) |
| `ai_typeOfModel` | 5 ONNX of 5 | 5 | `"neural network"` unless a node uses an ONNX-ML operator (`onnx.py:246`, `_onnx_type_of_model`) | ruled 2026-12-09: the constant goes; the type only when observed, from an `ai.onnx.ml` operator, with a claim ([claims.md](claims.md), O12) |

After PR 3.5 (built, not merged) the 5 ONNX fixtures have no
`ai_typeOfModel` (none uses `ai.onnx.ml`), so the third row has no case
left in the corpus; the new fixture `linear-classifier-ml.onnx` has the
type with its claim. The
cost, read in `skills/sbom-enrich/references/minimum-elements-g7.md`:
for an ONNX file with no card, MDL-009 and MDL-011 become `missing`
unless hyperparameters or training information are present; that
page and the skill's reading of operators are updated with PR 3.5.
The same holds for NumPy's constant `numpy array` (OP4, ruled
2026-12-09): the same G7 elements become `missing` for a bare NumPy file
as for a bare ONNX file (stated when the question was put; read in the
skill's reference page, not run). The owner's note: a setting for a default
value may be adopted later (not built now).

Every other property with a value has an entry for a field that feeds
it on all 27 elements: `name`, `description`, `software_packageVersion`,
`ai_domain`, `ai_informationAboutApplication` (from `inputs` and
`outputs`), `originatedBy`, every `ai_hyperparameter` key, and the
`comment` (its writing-tool line and its parameter-count sentence have
their fields' entries; the sentence itself is Pitloom's fixed text,
not a value of the model).

## Entries for values the SBOM does not hold

26 entries on 22 of the 27 SBOMs are for a field whose value the SBOM
does not hold: `format_version` (16), `framework` (7),
`framework_version` (3). Read: nothing outside the readers reads these
three fields' values (`git grep` of `src/pitloom`, the readers' own
folders left out); checked on the HDF5 fixture's SBOM, where
`keras_version`'s value is in no element.

Ruled (owner, 2026-12-08, confirmed 2026-12-09): an entry, and a
conflict record, only for a value the SBOM holds; these 26 are dropped
at PR 3.3 ([rulings.md](rulings.md), question Q3 of
[questions.md](questions.md)). The values stay in `AiModelMetadata`;
only the entries go. A field of this kind may get its value and its
entry later if an SBOM standard gets a property for it; by the
repository's own rule a format gap is listed in
`working-docs/design/sbom-format-gaps.md`, where none of the three is
named today (grep, 2026-12-09): PR 3.3 adds the lines. Before the build: the owner's note, a
search for a consumer of these entries (skills, `--enrich`, tests, the
user pages).

## Values with an entry that says less than it should

Read in the code; on the corpus where a fixture reaches it.

| Site | Value | Entry today | What the value is |
|---|---|---|---|
| N5 | `numpy array` (4 of 4 NumPy) | `Field: format type`, a plain read | a constant of the format: it goes (OP4, ruled 2026-12-09: a type of model is written only when observed) |
| Y3 | `raw pickle` (0 reached) | `Field: raw pickle format` | told from the file not being a ZIP: `format-signature` (taken, not ruled) |
| G3, T2, T3, T5 | a word for a code (`Q4_K_M`, `supervised`) | a plain read | `derived`, `code-lookup` ([claims.md](claims.md)) |
| K3a, N4 | a count (2 and 1 reached) | a plain read, `(count)` or `archive members` | `derived`, `element-count` |

Site S4's `framework` from `format` was in this table; its entry goes (question Q3).

## The stand-in name

When a model has no name of its own and no file name stem, the element
is named for its format (`resolve_name`, `core/ai_metadata.py:510`,
the branch at `:524`), and the reader's `name` entry is dropped. No
fixture reaches it. The form of a stand-in mark is ruled: a map
`stand_ins` in the `fields/2` statement
([../wiring-step-4/questions.md](../wiring-step-4/questions.md), question Q3);
singular, `stand_in`, by the naming ruling.
The closed list of stand-in techniques ([../method.md](../method.md),
"Stand-ins") gives `stand-in-name` to the name `unknown` of a wheel and
an sdist.

Ruled (owner, 2026-12-09; OP5 of [questions.md](questions.md)): a model
with no name of its own and no file-name stem gets the name `unknown`
and the mark `"stand_in": {"name": "stand-in-name"}`, the same word and
mark as a wheel or sdist with no name; the format word as a name
(`gguf`) goes at this step's output change. The other options put to
the owner, not chosen: the format word kept with the mark; a
`format-implied` claim. Owed before the build:
check whether the name feeds an element id or a registry key.

## Not checked

- `releaseTime`, `ai_limitation`, `ai_energyConsumption` and the other
  properties no fixture fills.
- Dataset elements (GGUF `datasets`): no fixture names one.
- An element from `loom model <Hub id>` (step 6).
- An ONNX file with an `ai.onnx.ml` node: none in the fixtures.
