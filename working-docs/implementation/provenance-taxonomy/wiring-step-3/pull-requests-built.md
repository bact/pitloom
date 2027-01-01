---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: what PR 3.0 to PR 3.2 built (merged, 699 and 706), and PR 3.5 (merged, 726)

See also: [pull-requests.md](../../../design/provenance-taxonomy/wiring-step-3/pull-requests.md) (the plan these sections
report on, split from it to keep it within its size),
[output-change.md](../../../design/provenance-taxonomy/wiring-step-3/output-change.md) (PR 3.3),
[claims.md](../../../design/provenance-taxonomy/wiring-step-3/claims.md),
[locations.md](../../../design/provenance-taxonomy/wiring-step-3/locations.md),
[limits-built.md](limits-built.md) and
[limits-built-proof.md](limits-built-proof.md) (row 3.4, #728, merged).

Keys in this page are in their plural form, as written then; PR 3.3 makes
them singular.

## Built: PR 3.0 (in part) and PR 3.1 (2026-12-09)

Merged as 699 (branch `model-reader-typed-claims`, from `main` 4b589ae3). Built before PR 2.3b, as `main` has the shared printer since
PR 694: `legacy_claim_entry(claim, LegacyForm)` prints today's string
(the section "Why 3.1 and 3.2 need 2.3b's final shape" above predates
it).

PR 3.0, built: `SourceRef.location` takes a tuple (a JSON list in
`claim_record`, read back by `parse_claim_record` and
`parse_fields_statement_v2`; joined by `, ` in the string, which reads
back as one string; `location_text`); `format-signature` (`derived`,
no old word) and `tool-incompatible` (class not able, not provisional);
the `hub_dataset_id` rows `GGUF name` and `GGUF location` (kind
`artifact-content`); in `extract/ai_model/_content_claims.py`
`model_claim` (the `(Claim, LegacyForm)` pair), `record_key_claims`
(the claim version of `record_dict_field_provenance`; the Hub route
keeps the old helper until step 6), `measured_claim`, `json_pointer`,
`keys_location`, `archive_contents_claim`. Not built: the outcome `partial`, the reasons
`over-reader-field-limit`, `over-reader-model-limit`,
`source-malformed`, `format-unsupported` and the `outcome_problems` and
`_bounds` changes (PR 2.4 changes the outcomes now; they wait for it,
and no 3.1 claim needs them).

PR 3.1, converted, every site of the list: GGUF G1 to G4, G6, G7, G9,
L1, L2, D1 to D4; Safetensors S2, S3, S4 (not its `framework`), S5;
ONNX O1 to O4, O6 to O11; the archive listing A1 (every caller). Not
converted, by the plan: G10, O5 and S4's `framework` (no claim; the
entries go at PR 3.3). Locations: the GGUF key as written, the header
counts `header/version`, `header/tensor_count`, `header/kv_count`
(proposed in [locations.md](../../../design/provenance-taxonomy/wiring-step-3/locations.md), not ruled);
`#/__metadata__/<key>` (JSON Pointer, `~0`, `~1`); ONNX by OP1,
`/metadata_props/<i>/value` and `/opset_import/<i>/version` at the
entry kept; G4 and G9 a list of the keys read (OP7; G9: the keys each
kept dataset was read from, its later spellings too; for an entry named
by the Hub id `gguf-py` wrote, its `name` key with its `repo_url`, as the
name shows the URL is `gguf-py`'s; a Hub dataset page's entry reads its
`repo_url` only). G3 is `derived`,
`code-lookup`, except a code the enum does not know (its number, read);
O9 with the SemVer flag `packed-version`; O4 split `list-split` with
`Change: split`; D1's name `url-path`; A1 `Change: cut` over 20 names.

Deferred, with the reason (facets that need an output or model change,
or a later PR):

