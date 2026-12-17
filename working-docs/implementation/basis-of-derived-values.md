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

What was built for the ruling of 2026-12-17: a value Pitloom derived from
what the artefact states is `Basis: declared`; `measured` is kept for what
Pitloom itself read or counted. The inventory of writers, each decision,
what changed in the output, the tie-break finding, the sweep and the
cases left for the owner.

## What the code does

- `pitloom.core.claim.derived_basis.derived_basis(inputs)` gives the basis
  of a derived value: the weakest of the bases of its inputs, `measured`
  over `declared`. An empty list, or another basis, is an
  `InternalError`.
- `extract/ai_model/_content_claims.py` has two makers of a `derived`
  claim, both through that helper: `measured_claim` (Pitloom read or
  counted the things) and `from_stated_claim` (Pitloom worked the value
  out from what the file states). A model reader names one and spells
  no basis.
- A GGUF array says whether its elements were walked
  (`formats/gguf_header.py`, `GgufArray.walked`): a string or a nested
  array is met one by one (its length prefix or head read to reach the
  next); elements of a fixed size are passed in one step of
  `count * size` bytes, the count only checked to fit in the file.
  `array_length_claim` takes `measured_claim` for a walked array and
  `from_stated_claim` for the other.
- Outside the model readers, four writers of a `derived`, `measured`
  claim go through the helper with a `measured` input: the size of a
  `loom` dataset (`_loom_dataset_keys.py`), the hash default and the
  hashes a merge writes out (`assemble/spdx3/_run_record.py`,
  `_run_record_write_out.py`) and an installed version
  (`core/dependency_claims.py`). Two spell `measured` themselves:
  `tree_claim` and `_edge_claim` of `extract/env.py`, whose input is
  pipdeptree's report (edges Pitloom records as `detected`), a basis
  the helper has no order for ("For the owner", 9). No value changed.
- `core/claim/_check.py`: `sbom-tool` may have `declared` when the method
  class is `derived`. Any other `sbom-tool` claim that is `declared`
  (`matched`, `synthesized`, no method) is still `tool-declared`.
  `ALLOWED_PAIRS` lists the pair; the generated schemas say the rule as
  an `if` (`scripts/claim_schemas/claim.py`).
- The legacy mapping rows of the four old `Method` words follow
  (`tensor_element_sum` file route, `one_weight_per_feature`,
  `semver_bit_packed`, `crfsuite_model_type`), and `array_length` has a
  third row (a whole array passed as one block: `declared`), so a
  fragment of the old form still reads as the same fact as the claim
  (`states_same_fact`). The old role `detected` has a fifth reading.

## Inventory: every writer of `Basis: measured` on `main`

Read at fcc6b87e. The test: did Pitloom read the things the value is of?

