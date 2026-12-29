---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Basis of derived values: measured or declared

See also:
[basis-who-says.md](../design/provenance-taxonomy/basis-who-says.md) (the
ruling), [basis.md](../design/provenance-taxonomy/basis.md) (the six
values), [model-claims-replay/mapping.md](model-claims-replay/mapping.md)
(rows d3 and d4, where the question came up),
[model-format-mapping-parity.md](model-format-mapping-parity.md).

The readers and tables of the old form named below (`states_same_fact`,
`technique_for_was`, `_fragments_flip_project.py`, `test_legacy_entry.py`) went
with `old-form-removal`.

What was built for the rulings of 2026-12-17: a value Pitloom computed
from what the artefact states is `Basis: declared`; `measured` is kept
for what Pitloom itself read or counted; a count the artefact states
and Pitloom takes as it is is the originator's (`stated-count`). The
inventory of writers, each decision, what changed in the output, the
tie-break finding, the sweep and the cases left for the owner.

## What the code does

- `pitloom.core.claim.derived_basis.derived_basis(inputs)` gives the basis
  of a derived value: the weakest of the bases of its inputs, `measured`
  over `declared`. An empty list, or another basis, is an
  `InternalError`.
- `extract/ai_model/_content_claims.py` has two makers of a `derived`
  claim, both through that helper: `measured_claim` (Pitloom read or
  counted the things) and `from_stated_claim` (Pitloom computed the
  value from what the file states). A model reader names one and spells
  no basis. Inside the model readers one helper decides the basis of a
  derived value.
- A third maker, `stated_count_claim`, is no derivation: a count the
  file states and Pitloom takes as it is, counting nothing, is the
  file's own statement (`originator`, `stated-count`, `declared`, no
  `Method`). `feature_count_claim` (CRFsuite) and `array_length_claim`
  for an array not walked go through it.
- A GGUF array says whether its elements were walked
  (`formats/gguf_header.py`, `GgufArray.walked`): a string or a nested
  array is met one by one (its length prefix or head read to reach the
  next); elements of a fixed size are passed in one step of
  `count * size` bytes, the count only checked to fit in the file; an
  array the read did not reach the end of is not walked either.
  `array_length_claim(length_key, source, walked=)` takes
  `measured_claim` for a walked array and `stated_count_claim` for any
  other: one input, two shapes. `GgufFields` keeps the walked length
  keys only, and `GgufArray` has no `complete` field (nothing read it;
  a stop inside an array is in `GgufHeader.stop`). The value types of
  GGUF (codes, names, `SCALAR_FORMATS`) are in `formats/gguf_types.py`,
  split from `gguf_header.py` for its size.