| Site | Facet | Why | To |
|---|---|---|---|
| G9 | `Change: cut` past 1000 datasets (F8) | a limit's record | 3.4 |
| O4 | `Change: cut` past the parts bound (F6) | a limit's record | 3.4 |
| D1 | `download_url` from the id: ~~`Written` and `Change: respelled`~~ (superseded by Q-d: C, then Q-d: A, 2026-12-09: `identifier-composition`, no `Written`, no `Tool`) | ~~rule R9 needs a `Tool` on `respelled`~~ | 3.3: built |
| O1, O3, O4 | a key in `Note` | optional by OP1; no note written | 3.3 |
| L1, L2, O3, S3 | the licence's written form | step 7 (question Q6) | step 7 |

Proof: `loom model <file> --offline`, `SOURCE_DATE_EPOCH=1767225600`,
the 27 fixtures named one by one, three configurations (`annotation`
`full`, `comment` `full`, `annotation` `minimal`), base (`git archive`
of `origin/main`) and head: 81 pairs, SBOM bytes, stderr and exit code
equal (stdout differs only by the output path); entries per site equal
in both trees (297 on the model elements; reached converted sites: A1
4, G1 7, G3 3, G6 29, G7 57, O1 13, O2 2, O6 4, O7 3, O10 5, O11 5, S5 5;
S4's 5 are its `framework`); the golden file unchanged. The sites no
fixture reaches (G2, G4, G9, L1, L2, D1 to D4, S2, S3, S4's other
fields, O3, O4, O8, O9) are pinned by the strings of
`tests/extract/ai_model/test_model_reader_claims*.py`, whose string
tests pass on the base tree too and whose facets tests fail there.

## Built: PR 3.0a (in part) and PR 3.2 (2026-12-09)

On the branch `model-reader-claims-rest`, from `main` c0b35115, not
merged. Output-neutral.

PR 3.2, converted: HDF5 H3, H4 (`Change: cut` when the raw text is
cut); the model config K1, K2, K3a (`element-count`), K3b to K3d, K4;
Keras KC1, KT1, KT2; NumPy N2 (`code-lookup`), N3, N4
(`element-count`); PyTorch Y2, Y4 (`parsed`, `Tool` fickling) and Y3
(`format-signature`, its first user); PT2 Q1 to Q7, Q10 to Q12;
fastText T1 to T7; CRFsuite C3, C4, C6, C7. Not converted, by the plan:
H1, H2, the Keras `keras_version` entry, N1, N5, C1, C2, Q8, Q9, Q13
(`format_version`, `framework`, `framework_version` and the composed
type: no claim; the entries go at PR 3.3). No word was registered: the
techniques `label-summary` and `format-implied` exist already. One
helper for each shape of entry, in
`extract/ai_model/_content_claims.py`: `record_model_claim`,
`record_measured_claim`, `record_looked_up`, `record_format_implied`,
`pointer_location` (with `inferred_claim`, `cut_claim`). The `Tool`
text is `core/installed_tool.py` (new); `licenseid_tool()` keeps its
own copy of that line, as `extract/_license_claims.py` is held by the
licence work, and is to call it after (its copy does not catch a
missing distribution; the helper does). The names `format-implied` and
`label-summary` stay constants of `_content_claims.py`, not of
`core/claim/_techniques.py`: a name there is exported by
`core/claim/__init__.py`, which is at 498 of its 500 lines. No file of
`core/claim/` or `core/legacy_entry.py` changed.

Locations as written: HDF5 `/@model_config#<pointer>`,
`/@training_config#<pointer>`, `/@backend`; Keras
`config.json#<pointer>`, `config.json#/compile_config/...`,
`metadata.json#/date_saved`; a layer by its index
(`/config/layers/<i>/...`); NumPy `header/version[bytes 6-7]`,
`header/shape`, `header/descr`; fastText `args/<name>`, `quant_input`,
`dictionary`; CRFsuite `header/type`, `header/num_attrs`,
`header/num_labels`, `FEAT/num`, `labels`; PT2 the member path, with a
JSON Pointer for a key of a JSON member.

Open questions for the owner: where the code differs from a ruling, or
writes a form no ruling covers. Each is written as picked, in no output
yet (the locations and the tool are first written at PR 3.3).

| # | Question | Ruled or planned | Picked, and why |
|---|---|---|---|
| 1 | the `Tool` of Y2 and Y4 | "fickling <version>" | `fickling==<version>`: the form `licenseid_tool()` writes, one form for every tool; the name alone when the distribution has no metadata |
| 2 | the pointer of Q11 and Q12 | the example `#/signature/input_specs` | `#/graph_module/signature/input_specs` (and `output_specs`): where the file holds the list, so the pointer resolves; the kind taken is in `Note` |
| 3 | a PT2 member's location | the member path | with the archive's root folder (`<root>/extra/license`): the name the archive lists, not the path below the root |
| 4 | N2's location | not ruled | `header/version[bytes 6-7]`: the bracketed part says which bytes, as the header has no named field; `header/version` alone is the other choice |

Owner's rulings of 2026-12-09 (ruled, not built; they bind step 3's output change, not PR 706):

