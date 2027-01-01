---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the output change of the model readers (PR 3.3), before and after

See also: [pull-requests.md](pull-requests.md) (the plan, PR 3.3),
[pull-requests-built.md](../../../implementation/provenance-taxonomy/wiring-step-3/pull-requests-built.md) (PR 3.0 to 3.2 and the
owner's four rulings), [claims.md](claims.md), [locations.md](locations.md),
[../wiring-step-2/flip-example.md](../wiring-step-2/flip-example.md) (the
same page for step 2), `scripts/content_sweep/_cs_entry_classes.py` (the
classes below), `docs/metadata-provenance-model-claims.md` (the user page).

Status (2026-12-09): merged as #717. PR 3.4 (limits and failures as
source records, #728) and PR 3.5 (the type of a model only when
observed, #726) are merged too.

## What changed

Every entry a model file reader (GGUF, ONNX, Safetensors, Keras and HDF5,
NumPy, PyTorch, PT2, fastText, CRFsuite) writes leaves `legacy` and the
`Metadata provenance:` line for `field` of the `fields/2` statement and the
`Metadata provenance/2:` line, with the facets of [claims.md](claims.md) and
the locations of [locations.md](locations.md), the owner's four rulings of
2026-12-09 applied. A field at fixed bytes is `<part>/<label>[bytes a-b]`
wherever its offset is fixed for the version read: NumPy's version, GGUF's
header counts (versions 2 and 3), CRFsuite's header fields (version 100); a
CRFsuite chunk lies where the header says, so `FEAT/num` keeps the bare
form. A value read from several keys of one file (GGUF `originator`, the
numbered `dataset` keys) is one claim whose location is the list of keys
read, through the same carrier as PR 707's project metadata
(`claims_entry`, `ClaimEntry`). A GGUF dataset's download URL built from
the Hub id its `repo_url` holds is `sbom-tool`, `synthesized`,
`identifier-composition`, `inferred`, at that key, with no `Written`
(owner, 2026-12-09, Q-d: A, [questions.md](questions.md)); a `repo_url`
that is the page itself is a plain read. No fixture holds such an id, so
the sweep counts below do not move with it; the tests pin both cases.
Kept in today's form: a licence (Q6, step 7); NumPy's constant type (goes
at PR 3.5, OP4). Dropped (Q3): `format_version`, `framework`,
`framework_version`.

Keys are singular (the naming ruling, flip-rulings.md, "each key changes in
its own area's output-change PR"; the plain singular of the same word, the
rule applied, flagged to the owner by the coordinator): `originators` to
`originator`, `hyperparameters.<key>` to `hyperparameter.<key>`, `inputs`
to `input`, `outputs` to `output`, `datasets` to `dataset`,
`properties.<key>` to `property.<key>`. The shared constant
`ORIGINATORS_PROVENANCE_KEY` (`core/model_originators.py`) carries the Hub
route's `originator` too; the keys only the Hub route writes
(`hyperparameters.<key>`, `datasets`, `extra_lists.<key>`) are PR 715's.
Pitloom's own key names inside a value are singular too (owner,
2026-12-09, [questions.md](questions.md)): the JSON keys of
`ai_informationAboutApplication` are `input` and `output`; the property
names `labels` and `archive_contents` are `label` and `archive_content`,
in the artifact-metadata record and the sub-key `property.<name>` alike
(one constant each, `core/model_keys.py`). Not renamed: a sub-key that is
the file's own key (`tags`, `num_labels`, a config key). Field names in
warnings and the model's attributes keep their spelling.