- Outside the model readers every writer of a `derived`, `measured`
  claim spells the constant: the size of a `loom` dataset
  (`_loom_dataset_keys.py`), the hash default and the hashes a merge
  writes out (`assemble/spdx3/_run_record.py`,
  `_run_record_write_out.py`), an installed version
  (`core/dependency_claims.py`), and `tree_claim` and `_edge_claim` of
  `extract/env.py`, whose input is pipdeptree's report (edges Pitloom
  records as `detected`), a basis the helper has no order for ("For
  the owner", 9). None has a stated input, so the helper would decide
  nothing there. No value changed.
- `core/claim/_check.py`: `sbom-tool` may have `declared` when the method
  class is `derived`. Any other `sbom-tool` claim that is `declared`
  (`matched`, `synthesized`, no method) is still `tool-declared`.
  `ALLOWED_PAIRS` lists the pair; the generated schemas say the rule as
  an `if` (`scripts/claim_schemas/claim.py`).
- The legacy mapping rows of three old `Method` words follow
  (`tensor_element_sum` file route, `semver_bit_packed`,
  `crfsuite_model_type`: `sbom-tool`, `derived`, `declared`).
  `one_weight_per_feature` maps to the originator's `stated-count`.
  `array_length` keeps two rows: "each element met" (`element-count`,
  `measured`; the row was "whole array", but an array passed as one
  block is whole too) and "stated by the head" (the
  originator's `stated-count`; the row was "header budget", for the
  array not read to its end, and now covers the array passed as one
  block too, so no third row is needed). An entry of the old form
  still reads as the same fact as the claim (`states_same_fact`): an
  old `array_length` entry without `Evidence` agrees with both rows,
  one with `Evidence: declared` with the stated one only
  (`tests/core/test_legacy_entry.py`). The old role `detected` has a
  fifth reading. `Technique.was` of `stated-count` holds
  `one_weight_per_feature` only. `array_length` named a stated length
  too, but stays with `element-count`: an old word is listed under one
  technique (`technique_for_was` gives one answer,
  `test_no_old_value_is_claimed_by_two_techniques`), and the legacy
  rows, not `was`, hold both readings.
- The technique `stated-length` is renamed `stated-count` (owner,
  2026-12-17): one word for every count the artefact states and
  Pitloom takes as it is. No alias; the word was on `main` and in no
  release. Reach: the registry (`core/claim/_techniques.py`,
  `TECHNIQUE_STATED_COUNT`), the legacy rows, the generated schemas
  and term pages, `scripts/content_sweep/` (the shape names
  `W2:stated-count`, `W3:stated-count`), tests, the golden file,
  `docs/`, `skills/`. The pages of the wiring steps and
  `content-facts-sweep-flip.md` keep the old word as records of their
  date.

## Inventory: every writer of `Basis: measured` on `main`

Read at fcc6b87e. The test: did Pitloom read the things the value is of?

| Writer | Fact | Inputs | Was | Now | Why |
| --- | --- | --- | --- | --- | --- |
| `parameter_count.derived_parameter_count` -> `tensor_sum_claim`: GGUF `tensor_infos` | parameter count | the shape each tensor info states | measured | declared | the tensors are not read |
| the same: Safetensors `tensor shapes` | parameter count | the shapes of the JSON header | measured | declared | as above |
| the same: ONNX `graph.initializer`, `graph.sparse_initializer` | parameter count | each tensor's `dims` (an external data file is not read) | measured | declared | as above |
| the same: PT2 `model_weights_config.json` `tensor_meta.sizes` | parameter count | the sizes the weights config states | measured | declared | as above |
| `crfsuite.read_crfsuite` -> `feature_count_claim` | parameter count | the count the `FEAT` chunk header states (`FEAT.num`) | measured | declared, the originator's `stated-count` | a count taken from a header field as it is; the features are not read and nothing is computed (one weight per feature) |
| `record_looked_up` (`code-lookup`): CRFsuite `type_of_model` | the word for a header type | the type bytes the header states | measured | declared | a stated code, taken as it is and translated |
| the same: fastText `type_of_model`, `property.lossName`, `quantization` | the words for `args/model`, `args/loss`, `quant_input` | the stored codes and flag | measured | declared | as above |
| the same: NumPy `property.header_encoding` | the encoding a format version implies | the version bytes of the header | measured | declared | as above; see "For the owner", 3 |
| the same: ONNX `type_of_model` (`onnx_type.py`) | the word for an ONNX-ML operator | the `op_type` a node states | measured | declared | as above; see "For the owner", 2 |
| `gguf._quantization_claim` (`code-lookup`) | the name of a file type | the code `general.file_type` states | measured | declared | a statement about the tensors, which are not read |
| `_onnx_properties.record_version` (`packed-version`) | a version | the integer `model_version` states | measured | declared | decoded from a stated integer |
| `array_length_claim(walked=True)`: GGUF `<key>.length`, an array of strings or of arrays | array length | the entries, each met by the walk (`hop_strings` reads every length prefix, `pass_over` every nested head) | measured | measured | the entries were read |
| `array_length_claim(walked=False)`: the same, an array of fixed-size elements | array length | the count the array's head states; the walk steps over `count * size` bytes (`pass_over`), checked only to fit in the file (`array_head`) | measured | declared, the originator's `stated-count` | no element is read and nothing is counted: the shape of a cut array |
| `archive_member_count_claim`: PyTorch, PT2, Keras | member count | the names the ZIP central directory lists | measured | measured | the rows of the listing were read (as the rows of a tensor table) |
| `hdf5_config._read_layers`: Keras, HDF5 `layer_count` | layer count | the entries of `config.layers` | measured | measured | the entries were read |
| `numpy._read_npz_metadata`: `array_count` | array count | the `.npy` members the archive lists | measured | measured | the rows of the listing were read |
| `pytorch._read_raw_pickle`: `format_detail` (`format-signature`) | raw pickle | the file's first bytes | measured | measured | the bytes were read; see "For the owner", 4 |
| `_loom_dataset_keys`: `byte_size` (`byte-count`, `file-stat`) | a dataset's size | the bytes hashed, or `stat()` | measured | measured | the bytes, or the file system |
| `_run_record.hash_default`, `_run_record_write_out` (`content-hash`) | a hash | the bytes | measured | measured | the bytes were read |
| `core.evidence.LEVEL_BASIS` (`measured_stat`, `measured_read`) | a `Fact`'s level | the file system, the bytes | measured | measured | not a derivation from a statement |
| `dependency_claims.environment_version_claim` (`environment-inspection`) | an installed version | the installed environment | measured | measured | ruled 2026-12-09 for this field; see "For the owner", 5 |
| `extract/env.py` `tree_claim`, `_edge_claim` (no technique) | which packages are roots | pipdeptree's report, its edges `detected` | measured | measured | as above; see "For the owner", 9 |

Not a writer of `measured`: `array_length_claim(walked=False)` for a
length the header states, the array not read to its end, was and is
`originator`, `declared`, with no method (its technique renamed
`stated-count`). `not_measured_count_claim` keeps `tensor-element-sum` with
`not-measured`. The Hub's total stays `other-party`, `detected`.
`FIELD_DEFAULTS` `installed-versions` and the legacy rows of
`measured_read` and `measured_stat` stay.

## Inventory: stated, counted or computed

The ruling on stated counts (point 6 of
[basis-who-says.md](../design/provenance-taxonomy/basis-who-says.md))
asks of each count: did Pitloom count the things (`sbom-tool`,
`derived`, `element-count`, `measured`), take a stated count as it is
(`originator`, `stated-count`, `declared`), or compute the value from
statements (`sbom-tool`, `derived`, `declared`)? Every use of
`element-count`, `from_stated_claim` and `stated-count` in `src/`:

| Writer | Technique | What Pitloom does | Decision |
| --- | --- | --- | --- |
| `array_length_claim(walked=True)` (GGUF strings, nested arrays) | `element-count` | reads each element's length prefix or head | counted |
| `array_length_claim(walked=False)`, fixed-size elements | was `element-count` | steps over `count * size` bytes | stated and taken: `stated-count` |
| the same, an array not read to its end | `stated-count` (was `stated-length`) | stops inside the array | stated and taken, as before |
| `feature_count_claim` (CRFsuite `FEAT.num`) | was `element-count` | takes the header's count; the reader checks only that the chunk's stated size is that of so many features | stated and taken: `stated-count` |
| `archive_member_count_claim` (PyTorch, PT2, Keras) | `element-count` | `len()` of the names the central directory lists | counted |
| `hdf5_config._read_layers` (`layer_count`) | `element-count` | `len(config.layers)`, the list parsed | counted |
| `numpy._read_npz_metadata` (`array_count`) | `element-count` | counts the `.npy` members listed | counted |
| `tensor_sum_claim` (GGUF, Safetensors, ONNX, PT2) | `tensor-element-sum` | multiplies and sums stated shapes | computed |
| `not_measured_count_claim` | `tensor-element-sum`, `not-measured` | no value | unchanged |
| `record_looked_up`, `gguf._quantization_claim` | `code-lookup` | looks a word up from a stored code | computed |
| `_onnx_properties.record_version` | `packed-version` | unpacks a stored integer | computed |

So `element-count` has one basis again, `measured`: no count computed
from statements uses it. `from_stated_claim` is left with the three
computing techniques. The allowed-pair exception is unchanged in width
(`sbom-tool` with `declared` for `Method: derived` only;
`core/claim/_check.py`, `scripts/claim_schemas/claim.py`), and the
schemas regenerate with the technique's new name and definition only.

Not in reach, and unchanged: a key of the file whose value happens to
be a count (`property.GGUF.tensor_count`, `property.GGUF.kv_count`,
CRFsuite `property.num_features` at `FEAT/num`, `num_labels`,
`num_attributes`) is a plain statement read as
written (`originator`, `declared`, no technique), as every other key
("For the owner", 12).

## What changed in the output

Against `main`, in the Annotation and on the comment line. The word
after `Basis:` (`"basis"` in a claim record) goes from `measured` to
`declared` for every claim below; a stated count also changes its
asserter, loses its `Method` and takes the technique `stated-count`:

| Format | `sbom-tool`, `derived`: `measured` -> `declared` | `sbom-tool`, `derived`, `element-count`, `measured` -> `originator`, `stated-count`, `declared` |
| --- | --- | --- |
| GGUF | `parameter_count`, `quantization` | `property.<key>.length` of an array of fixed-size elements (`tokenizer.ggml.scores`, `tokenizer.ggml.token_type`, `clip.vision.image_mean`, `clip.vision.image_std`) |
| Safetensors | `parameter_count` | none |
| ONNX | `parameter_count`, `type_of_model` (an ONNX-ML graph), `version` (a bit-packed `model_version`) | none |
| PT2 | `parameter_count` | none |
| CRFsuite | `type_of_model` | `parameter_count` |
| fastText | `type_of_model`, `property.lossName`, `quantization` | none |
| NumPy `.npy` | `property.header_encoding` | none |
| NumPy `.npz`, Keras, HDF5, PyTorch | none | none |

A GGUF array not read to its end (reached with a lowered limit only)
changes its technique word alone: `stated-length` -> `stated-count`.

No value, key, location, message or exit status changes. The first
ruling reached things the owner did not name: every `code-lookup` and
`packed-version`.

## Consumers of the basis, checked

| Consumer | Finding |
| --- | --- |
| `core/evidence.py`, `record_fact`, `_BASIS_RANK` | ranks a `Fact` against a held entry for a hash or a byte size of a `loom` dataset only (`_loom_dataset.py`, `_loom_dataset_keys.py`); no model claim passes through it |
| `assemble/spdx3/_provenance_minimal.py`, `detail = "minimal"` | keeps a claim with a method or a technique, or of an asserter other than `originator`: every changed claim is kept as before |
| `assemble/spdx3/_fragments_evidence.py`, `_fragments_model_names.py` | drop a `not-measured` entry once the value is held: read `not-measured` only |
| `assemble/spdx3/_fragments_flip_project.py` (`states_same_fact`) | compares an old entry with a claim by the legacy rows: the rows were changed with the writers |
| a real 0.25.2 SBOM merged with a current one | keeps both forms of a GGUF array length, with a `fragment-conflict` warning: the field name changed from `properties.<key>.length` to `property.<key>.length` on `main` before this change, so the old entry never meets its claim. This change does not alter it; with the names respelt the old entry is dropped as covered. Left for its own task |
| a claim-form fragment written from `main` before this change | merged with this tree's document of the same model, it gives one `fragment-conflict` warning for the Annotation whose statement differs by the basis word, and the first file's statement stays; the claim form is in no release (0.25.2 wrote the old form), so only a fragment made from `main` in development meets this |
| "a declared value never gates a cap or a read" | no cap reads a claim's basis; a parameter count gates nothing (`PARAMETER_COUNT_CAP` bounds the sum itself) |
| `scripts/content_sweep/_cs_type_classes.py` | names the facets of the ONNX type claim: changed to `declared` |
| skills, `docs/` | `docs/metadata-provenance.md`, `metadata-provenance-model-claims.md` ("Measured or declared"), `ai-model-formats.md`, `ai-model-formats-fields.md`, `skills/sbom-generate/references/known-limitations-ai-models.md`; `docs/metadata-provenance-changes.md` has no row for a basis (0.25.2 wrote none) and gets none |

## The tie-break (point 5 of the ruling)

Recorded as the rule (`conflict.md`, rules 3 and 5); not built, as no
writer on `main` needs it:

- No code orders two claims of a parameter count by basis.
  `RULE_BASIS_ORDER` is a word of the vocabulary with no writer in `src/`.
- `core/field_conflict.py` writes `source-order` records for a project's
  metadata fields and a dependency's version only.
- No sidecar gives a parameter count: the only other source of one is the
  Hub's API (`other-party`, `detected`), on the Hub route, which reads no
  model file. So no element gets two counts in one run.
- After `loom merge`, two `parameters` entries of one model meet in
  `assemble/spdx3/_fragments_props.py` (`_merge_colliding_entry`): the
  entry merged first stays, with one `WARNING:` naming kept and dropped.
  That is an order of fragments, not of bases, and is unchanged.

## Before/after sweep

A scratch export of `origin/main` (6c2f5801) and this tree, each on 78
inputs: the 50 files under `tests/fixtures/aimodels/` (every format,
those no reader reads and two hostile HDF5 files among them), 24
project fixtures (`tests/fixtures/projects/`, to show nothing outside
the model readers moved) and 4 files written for the sweep (an ONNX
file with a bit-packed version, a raw pickle, two small GGUF files, one
of them refused by the reader in both trees). Each model file went
through `read_ai_model()` and `loom generate FILE -o -`
(`SOURCE_DATE_EPOCH` fixed); each project through `loom generate`.

Result (run after the second ruling, 2026-12-17): 40 reader claims
differ, and no other. 31 are computed values, each only `Basis:
measured` becoming `Basis: declared`; 9 are stated counts, each
`sbom-tool`, `derived`, `element-count`, `measured` becoming
`originator`, `stated-count`, `declared` with no `Method`. The same 40
differ in the SBOMs, twice each (the claim record of the Annotation and
the entry of the comment line: 80 in 25 files), compared record by
record and entry by entry; nothing else in stdout differs. Exit
statuses are the same (62 zero; 14 refused with exit 1, 13 of them a
part of a model directory given alone, which is no model file, and one
a project fixture with an invalid version; the hanging and the crashing
HDF5 file as before). Stderr is the same but for one line, which
differs between any two runs of one tree: the `WARNING:` of the raw
pickle relays fickling's text, which holds a memory address. 12
`measured` claims are unchanged: 11 `element-count` (4 GGUF arrays of
strings, 4 archive member counts, 2 layer counts, one `.npz` array
count) and one `format-signature`.

The 31 computed values (`sbom-tool`, `derived`; `measured` ->
`declared`):

| File | Field | Location | Technique |
| --- | --- | --- | --- |
| `crfsuite/complete.crfsuite`, `crfsuite/minimal.model` | `type_of_model` | `header/type[bytes 8-11]` | `code-lookup` |
| `fasttext/lid.176.ftz`, `fasttext/sentimentdemo.bin` | `property.lossName` | `args/loss` | `code-lookup` |
| the same two | `quantization` | `quant_input` | `code-lookup` |
| the same two | `type_of_model` | `args/model` | `code-lookup` |
| `gguf/ggml-vocab-bert-bge.gguf`, `gguf/ggml-vocab-phi-3.gguf`, `gguf/mmproj-tinygemma3.gguf` | `quantization` | `general.file_type` | `code-lookup` |
| `gguf/mmproj-tinygemma3.gguf`, `gguf/stories260K.gguf`, written `small.gguf` | `parameter_count` | `tensor_infos` | `tensor-element-sum` |
| `numpy/example-model-v1.npy`, `-v2.npy`, `-v3.npy` | `property.header_encoding` | `header/version[bytes 6-7]` | `code-lookup` |
| `onnx/encoder-model-q4f16.onnx`, `gpt2-tiny-decoder.onnx`, `light-inception-v2.onnx`, `resnet-tiny-beans.onnx`, `squeezenet1.1-7.onnx`, written `packed-version.onnx` | `parameter_count` | `graph.initializer, graph.sparse_initializer` | `tensor-element-sum` |
| `onnx/linear-classifier-ml.onnx` | `type_of_model` | `/graph/node/1/op_type` | `code-lookup` |
| written `packed-version.onnx` | `version` | `/model_version` | `packed-version` |
| `pytorch_pt2/example-model.pt2` | `parameter_count` | `data/weights/model_weights_config.json tensor_meta.sizes` | `tensor-element-sum` |
| `safetensors/` `marian-`, `phi-`, `speech2text-`, `vits-`, `whisper-tiny-random.safetensors` | `parameter_count` | `tensor shapes` | `tensor-element-sum` |

The 9 stated counts (`sbom-tool`, `derived`, `element-count`,
`measured` -> `originator`, `stated-count`, `declared`):

| File | Field | Location |
| --- | --- | --- |
| `crfsuite/complete.crfsuite`, `crfsuite/minimal.model` | `parameter_count` | `FEAT.num` |
| `gguf/ggml-vocab-phi-3.gguf`, `gguf/stories260K.gguf` | `property.tokenizer.ggml.scores.length` | `tokenizer.ggml.scores` |
| `gguf/ggml-vocab-bert-bge.gguf`, `gguf/ggml-vocab-phi-3.gguf`, `gguf/stories260K.gguf` | `property.tokenizer.ggml.token_type.length` | `tokenizer.ggml.token_type` |
| `gguf/mmproj-tinygemma3.gguf` | `property.clip.vision.image_mean.length`, `property.clip.vision.image_std.length` | `clip.vision.image_mean`, `clip.vision.image_std` |

Not reached by the sweep, and covered by tests only: a count over the cap
(`not-measured`; the GGUF library refuses a file whose tensor data would
run past its end, so a real file cannot state such a shape) and a GGUF
array the read did not reach the end of (it needs a lowered limit; its
technique word changed from `stated-length` to `stated-count`, nothing
else: `tests/extract/ai_model/test_gguf_bounds.py`).

## Tests

- `tests/core/claim/test_derived_basis.py`: the weakest input, each
  order, and each input refused as an `InternalError`: an unruled
  basis, `None` or a number among the inputs, a nested or unhashable
  one, and a value that is no collection of inputs (`None`, a bare
  word, bytes, a number).
- `tests/core/test_legacy_entry.py`: an old entry of each of the three
  `Method` words of a computed value is the fact of the `declared`
  claim (`states_same_fact`) and not of the `measured` one; an old
  entry of each count (`one_weight_per_feature`, `array_length` with
  and without `Evidence: declared`, `member_count`) is the fact of the
  claim of its reading, and never of a `derived`, `declared` count.
- `tests/core/claim/test_legacy_methods.py`: `array_length` has two
  rows, and `one_weight_per_feature` the facets of the stated one.
- `tests/extract/ai_model/formats/test_gguf_header.py`: which arrays
  say `walked`, over every fixed-size type of the reader's table (11
  codes, full and empty); `test_gguf_arrays.py`: each array of each
  GGUF fixture has the claim of its reading, from a pinned list of the
  fixtures' string arrays.