| Writer | Fact | Inputs | Was | Now | Why |
| --- | --- | --- | --- | --- | --- |
| `parameter_count.derived_parameter_count` -> `tensor_sum_claim`: GGUF `tensor_infos` | parameter count | the shape each tensor info states | measured | declared | the tensors are not read |
| the same: Safetensors `tensor shapes` | parameter count | the shapes of the JSON header | measured | declared | as above |
| the same: ONNX `graph.initializer`, `graph.sparse_initializer` | parameter count | each tensor's `dims` (an external data file is not read) | measured | declared | as above |
| the same: PT2 `model_weights_config.json` `tensor_meta.sizes` | parameter count | the sizes the weights config states | measured | declared | as above |
| `crfsuite.read_crfsuite` -> `feature_count_claim` | parameter count | the count the `FEAT` chunk header states (`FEAT.num`) | measured | declared | a count taken from a header field; the features are not read |
| `record_looked_up` (`code-lookup`): CRFsuite `type_of_model` | the word for a header type | the type bytes the header states | measured | declared | a stated code, taken as it is and translated |
| the same: fastText `type_of_model`, `property.lossName`, `quantization` | the words for `args/model`, `args/loss`, `quant_input` | the stored codes and flag | measured | declared | as above |
| the same: NumPy `property.header_encoding` | the encoding a format version implies | the version bytes of the header | measured | declared | as above; see "For the owner", 3 |
| the same: ONNX `type_of_model` (`onnx_type.py`) | the word for an ONNX-ML operator | the `op_type` a node states | measured | declared | as above; see "For the owner", 2 |
| `gguf._quantization_claim` (`code-lookup`) | the name of a file type | the code `general.file_type` states | measured | declared | a statement about the tensors, which are not read |
| `_onnx_properties.record_version` (`packed-version`) | a version | the integer `model_version` states | measured | declared | decoded from a stated integer |
| `array_length_claim(declared=False, walked=True)`: GGUF `<key>.length`, an array of strings or of arrays | array length | the entries, each met by the walk (`hop_strings` reads every length prefix, `pass_over` every nested head) | measured | measured | the entries were read |
| `array_length_claim(declared=False, walked=False)`: the same, an array of fixed-size elements | array length | the count the array's head states; the walk steps over `count * size` bytes (`pass_over`), checked only to fit in the file (`array_head`) | measured | declared | no element is read: the evidence of the CRFsuite count |
| `archive_member_count_claim`: PyTorch, PT2, Keras | member count | the names the ZIP central directory lists | measured | measured | the rows of the listing were read (as the rows of a tensor table) |
| `hdf5_config._read_layers`: Keras, HDF5 `layer_count` | layer count | the entries of `config.layers` | measured | measured | the entries were read |
| `numpy._read_npz_metadata`: `array_count` | array count | the `.npy` members the archive lists | measured | measured | the rows of the listing were read |
| `pytorch._read_raw_pickle`: `format_detail` (`format-signature`) | raw pickle | the file's first bytes | measured | measured | the bytes were read; see "For the owner", 4 |
| `_loom_dataset_keys`: `byte_size` (`byte-count`, `file-stat`) | a dataset's size | the bytes hashed, or `stat()` | measured | measured | the bytes, or the file system |
| `_run_record.hash_default`, `_run_record_write_out` (`content-hash`) | a hash | the bytes | measured | measured | the bytes were read |
| `core.evidence.LEVEL_BASIS` (`measured_stat`, `measured_read`) | a `Fact`'s level | the file system, the bytes | measured | measured | not a derivation from a statement |
| `dependency_claims.environment_version_claim` (`environment-inspection`) | an installed version | the installed environment | measured | measured | ruled 2026-12-09 for this field; see "For the owner", 5 |
| `extract/env.py` `tree_claim`, `_edge_claim` (no technique) | which packages are roots | pipdeptree's report, its edges `detected` | measured | measured | as above; see "For the owner", 9 |

Not writers, unchanged: `array_length_claim(declared=True)` (a length the
header states, the array not read to its end) is `originator`,
`stated-length`, `declared`, with no method: the file states the field's
own value. `not_measured_count_claim` keeps `tensor-element-sum` with
`not-measured`. The Hub's total stays `other-party`, `detected`.
`FIELD_DEFAULTS` `installed-versions` and the legacy rows of
`measured_read` and `measured_stat` stay.

## What changed in the output

Only the word after `Basis:` (`"basis"` in a claim record), from
`measured` to `declared`, in the Annotation and on the comment line:

| Format | Claims that changed |
| --- | --- |
| GGUF | `parameter_count`, `quantization`, `property.<key>.length` of an array of fixed-size elements (`tokenizer.ggml.scores`, `tokenizer.ggml.token_type`, `clip.vision.image_mean`, `clip.vision.image_std`) |
| Safetensors | `parameter_count` |
| ONNX | `parameter_count`, `type_of_model` (an ONNX-ML graph), `version` (a bit-packed `model_version`) |
| PT2 | `parameter_count` |
| CRFsuite | `parameter_count`, `type_of_model` |
| fastText | `type_of_model`, `property.lossName`, `quantization` |
| NumPy `.npy` | `property.header_encoding` |
| NumPy `.npz`, Keras, HDF5, PyTorch | none |