Also: a file in a wheel or a Git URL's repository is named in its claims by
its path there with the `Container` ("Use D", 2026-12-09); the name made
from a file's name is a `file-name-stem` claim of that file (X1), a cut name
`Change: cut` (X2); the merge tells a generated value by the technique
(`label-summary`, `format-implied`, constants of the technique registry) of
its claim. The `wheel-name-conflict` line is said as on `main` (the source
code of `_wheel_container.py` and the message are `main`'s): a model scan
says it for a source outcome only, and a wheel's metadata reader says it
for any wheel it reads. A fix found on the way: `escape_lone_surrogates_in`
(`core/untrusted_text.py`) gave back a plain `str` for every value of a
dict it rebuilt, so one lone surrogate in a model file's key turned every
claim of that model into an entry of today's form.

## One real example per reader family

From the sweep's saved SBOMs (`annotation-full`; base `main` 3fcefee9, head
this branch), the entry under the statement's map named first:

| Fixture | Key (before -> after) | Before (`legacy`) | After (`field`) |
| --- | --- | --- | --- |
| GGUF `stories260K.gguf` | `properties.GGUF.version` -> `property.GGUF.version` | `{"location": "GGUF.version"}` | `"location": "header/version[bytes 4-7]"`, `originator`, `declared` |
| GGUF `stories260K.gguf` | `format_version` | `{"location": "GGUF.version"}` | none (Q3) |
| ONNX `squeezenet1.1-7.onnx` | `properties.opset.ai.onnx` -> `property.opset.ai.onnx` | `{"location": "opset.ai.onnx"}` | `"location": "/opset_import/0/version"` |
| Safetensors `marian-tiny-random` | `properties.format` -> `property.format` | `{"location": "__metadata__.format"}` | `"location": "#/__metadata__/format"` |
| HDF5 `example-model.h5` | `inputs` -> `input` | `{"location": "model_config.config.layers[InputLayer].config.batch_shape"}` | `"location": "/@model_config#/config/layers/0/config/batch_shape"` |
| HDF5 `example-model.h5` | `properties.layer_count` -> `property.layer_count` | `{"location": "model_config.config.layers (count)"}` | `/@model_config#/config/layers`, `sbom-tool`, `derived`, `element-count`, `measured` |
| Keras `example-model.keras` | `properties.date_saved` -> `property.date_saved` | `{"location": "metadata.json date_saved"}` | `"location": "metadata.json#/date_saved"` |
| NumPy `example-model-v1.npy` | `properties.header_encoding` -> `property.header_encoding` | `{"location": ".npy header encoding (from format version)"}` | `header/version[bytes 6-7]`, `derived`, `code-lookup` (ruling 4) |
| PyTorch `example-model.pt` | `type_of_model` | `{"location": "entire_model/data.pkl (fickling)"}` | `entire_model/data.pkl`, `parsed`, `"tool": "fickling 0.1.12"` (ruling 1) |
| PT2 `example-model.pt2` | `inputs` -> `input` | `{"location": "models/model.json signature.input_specs user_input"}` | `rich_model/models/model.json#/graph_module/signature/input_specs`, `"note": "kind user_input"` (rulings 2, 3) |
| fastText `lid.176.ftz` | `outputs` -> `output` | `{"location": "labels (supervised class count)", "method": "derived_from_format"}` | `dictionary`, `sbom-tool`, `synthesized`, `format-implied`, `inferred` |
| CRFsuite `complete.crfsuite` | `type_of_model` | `{"location": "header.type", "method": "crfsuite_model_type"}` | `header/type[bytes 8-11]`, `sbom-tool`, `derived`, `code-lookup`, `measured` |
| CRFsuite `complete.crfsuite` | `name` | `{"method": "file_name_stem", "source": "Pitloom generator"}` | `"source": "complete.crfsuite"`, `"kind": "artifact-name"`, `file-name-stem`, `inferred` |
| wheel `sweepdemo-0.1.0` | `parameter_count` | `"source": "model.safetensors"` | `"source": "sweepdemo/model.safetensors"`, `"container": "sweepdemo-0.1.0-py3-none-any.whl"` |

Every "before" entry also names its source file (`"source"`); every "after"
record also has `"kind": "artifact-content"` unless shown. A GGUF value
read from several keys reaches no fixture; its record, from the tests
(`test_gguf_claim_keys.py`): `"location": ["general.author",
"general.organization"]`, on the comment line `Location: general.author,
general.organization`.