| # | Ruling |
|---|---|
| 1 | A: the space form `<name> <version>` for every tool (`fickling 0.1.3`, later `licenseid 0.10.1`). Owner: "A for now. we may revisit this in the future, using a more standardized way to express version - for example, VERS from ECMA" (a revisit, not planned) |
| 2 | A: the pointer is the real path in the file, `#/graph_module/signature/input_specs`; the ruled example path was an illustration, the notation is the ruling |
| 3 | A: a PT2 member's location is the full member name as the ZIP lists it, root folder included |
| 4 | A, with a general rule: a fixed-offset binary field is written `<part>/<label>[bytes a-b]`, bytes counted from 0, inclusive (so `header/version[bytes 6-7]`) |

Deferred, with the reason:

| Site | What | Why | To |
|---|---|---|---|
| X1 | the generated description | prints `Source: Pitloom generator`, a label its claim cannot have, and `LegacyForm` has no label override | 3.3 |
| X2 | the cut of a name | adds a `Note` to a string after the readers; `core/model_name_cap.py` is held by another branch | 3.3 |
| C5, P1 | locations `FEAT.num` and the PT2 weights config | step-2 claims, not sites of this list; a change of their location changes no string | not planned |
| Q5 | the licence's written form | step 7 (question Q6) | step 7 |
| all | `partial`, `over-reader-*`, `source-malformed`, `format-unsupported`, the `outcome_problems` and `_bounds` changes | no claim here needs them; the outcomes are being changed elsewhere | 3.4 |

PR 3.0a, built: `scripts/content_sweep/_cs_entries.py` (a new file; no
other file of the sweep changed), run on the `OUT` folder of a finished
sweep. It reads every entry of every element, whatever its key and
whether or not the field has a value in the SBOM, in each form apart
(`fields`, `field`, `legacy`, `comment`, `comment/2`), and reports
`entry-lost`, `entry-changed` and `entry-added`. A comment line is read
as it is written (entries apart by `; `, the key to the first `: `; a
test holds it against `build_provenance_comment`); a key written twice
is an entry each time (`INDEX`), and an Annotation of no element keeps
its entries. Not built: the
seeded kinds "a source record added" and "a property value removed"
(the sweep reads `sources` at PR 3.4 and property values at PR 3.5, by
the last section), and the entry counts in the sweep's own
`summary.md`.

Proof: as for PR 3.1, 81 pairs (27 fixtures, three configurations),
SBOM bytes, stdout, stderr and exit code equal; 297 entries on the
model elements in both trees, equal fixture by fixture; the golden
file unchanged. Entries of the converted sites the fixtures reach:
HDF5 6 and Keras 6 (name, type, inputs, `trainable`, `layer_count`,
and `backend` or `date_saved`), NumPy 10 (N2 3, N3 6, N4 1), PyTorch
Y2 2, PT2 8, fastText 32 (T1 20, T2 to T7 2 each), CRFsuite 16 (C3 2,
C4 10, C6 2, C7 2). The sites no fixture reaches (among them H4, KT1,
KT2, Y3, Y4 and Q1) are pinned by the strings of
`tests/extract/ai_model/test_model_reader_claims_keras.py` and
`test_model_reader_claims_formats.py`: the 19 string tests pass on the
base tree too, the 18 facets tests fail there. The sweep, model cases
only (`--only 'model-*'`, 112 runs with an SBOM a side): base against
base and base against the tree, no file differs and no entry moved
(816 `legacy`, 93 `field`, 816 `comment`, 93 `comment/2` entries on
the model elements a side); a head copy with one entry removed and one
changed gives one `entry-lost` and one `entry-changed`, exit 1. No
dataset element of these runs carries an entry. Not run: the sweep's
project, wheel and merge cases; Windows and macOS.