- `tests/core/claim/test_check.py`: `sbom-tool`, `derived`, `declared`
  breaks no rule; `sbom-tool` and `declared` with `matched`,
  `synthesized` or no method is `tool-declared`, one case each.
- `tests/extract/ai_model/test_basis_of_derived_values.py`: one row per
  writer on a fixture, the count `declared` while an entry count of the
  same file stays `measured` (GGUF, PT2); CRFsuite's count the
  originator's `stated-count` beside Keras's and NumPy's
  `element-count`, `measured`; two arrays of `stories260K.gguf`,
  `tokens` (strings) counted and `scores` (float32) stated; a stated
  array length and a stated feature count differ by the field only.
- The golden file and every pinned entry follow the rule.

## For the owner

Each is decided by the rule as written; the alternative is given.

1. **`sbom-tool` with `declared`.** The claim model refused the pair
   ("`sbom-tool` never has `declared`"). The ruling needs it, so it is
   allowed for `derived` only. Alternative: `Asserter: originator` with
   `Method: derived`, which breaks "a value Pitloom got by a method of
   its own is `sbom-tool`'s" and says the file stated a count it does not
   state.
2. **ONNX `type_of_model` from an operator.** Chosen `declared`: the node
   states its `op_type` and Pitloom looks the word up. Alternative
   `measured`: the node is the model's own structure, every node was
   walked, and no other part exists that the `op_type` describes.