No value, key, location, technique, message or exit status changes. The
rule reached five things the owner did not name: the CRFsuite count
(`element-count` from a header field), the length of a GGUF array of
fixed-size elements, every `code-lookup`, and `packed-version`.

## Consumers of the basis, checked

| Consumer | Finding |
| --- | --- |
| `core/evidence.py`, `record_fact`, `_BASIS_RANK` | ranks a `Fact` against a held entry for a hash or a byte size of a `loom` dataset only (`_loom_dataset.py`, `_loom_dataset_keys.py`); no model claim passes through it |
| `assemble/spdx3/_provenance_encoders.py`, `detail = "minimal"` | keeps a claim with a method or a technique, or of an asserter other than `originator`: every changed claim is kept as before |
| `assemble/spdx3/_fragments_evidence.py`, `_fragments_model_names.py` | drop a `not-measured` entry once the value is held: read `not-measured` only |
| `assemble/spdx3/_fragments_flip_project.py` (`states_same_fact`) | compares an old entry with a claim by the legacy rows: the rows were changed with the writers |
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

A scratch checkout of `origin/main` (fcc6b87e) and this tree, each on 58
inputs: the 30 files under `tests/fixtures/aimodels/` (every format, two
hostile HDF5 files), 24 project fixtures (`tests/fixtures/projects/`, to
show nothing outside the model readers moved) and 4 files written for
the sweep (an ONNX file with a bit-packed version, a raw pickle, two
small GGUF files, one of them refused by the reader in both trees). Each
model file went through `read_ai_model()` and `loom generate FILE -o -`
(`SOURCE_DATE_EPOCH` fixed); each project through `loom generate`.

Result (run again after the review, 2026-12-17): 40 reader claims
differ, each only by `Basis: measured` becoming `Basis: declared`; the
same 40 differ in the SBOMs, twice each (the Annotation and the comment
line: 80 words in 25 files), and nothing else in stdout. Exit statuses are the same (55 zero; a project fixture with an
invalid version, the hanging and the crashing HDF5 file as before).
Stderr is the same but for one line, which differs between any two runs
of one tree: the `WARNING:` of the raw pickle relays fickling's text,
which holds a memory address (`<pickletools.OpcodeInfo object at
0x...>`). 12 `measured` claims are unchanged: 11 `element-count` (4
GGUF arrays of strings, 4 archive member counts, 2 layer counts, one
`.npz` array count) and one `format-signature`.

Per format, the 40 claims: GGUF 12 on the fixtures (2 sums, 3
`code-lookup`, 7 array lengths) and 1 on the written `small.gguf` (a
sum); ONNX 6 on the fixtures (5 sums, 1 `code-lookup`) and 2 on the
written file (a sum, the version); fastText 6; Safetensors 5; CRFsuite
4 (2 counts, 2 `code-lookup`); NumPy 3; PT2 1.

