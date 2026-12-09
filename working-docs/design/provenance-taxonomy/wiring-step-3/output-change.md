---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the output change of the model readers (PR 3.3), before and after

See also: [pull-requests.md](pull-requests.md) (the plan, PR 3.3),
[claims.md](claims.md), [locations.md](locations.md),
[../wiring-step-2/flip-example.md](../wiring-step-2/flip-example.md) (the
same page for step 2), `scripts/content_sweep/_cs_entry_classes.py` (the
classes below), `docs/metadata-provenance-model-claims.md` (the user page).

Keys in this page are written as the code writes them on this branch,
in their plural form where the code has one (see "Not done").

Status (2026-12-09): built on the branch `model-readers-claim-form-2`, not
merged, no pull request. PR 3.4 (limits and failures as source records) and
PR 3.5 (the type of a model only when observed) are not built.

## What changed

Every entry a model file reader (GGUF, ONNX, Safetensors, Keras and HDF5,
NumPy, PyTorch, PT2, fastText, CRFsuite) writes leaves `legacy` and the
`Metadata provenance:` line for `field` of the `fields/2` statement and the
`Metadata provenance/2:` line, with the facets of [claims.md](claims.md) and
the locations of [locations.md](locations.md), the owner's four rulings of
2026-12-09 applied (pull-requests.md, last table). Kept in today's form, each
for a reason a page gives or with an owner question below: a licence (Q6,
step 7); a value read from several keys (GGUF `originators`; `datasets` from
numbered keys); a GGUF dataset's download URL composed from its Hub id (R9:
`Change: respelled` needs a `Tool` no ruling names); NumPy's constant type
(goes at PR 3.5, OP4). Dropped (Q3): `format_version`, `framework`,
`framework_version`.

Also: a file in a wheel or a Git URL's repository is named in its claims by
its path there with the `Container` ("Use D", 2026-12-09); the
`wheel-name-conflict` line is said when a model's records name the wheel, a
source outcome or a claim; the name made from a file's name is a
`file-name-stem` claim of that file (X1), a cut name `Change: cut` (X2); the
merge tells a generated value by the technique (`label-summary`,
`format-implied`) of its claim. A fix found on the way:
`escape_lone_surrogates_in` (`core/untrusted_text.py`) gave back a plain
`str` for every value of a dict it rebuilt, so one lone surrogate in a model
file's key turned every claim of that model into an entry of today's form.

## One real example per reader family

From the sweep's saved SBOMs (`annotation-full`; base `main` a58496af, head
this branch), the entry under the statement's map named first:

| Fixture | Key | Before (`legacy`) | After (`field`) |
| --- | --- | --- | --- |
| GGUF `stories260K.gguf` | `properties.GGUF.version` | `{"location": "GGUF.version"}` | `"location": "header/version"`, `originator`, `declared` |
| GGUF `stories260K.gguf` | `format_version` | `{"location": "GGUF.version"}` | none (Q3) |
| ONNX `squeezenet1.1-7.onnx` | `properties.opset.ai.onnx` | `{"location": "opset.ai.onnx"}` | `"location": "/opset_import/0/version"` |
| Safetensors `marian-tiny-random` | `properties.format` | `{"location": "__metadata__.format"}` | `"location": "#/__metadata__/format"` |
| HDF5 `example-model.h5` | `inputs` | `{"location": "model_config.config.layers[InputLayer].config.batch_shape"}` | `"location": "/@model_config#/config/layers/0/config/batch_shape"` |
| HDF5 `example-model.h5` | `properties.layer_count` | `{"location": "model_config.config.layers (count)"}` | `/@model_config#/config/layers`, `sbom-tool`, `derived`, `element-count`, `measured` |
| Keras `example-model.keras` | `properties.date_saved` | `{"location": "metadata.json date_saved"}` | `"location": "metadata.json#/date_saved"` |
| NumPy `example-model-v1.npy` | `properties.header_encoding` | `{"location": ".npy header encoding (from format version)"}` | `header/version[bytes 6-7]`, `derived`, `code-lookup` (ruling 4) |
| PyTorch `example-model.pt` | `type_of_model` | `{"location": "entire_model/data.pkl (fickling)"}` | `entire_model/data.pkl`, `parsed`, `"tool": "fickling 0.1.12"` (ruling 1) |
| PT2 `example-model.pt2` | `inputs` | `{"location": "models/model.json signature.input_specs user_input"}` | `rich_model/models/model.json#/graph_module/signature/input_specs`, `"note": "kind user_input"` (rulings 2, 3) |
| fastText `lid.176.ftz` | `outputs` | `{"location": "labels (supervised class count)", "method": "derived_from_format"}` | `dictionary`, `sbom-tool`, `synthesized`, `format-implied`, `inferred` |
| CRFsuite `complete.crfsuite` | `name` | `{"method": "file_name_stem", "source": "Pitloom generator"}` | `"source": "complete.crfsuite"`, `"kind": "artifact-name"`, `file-name-stem`, `inferred` |
| wheel `sweepdemo-0.1.0` | `parameter_count` | `"source": "model.safetensors"` | `"source": "sweepdemo/model.safetensors"`, `"container": "sweepdemo-0.1.0-py3-none-any.whl"` |