3. **NumPy `header_encoding`.** Chosen `declared`: it follows from the
   version bytes the header states. Alternative `measured`: those two
   bytes are part of the file's signature, as the first bytes of a
   pickle are.
4. **PyTorch `format_detail` (`format-signature`).** Chosen `measured`:
   the first bytes are what makes the file a pickle, and Pitloom read
   them. Alternative `declared`: a signature is the file's statement of
   its format.
5. **A value read from the installed environment**
   (`environment-inspection`, the roots of the pipdeptree tree). Left
   `measured`, as ruled for it on 2026-12-09: this ruling replaces the
   2026-11-23 reading of a count from shapes. By "who says the fact" the
   version is what the installed metadata states, so `declared` is the
   alternative; that Pitloom observed which distribution is installed is
   the case for `measured`.
6. **CRFsuite's count.** Ruled 2026-12-17: the originator's
   `stated-count`, `declared`. The reader does check that the `FEAT`
   chunk's stated size is the size of that many features and that the
   chunk ends before the next, without reading a feature. Open beside
   it: the field is `parameter_count` and the file states a feature
   count; the two are equal because each feature stores one weight
   (`crf1d_model.c`), which is a fact of the format and not in the
   file. The claim now says the originator states the parameter count.
   Alternative: keep `Asserter: originator` and say the equivalence in
   a `Note`, or treat "one weight per feature" as a computation
   (`sbom-tool`, `derived`, `declared`, with a technique of its own).