## The sweep (2026-12-09)

`scripts/content_sweep`, offline, Python 3.10, macOS, base `git archive
3fcefee9 src` (`origin/main`, merged into this branch), head this branch,
`--only 'model-*' --only 'wheel-sweepdemo-*' --expect-diff --expect-kinds
digest,count,outcome --expect-writers W1,W2,W3,W4 --jobs 2`, exit 0; then
`_cs_entry_classes.py OUT`, exit 0. The sweep matches a `property.*`
provenance key to its `properties.*` fact (`_cs_constants.fact_field`).

- 128 runs a side (29 model cases: the 27 fixtures, the generated GGUF and
  the Git LFS pointer; 3 wheel cases; four settings each); the Git LFS
  pointer case ends as expected (exit 1, no SBOM) on both sides.
- Bytes: 124 SBOMs differ (every usable one); stdout, stderr and exit status
  equal in every run.
- Graphs (a session script over the saved SBOMs; a committed test pins two
  fixtures, `test_model_reader_ids.py`): every element id and every
  `Annotation-n` the same and in the same order; nothing differs but 93
  model elements' `comment`, 125 Annotations' `statement` (93 provenance
  statements, 32 artifact-metadata statements of class
  `metadata-keys-singular`) and 48 `ai_informationAboutApplication` values
  (class `io-keys-singular`).
- Content-fact records: digest 308, count 204, outcome 8 a side; 80
  `provenance-changed` (76 header-stated counts and Pitloom's `layer_count`
  and `array_count` now claims, 4 the wheel's parameter count with its
  `Container`), none `value-changed`, `record-added` or `record-lost`; 0
  inputs that lost every record.
- Entries (`_cs_entry_classes.py`), one per (run, element, key), the head's
  key in its older spelling: 876 `claim-form`, 4 `claim-form-contained`
  (the wheel's `properties.format`), 96 `claim-form-stem-name` (24 runs,
  four settings), 4 `archive-container-canonical` (the wheel's parameter
  count), 112 `dropped-by-ruling`, **0 `UNEXPLAINED`**; 796 keys counted
  `renamed-singular`. Values that are no entry
  (`_cs_value_classes.py`): 48 `io-keys-singular`, 32
  `metadata-keys-singular`, none `UNEXPLAINED`. A loss is `UNEXPLAINED` by construction, a comment
  entry with no `/2` counterpart too, so no entry left the comment at any
  `detail`.
- What the classes prove: no loss the rulings do not name, and the same
  source (or the same file inside its container). They read no other
  facet: the asserter, method, technique and location of each claim are
  held by the literal per-format tests
  (`tests/extract/ai_model/test_model_reader_claims*.py`,
  `test_model_reader_byte_ranges.py`).
- `dropped-by-ruling`, `both-full`: `format_version` 17 (16 fixtures and
  the generated GGUF), `framework` 8 (7 and the wheel's Safetensors file),
  `framework_version` 3: the 26 entries on 22 corpus SBOMs of the plan, plus
  the generated GGUF and the wheel. No other entry was dropped.
- Sizes: SBOM bytes 839,535 to 944,236 over 124 SBOMs (+12.5 %).

## Not done, and why

- A `|` in a key a model file holds is written `/` in the location, so a
  JSON Pointer names another address (`config.json#/config/a/b` for the key
  `a|b`): inventory item S8 of wiring step 9, cured by Q13's lossless pipe;
  the test pins it as that known defect.
- OP5 (the stand-in name `unknown`, `"stand_in": {"name":
  "stand-in-name"}`): the name feeds the element id (the "owed" check):
  left for a later PR.
- The `Container` of a wheel whose name is over its cap is the kind word
  `wheel` with no `Note` in the claims: the ruled form for now (707 Q1 A).
- C5 (CRFsuite `FEAT.num`) and the PT2 weights' location (P1) keep step 2's
  locations ("not planned"); the user page says the two spellings.