## Built: PR 3.5 (2026-12-09)

Pull request 726, merged. Built on base `main` 5700b2e.

- `onnx_type_of_model` (`extract/ai_model/onnx_type.py`) returns a type
  only when the top-level graph has a node of the table below, every
  such node gives one word, and every other node is a preparation node
  (OP10, ruled B; the rule and its edges:
  [questions.md](../../../design/provenance-taxonomy/wiring-step-3/questions.md#ruled-for-pr-35-726)); then the claim O12
  (`record_looked_up`: `sbom-tool`, `derived`, `code-lookup`,
  `measured`), location the first model node, `/graph/node/<i>/op_type`.
- NumPy's `numpy array` and its `legacy` entry (N5) are gone.
- Fixture `tests/fixtures/aimodels/onnx/linear-classifier-ml.onnx`
  (376 bytes; `Scaler` then `LinearClassifier`: `linear model`), made by
  `generate_fixtures.py` beside it from literal numbers; two
  generations give the same bytes, and a test compares the file with
  the generator's output.

The table (from the operators of the installed `onnx` 1.23.2; ruled
(owner, 2026-12-09, "Table ok"); the words keep their spaces, ruled
"A" the same day):

| Operator (`ai.onnx.ml`) | Type |
|---|---|
| `LinearClassifier`, `LinearRegressor` | `linear model` |
| `SVMClassifier`, `SVMRegressor` | `support vector machine` |
| `TreeEnsemble`, `TreeEnsembleClassifier`, `TreeEnsembleRegressor` | `tree ensemble` |

The other 12 operators of the domain (`Scaler`, `Normalizer`, `ZipMap`
and the like) prepare or shape data: preparation nodes. Tests hold the
table and the 12 to `onnx.defs`, and the test's table to the reader's.

Proof. The sweep (155 runs, network blocked; rerun 2026-12-09 on the
merge with `main` 6e81ce3d, after OP10): 40
files differ, the 5 ONNX, 4 NumPy and the new fixture in four
configurations each. `scripts/content_sweep/_cs_type_classes.py`:
`type-not-observed` 36 runs (9 fixtures), `type-from-operator` 4 runs
(1 fixture), `UNEXPLAINED` 0. `_cs_entries.py`: 24 entries lost (the
NumPy `type_of_model`, in `legacy` and the comment line), 0 changed, 6
added (the new fixture's claim, in `field` and the `/2` comment line).
Values with no entry: 42 on the base, 22 on the head; the 20 fewer are
the 5 ONNX types in four configurations (`main`'s `loom-posix` case
adds two `name` values with no entry, the same on both sides). G7
expected table: 7 cells from present to missing (ONNX MDL-009.1,
MDL-011, MDL-011.1; NumPy MDL-009, MDL-009.1, MDL-011, MDL-011.1).

The owner's answers to the open table of this PR: the table and its
words, ruled ("Table ok"; spaces kept, "A"); "the first matching node"
and "two kinds in one graph" are replaced by OP10's ruling (one kind
or no type). Open, for the owner (the builder's pick first):

| Question | Pick | Other reading |
|---|---|---|
| nodes of a subgraph or a function | not read: a node holding one is other | read, with a longer pointer |
| CRFsuite's `conditional random field` (`crfsuite.py:194`) | kept: the reader accepts only the header type `FOMC`, and the claim points at it | a table of one row from the header's type |
| the 22 values with no entry left (`loom-plain`, `loom-posix`, `merge-fragments` cases) | outside step 3: given through the library or a hand-written fragment | a claim for a value the caller gives |
| the fixture's licence | CC0-1.0, as the other generated fixtures | Apache-2.0, the repository's code licence |

The edges of OP10's rule not put to the owner are listed, as built,
in [questions.md](../../../design/provenance-taxonomy/wiring-step-3/questions.md#ruled-for-pr-35-726).

Not checked: Windows and macOS (a dry read only); the hostile folder.