7. **ZIP member counts** stay `measured`, as the rows of a listing read.
   A central directory is also the archive's statement of its members;
   Pitloom does not check each local header.
8. **A count summed from shapes against the Hub's total.** Until now
   Pitloom's stood, as `measured` over `detected`. Now one is `declared`
   and one `detected`, and the ruling orders only two claims of the same
   basis. No route puts both on one element, so nothing is built.
9. **`derived` from a `detected` or `inferred` input** has no order in
   `derived_basis`. One writer has such an input: `extract/env.py`
   (`tree_claim`, `_edge_claim`) derives "no package requires it" from
   pipdeptree's report, whose edges Pitloom records as `matched`,
   `detected`. It spells `measured`, as ruled on 2026-12-09 (point 5),
   and does not go through the helper. To rule: where `detected` stands
   among the inputs, and so whether that claim is `measured`.
10. **No check ties a technique to a basis.** `sbom-tool`, `derived`,
    `declared` with `content-hash`, `byte-count`, `file-stat`,
    `format-signature` or no technique breaks no rule and meets the
    schema. A table of the techniques that are `measured` by their
    definition would refuse these; `element-count` is now one of them
    (five). Not built. Two gaps the third review showed, both passing
    `claim_problems` and the schema today: `sbom-tool`, `derived`,
    `declared` with `element-count` or `content-hash`; and `sbom-tool`
    with `stated-count` and no method, with `measured`, `detected` or
    `inferred`.