Every "before" entry also names its source file (`"source"`); every "after"
record also has `"kind": "artifact-content"` unless shown.

## The sweep (2026-12-09)

`scripts/content_sweep`, offline, Python 3.10, macOS, base `git archive
a58496af src` (`origin/main`, merged into this branch), head this branch,
`--only 'model-*' --only 'wheel-sweepdemo-*' --expect-diff --expect-kinds
digest,count,outcome --expect-writers W1,W2,W3,W4 --jobs 2`; then
`_cs_entry_classes.py OUT`.

- 128 runs a side (29 model cases: the 27 fixtures, the generated GGUF and
  the Git LFS pointer; 3 wheel cases; four settings each);
  the Git LFS pointer case ends as expected (exit 1, no SBOM) on both sides.
- Bytes: 124 SBOMs differ (every usable one); stdout, stderr and exit status
  equal in every run.
- Graphs (a session script over the saved SBOMs): every element id and every
  `Annotation-n` the same; nothing differs but 93 model elements' `comment`
  and 93 Annotations' `statement`.
- Content-fact records: digest 308, count 204, outcome 8 a side; 80
  `provenance-changed` (76 header-stated counts and Pitloom's `layer_count`
  and `array_count` now claims, 4 the wheel's parameter count with its
  `Container`), none `value-changed`, `record-added` or `record-lost`; 0
  inputs that lost every record.
- Entries (`_cs_entry_classes.py`), one per (run, element, key): 876
  `claim-form`, 4 `claim-form-contained` (the wheel's `properties.format`),
  96 `claim-form-stem-name` (24 runs, four settings), 4 `container-named`
  (the wheel's parameter count), 112 `dropped-ruled`, **0 `unexplained`**.
  A loss is `unexplained` by construction, a comment entry with no `/2`
  counterpart too, so no entry left the comment at any `detail`.
- `dropped-ruled`, `both-full`: `format_version` 17 (16 fixtures and the
  generated GGUF), `framework` 8 (7 and the wheel's Safetensors file),
  `framework_version` 3: the 26 entries on 22 corpus SBOMs of the plan, plus
  the generated GGUF and the wheel. No other entry was dropped.
- Sizes: SBOM bytes 830,742 to 935,739 over 124 SBOMs (+12.6 %).

## Not done, and why

- Singular keys (flip-rulings.md, 2026-12-09: "each key changes in its own
  area's output-change PR"). The keys of the model readers in the plural
  (`originators`, `hyperparameters.<key>`, `inputs`, `outputs`, `datasets`,
  `properties.<key>` and Pitloom's own sub-keys `archive_contents`,
  `labels`, `tags`) keep their spelling: no page names their singular, and
  step 5 shows `property.*`, `archive_content`, `label`, `tag` as proposed,
  not ruled. An owner question.
- OP5 (the stand-in name `unknown`, `"stand_in": {"name":
  "stand-in-name"}`): no writer of a `stand_in` mark exists on `main`, and
  the name feeds the element id (the "owed" check): left for a later PR.
- A location of several keys is kept in today's form: a claim string holds
  one text, and the `fields/2` record is made from it, so the ruled JSON
  list cannot reach the record (step 2's ONNX parameter count writes the
  joined text as one string).
- The `Container` of a wheel whose name is over its cap is the kind word
  `wheel` with no `Note` in the claims (its source outcome has the `Note`).
- C5 (CRFsuite `FEAT.num`) and the PT2 weights' location (P1) keep step 2's
  locations (pull-requests.md, "not planned").