| File | Field | Location | Technique |
| --- | --- | --- | --- |
| `crfsuite/complete.crfsuite`, `crfsuite/minimal.model` | `parameter_count` | `FEAT.num` | `element-count` |
| the same two | `type_of_model` | `header/type[bytes 8-11]` | `code-lookup` |
| `fasttext/lid.176.ftz`, `fasttext/sentimentdemo.bin` | `property.lossName` | `args/loss` | `code-lookup` |
| the same two | `quantization` | `quant_input` | `code-lookup` |
| the same two | `type_of_model` | `args/model` | `code-lookup` |
| `gguf/ggml-vocab-bert-bge.gguf`, `gguf/ggml-vocab-phi-3.gguf`, `gguf/mmproj-tinygemma3.gguf` | `quantization` | `general.file_type` | `code-lookup` |
| `gguf/mmproj-tinygemma3.gguf`, `gguf/stories260K.gguf`, written `small.gguf` | `parameter_count` | `tensor_infos` | `tensor-element-sum` |
| `gguf/ggml-vocab-phi-3.gguf`, `gguf/stories260K.gguf` | `property.tokenizer.ggml.scores.length` | `tokenizer.ggml.scores` | `element-count` |
| `gguf/ggml-vocab-bert-bge.gguf`, `gguf/ggml-vocab-phi-3.gguf`, `gguf/stories260K.gguf` | `property.tokenizer.ggml.token_type.length` | `tokenizer.ggml.token_type` | `element-count` |
| `gguf/mmproj-tinygemma3.gguf` | `property.clip.vision.image_mean.length`, `property.clip.vision.image_std.length` | `clip.vision.image_mean`, `clip.vision.image_std` | `element-count` |
| `numpy/example-model-v1.npy`, `-v2.npy`, `-v3.npy` | `property.header_encoding` | `header/version[bytes 6-7]` | `code-lookup` |
| `onnx/encoder-model-q4f16.onnx`, `gpt2-tiny-decoder.onnx`, `light-inception-v2.onnx`, `resnet-tiny-beans.onnx`, `squeezenet1.1-7.onnx`, written `packed-version.onnx` | `parameter_count` | `graph.initializer, graph.sparse_initializer` | `tensor-element-sum` |
| `onnx/linear-classifier-ml.onnx` | `type_of_model` | `/graph/node/1/op_type` | `code-lookup` |
| written `packed-version.onnx` | `version` | `/model_version` | `packed-version` |
| `pytorch_pt2/example-model.pt2` | `parameter_count` | `data/weights/model_weights_config.json tensor_meta.sizes` | `tensor-element-sum` |
| `safetensors/` `marian-`, `phi-`, `speech2text-`, `vits-`, `whisper-tiny-random.safetensors` | `parameter_count` | `tensor shapes` | `tensor-element-sum` |

Not reached by the sweep, and covered by tests only: a count over the cap
(`not-measured`; the GGUF library refuses a file whose tensor data would
run past its end, so a real file cannot state such a shape) and a GGUF
array length a header states (`stated-length`; it needs a lowered
limit). Neither writer changed.

## Tests

- `tests/core/claim/test_derived_basis.py`: the weakest input, each
  order, and each input refused (`None` and a number too, as an
  `InternalError`).
- `tests/core/test_legacy_entry.py`: an old entry of each of the four
  `Method` words, and of `array_length`, is the fact of the `declared`
  claim (`states_same_fact`), and not of the `measured` one but for an
  array length.
- `tests/extract/ai_model/formats/test_gguf_header.py`: which arrays
  say `walked`; `test_gguf_arrays.py`: each array of each GGUF fixture
  has the basis of its element type.
- `tests/core/claim/test_check.py`: `sbom-tool`, `derived`, `declared`
  breaks no rule; `sbom-tool` and `declared` with `matched`,
  `synthesized` or no method is `tool-declared`, one case each.
- `tests/extract/ai_model/test_basis_of_derived_values.py`: one row per
  writer of a derived value on a fixture, the count `declared` while an
  entry count of the same file stays `measured` (GGUF, PT2); CRFsuite's
  `element-count` `declared` beside Keras's and NumPy's `measured`; two
  arrays of `stories260K.gguf`, `tokens` (strings) `measured` and
  `scores` (float32) `declared`.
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
6. **CRFsuite's count.** Chosen `declared`. The reader does check that
   the `FEAT` chunk's stated size is the size of that many features and
   that the chunk ends before the next, without reading a feature.
   Alternative `measured`, if that check counts as reading the rows.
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
    definition (those four) would refuse these and leave
    `element-count`, which has both, alone. Not built.
11. **A GGUF array of fixed-size elements.** Chosen `declared`: the
    length is the count the array's head states, and the walk reads no
    element. The ruling's table had "an array's entry count" as read,
    which holds for an array of strings or of arrays only
    ([basis-who-says.md](../design/provenance-taxonomy/basis-who-says.md),
    the note under the table). Alternative `measured`, if the check
    that `count * size` bytes fit in the file counts as reading. An
    empty array follows its element type (strings `measured`, with
    nothing to read either way; an unknown type code `declared`).

## Dated records left as written

The pages of the wiring steps (`wiring-step-2/`, `wiring-step-3/`,
`combined-review-2026-12-09/`) show `Basis: measured` for these claims as
it was ruled and built then. They are records of their date and were not
changed.