11. **A GGUF array of fixed-size elements.** Ruled 2026-12-17: the
    length is the count the array's head states, taken as it is, so
    the originator's `stated-count`, `declared`, the shape of an array
    not read to its end. An empty array follows its element type
    (strings and nested arrays: Pitloom's `element-count`, `measured`,
    with nothing to read either way; any other type code, an unknown
    one too: `stated-count`). Alternative for the empty array: always
    `stated-count`, as no element was met.
12. **A key whose value is a count.** `property.GGUF.tensor_count`,
    `property.GGUF.kv_count`, CRFsuite's `property.num_features` (at
    `FEAT/num`, the same header field as the parameter count at
    `FEAT.num`), `num_labels` and `num_attributes` are written as any
    key read as it is: `originator`, `declared`, no technique. Seen in
    the third review: one CRFsuite SBOM states the same header field
    twice, `property.num_features` at `Location: FEAT/num` with no
    technique and `parameter_count` at `Location: FEAT.num` with
    `stated-count` (the two spellings of the location predate this
    branch). The
    ruling's words ("every count the artefact states") could reach
    them. Left: `stated-count` marks a count Pitloom records as a fact
    of its own naming (a length, a parameter count), and a key's value
    is copied whatever it means. Alternative: `stated-count` on every
    key known to hold a count, which needs a list of such keys per
    format.
13. **A cut array and a whole one now read alike.** An array not read
    to its end and an array of fixed-size elements have the same
    claim; only the `WARNING:` of the cut (and the `truncated`
    Annotation) tells them apart. Both rest on the head's count, so
    the claim says the same of both. Alternative: a `Note` on the cut
    one.

## Dated records left as written

The pages of the wiring steps (`wiring-step-2/`, `wiring-step-3/`,
`combined-review-2026-12-09/`) show `Basis: measured` for these claims as
it was ruled and built then. They are records of their date and were not
changed.
