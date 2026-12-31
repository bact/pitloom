---
Created: 2026-12-03
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: AI model readers and metadata, fixed

See also: [ai-models-readers-and-metadata.md](ai-models-readers-and-metadata.md)
(the open entries of this part), [known-bugs.md](../known-bugs.md) (index,
severity scale, rules for adding an entry).

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

### Fixed, Found in review rounds, not yet prioritised

- [x] **The Azure DevOps `path=` value is decoded twice (S).** Fixed by
  #597: the query parse alone decodes `path=`, so a folder named `a%20b`
  keeps its name; a `%` left in it is never a separator.
  *Found 2026-11-09, review of #464.*
- [x] **A text file starting with `GGUF` is treated as a model by content
  (S).** Fixed by #613: under a suffix not naming GGUF, the `GGUF` magic also
  needs a uint32 version 1..65535 at bytes 4-8 in either byte order (text has
  no NUL); CRFsuite's printable `lCRF` likewise needs `FOMC` at bytes 8-12.
  `.gguf` and `.crfsuite` keep the four-byte rule, so the reader still names
  what is wrong. (Found 2026-11-09, review of #464.)

- [x] **`no-match` is said where nothing was compared with (S, 0.26.1).** Fixed
  by #1025: a scan that compared no weights, the kit's database holding no weight
  fingerprint, is `inconclusive`, `no-reference`
  ([no-reference.md](../provenance-taxonomy/no-reference.md)); what the report
  cannot prove stays `no-match`.
  *Found 2026-12-30, from captured 1.2.0 reports.*

### Fixed, P3: after 0.24.0

- [x] **Bidi controls in annotation keys are not escaped (S).** Fixed by
  #609: a provenance `fields` statement and an enrichment statement are
  written through `_provenance_encoders.display_statement`
  (`escape_display_controls_in_json` over the RFC 8785 text), so a key
  such as `hyperparameters.<key>` or `datasets:<name>` holds no raw
  control; the maps stay keyed as read, and a reader of a `fields`
  statement (`_drop_annotation_field`) looks a name up through
  `fields_statement_key`. An enrichment's `datasets:<name>` and its
  `after` are cut as the dataset package's name is (`cap_model_name`, in
  `build_enrichment_elements`). Not closed here, each an open entry in
  [messages-and-provenance.md](messages-and-provenance.md): two keys that
  escape alike fold silently; the unification and conflict statements
  are not escaped. The artifact-metadata statement stays as read, by
  design. *Found in #294.*
- [x] **Two GGUF dataset entries of one name keep the first, silently
  (S).** Fixed (#509): the GGUF reader's identity is the name and the
  version (`core.dataset_names.distinct_datasets`), so `X` 1.0 and `X` 2.0
  both reach the assembler, which still folds them into one package by
  name, with `WARNING: FIELD=version ...`. Entries of one name and version
  fold with a `WARNING:` per field stated differently. Making the version
  part of the identity everywhere (merge, ID registry keys) is open: see
  [id-registry-followups.md](../id-registry-followups.md#dataset-identity-name-and-version).
  *Found 2026-11-22, review of #509.*
- [x] **Safetensors `framework` treats a blank value as present (S).**
  Fixed (#509): `format`, else `modelspec.implementation`, through the
  shared stated-text helper, a blank one giving way; its provenance names
  the key read. *Found 2026-11-03, review of the merges #426 to #429.*

Found by the fact-check of the AI SBOM workshop paper against 0.24.0
(2026-11-14).

- [x] **ONNX `framework` provenance cited a value the SBOM never showed
  (S).** Fixed (#509, 2026-11-21): `producer_name`/
  `producer_version` are the tool that wrote the file, now
  `format_info.writing_tool*`, written as the package comment line `Model
  file written by: <tool> <version>` (FG-16) and kept as properties; ONNX
  sets no `framework`. Still open for the other readers: `framework`,
  `framework_version` and `format_version` are cited in provenance only
  (documented in `docs/ai-model-formats.md`).
- [x] **PT2 framework `executorch` (S).** Fixed (same PR): framework
  `pytorch`, `framework_version` from `models/model.json` `torch_version`;
  "ExecuTorch" dropped from the reader's docstrings and the website. (The
  lifted-parameter inputs were fixed 2026-10-17.)

- [x] **A full PyTorch save's type of model was `OrderedDict` (S).** Fixed
  (PR #483): `_top_class` (`extract/ai_model/pytorch.py`) follows
  fickling's `result` assignment through aliases to the call that built the
  top-level object (`Cls()`, `Cls.__new__(Cls)`, `_reconstructor(Cls, ...)`),
  so `example-model.pt` gives `Linear`. Was: the first title-case call of a
  breadth-first `ast.walk`, the parameters' `OrderedDict`. Reversal: a plain
  `dict` checkpoint (`{"model": state_dict, ...}`) gave the nested
  `OrderedDict` and now gives none; the fixtures' sweep (HEAD vs tree, every
  `.pt`/`.pth`/`.bin`) changed only `example-model.pt`. Still `None`
  (review probes, as before the fix): a nested class at protocols 0-3
  (`_var0 = getattr(Outer, 'Inner')` then `_var0.__new__(_var0)`; torch saves
  at protocol 2, so a nested `nn.Module`), `copyreg.__newobj__(Cls)` from a
  custom `__reduce__`, and `__getnewargs_ex__` at protocols 2-3
  (`partial(getattr(Cls, '__new__'))`). Following a `Name` callee through the
  assignments would cover the first. `NA` and `not applicable` are not
  licence placeholders (`NA` is text with a `WARNING:`).
- [x] **A placeholder licence with nothing to point at was licence text
  (S).** Fixed (PR #483): GGUF `general.license` `other`, `custom`,
  `proprietary`, `unlicensed` or `N/A` with no `general.license.name` gives no
  licence (the value stays a property), as a Hub card's `other` does;
  `unknown`/`NOASSERTION` stay. `N/A` joined `VAGUE_LICENSE_VALUES`, so a Hub
  card's `N/A` falls back to licence files and is kept as `hf.license_raw`.
- [x] **Safetensors name fell back to `ss_base_model_version` (S).** Fixed
  (PR #483): the kohya-ss key names the base model, so it stays a property
  only. Not mapped to `descendantOf`: its values (`sdxl_base_v1-0`, `sd_v1`)
  name a model family, not a resolvable model.

### Fixed, P3: 0.23.4

- [x] **A Git project's build file list read host files (S, security).**
  Fixed by #464 (`drop_outside_clone` in `core/_models_wheel_clone.py`, inside
  a clone): a build file list entry outside the repository root (a Hatchling
  `force-include` with an absolute or `../` path) is dropped with one
  `file-unreadable/outside-repository` `WARNING:`, before the model scan, the
  hash and the licence-header read can open it. Symbolic links were already
  dropped by `drop_outside_links` (`extract/remote/git.py`); the vector was
  the build backend's file list, not a link. A local project is unchanged.
  (Was: `project_candidates`, the header sniff, the pointer probe and the hash
  opened `project_dir / physical_path`, so such a host file was hashed, and
  its licence header text copied into the SBOM.)
- [x] **A cloned repository's own code ran while its files were listed (M,
  security).** Fixed by #464 (`core/_models_wheel_clone.py`,
  `_models_wheel_hatchling.py`, `_models_wheel_pdm.py`,
  `_models_wheel_setuptools_clone.py`): in a clone the settings that make
  listing the wheel's files run the repository's Python are dropped before
  discovery, with one `config-unsafe/build-code` `WARNING:`. Vectors closed:
  Hatchling metadata hooks (`pyproject.toml` and `hatch.toml`, a `custom` hook
  and `path`), setuptools `cmdclass` and an `attr:` version (pyproject or
  setup.cfg) that cannot be read statically, PDM `pdm_build.py`, `custom-hook`
  and `run-setuptools`. Checked not to run repository code: Hatchling build
  hooks, `version source=code` alone, PDM `source=call`, a Flit dynamic
  version, a literal `attr`, `setup.py` (AST only), a Poetry build script,
  in-tree backends. A local project is unchanged (it runs its own hooks, as a
  build would). The same change: `fetch_git_project` confines reads by
  default; an outside entry (Hatchling `force-include`, setuptools
  `package-dir`, `packages.find.where`, `package-data`) is dropped before
  discovery, so the host directory is not walked (this closes "Hatchling
  discovery lists names under a host directory named by `force-include`") and
  is named as written; `.git` is never listed from a clone and a `.git` part of
  a Git URL is refused.
- [x] **Native-library readers still ran on models of a Git *project* SBOM
  (S-M, security).** Fixed by #464: `scan_project_for_ai_models` builds
  `remote_reader_gate()` (in `scanner_project`), which is the
  `reader-unsafe/remote` gate inside `GitCheckout.reading()` and `None`
  elsewhere, so a fastText, GGUF, HDF5, ONNX or PyTorch file in a Git
  project's build file list is a format-only entry with one `INFO:` per
  SBOM, on `generate_git_sbom`, `generate_git_project_sbom`, `generate()`
  and `loom project`/`loom generate <url>`. A local project, the Hatchling
  hook and `embed-wheel` stay ungated. (Was: the gate covered the
  `read_model_file` route only; a hostile `.h5` or `.onnx` the build backend
  listed reached h5py or onnx.)
- [x] **Keras v3 did not read `compile_config`, and parsed `config.json` apart
  from Keras v1/v2 (S).** Fixed by #464: `keras_config.py` shares the model
  config parser with HDF5 (`parse_model_config_object`) and reads
  `compile_config` with `keras_training_config.py` (optimizer as a class name
  or a string, loss, metrics), so the Keras v3 reader gives the
  `model_name` fallback, the `InputLayer` `batch_shape` input, `layer_count`
  and `dtype` left out of the hyperparameters, as the HDF5 reader does; it adds
  `date_saved` and the ZIP member list. An unreadable member warns and the
  other is still read. (Was: `keras.py` had its own `parse_model_config`;
  `compile_config` was ignored.)
- [x] **A Keras `training_config` with a lone surrogate failed the whole read
  (S).** Fixed by #464: `keras_training_config._collection_text` retries on a
  copy escaped with `escape_lone_surrogates_in` when RFC 8785 raises
  `ValueError`, for HDF5 `training_config` and Keras v3 `compile_config`
  alike. (Was: `_record_json_value` caught only `RecursionError`, so the read
  ended as `model-unreadable` and the other fields were lost.)
- [x] **A non-string Keras v3 `date_saved` landed in properties as an integer
  (S).** Fixed by #464: a `metadata.json` value that is not a string is
  dropped with one `WARNING:` (`model-field-unreadable`). (Was: recorded as
  read.)

### Fixed, P2: 0.21.0 and later

- [x] **Safetensors licence keys are not mapped (S).** Fixed in the next
  release: `modelspec.license` (the only licence key in 9 real headers read on
  2026-10-28) is the model licence, as written; GGUF `general.license.name`
  stands in when `general.license` is blank or a placeholder (`other`...).
  `general.license.link` stays unread: `AiModelMetadata` has no licence-URL
  field, though SPDX 3.0.1 has `ExternalRefType` `license` for it (a Pitloom
  gap, not a format gap). Safetensors files
  with `license`/`license_name` keys were not seen; add them if one turns up.

### Fixed, P3: after 0.20.0

- [x] **`loom model` on a 100-byte truncated `lid.176.ftz` ran to about
  20 GB RSS (S).** Fixed by #634: a Python walk of the layout refuses a
  file shorter than its header declares (`model-unreadable`) before the
  native loader runs; an 8-byte cut had also claimed `quantization`.
- [x] **Quantised fastText (`.ftz`) leaves `quantization` empty (S).**
  Fixed by #614: `quantization` is `product quantization` when the file's
  `quant_input` flag (`model.f.isQuant()`) is set, with `qout`; keyed on the
  flag, not the suffix (`sentimentdemo.bin` is quantised).
- [x] **Safetensors tensor names are recorded as `inputs` (S).** Fixed
  2026-10-17 (G7 honesty fix): Safetensors writes no inputs, NumPy keeps its
  arrays as file `properties`, PT2 reads only the signature's user inputs and
  outputs; see [g7-honesty-and-non-recordable.md](../g7-honesty-and-non-recordable.md).
  (Original report:) the reader called it a "lightweight inventory";
  `ai_informationAboutApplication` inputs mean model inputs. ONNX initializers
  were fixed in #294.
- [x] **PT2 tags spelt as Python repr (S, cross-format).** Fixed by #426:
  `pytorch_pt2.py` writes an array or object tag as canonical JSON, as HDF5
  `metrics` and `labels` do. (Was: `source_element_text()` (scalars only)
  gave `a, {'k': [1, True]}, null`.)
- [x] **PT2 root-level `version` file is read as the model version (S).**
  Fixed by #426: it is the export schema version (PyTorch v2.5.0
  `torch/export/__init__.py`, `SCHEMA_VERSION = (7, 3)`), so it becomes
  `format_version` (provenance `Field: version`) only when no
  `archive_version` was read, and never sets `version`. (Was: `_read_pt2_zip`
  took it as `version`, overridden by `extra/model_version`; a legacy
  `torch.export.save` file got a wrong `software_packageVersion`.)
- [x] **PT2: a malformed `model.json` drops all PT2 metadata (S).** Fixed by
  #426: a `model.json`, `graph_module` or `signature` of the wrong shape (a
  non-object) warns instead of crashing, and the rest of the PT2 fields stay;
  `inputs`/`outputs` entries were guarded already, and a non-string tensor
  name is kept as read. (Was: a list raised `AttributeError` in
  `_read_pt2_graph_io`, re-checked 2026-10-18.)
- [x] **One invalid UTF-8 GGUF string fails the whole file (S).** Fixed by
  #427: `_field_value` reads the string with `surrogateescape`, so the
  lone-surrogate warning applies and the file still reads. (Was: the strict
  decode's `UnicodeDecodeError` became "Failed to read GGUF file".)
- [x] **Blank text fields are kept by some readers (S).** Fixed by #427: GGUF,
  Safetensors and ONNX read an empty or white-space-only name, description,
  version, architecture, quantisation or `doc_string` as absent through one
  shared helper, and a blank Safetensors key gives way to the next candidate
  key. (Was: a blank or padded value (`"  "`) kept with its provenance.) The
  Safetensors `framework` choice is still open above.
- [x] **GGUF hyperparameter suffixes incomplete (S).** Fixed by #427:
  `.attention.layer_norm_epsilon`, `.expert_count`, `.expert_used_count` and
  `.rope.scaling.{type,factor,original_context_length}` are hyperparameters.
  (Was: they landed in properties.)
- [x] **`numpy.timedelta64` makes `canonical_json` raise (S).** Fixed by #429:
  a duration is no scalar, so `canonical_json` and `value_text` write its
  `str()` (`5 seconds`), as they do a `datetime64`. (Was: it is a
  `numbers.Integral`, so `json_safe` called `int()` and raised `TypeError`;
  no reader yielded one.)
- [x] **`escape_display_controls_in_json` edge cases (S).** Fixed by #429 for
  the surrogate: a decoded `\ud800` next to a control is escaped as text,
  where it raised `CanonicalizationError`. Two keys that escape to the same
  text keep the later one; the docstring says so and a test pins it, by
  decision, not changed. (Found in the #294 review; reachable with keys
  `"a<U+202E>"` and `"a\\u202e"` in one `ai_informationAboutApplication`
  object.)
- [x] **A credential in a value that is shortened is not masked (S, 0.26.1).**
  Fixed by #1040: every place that keeps the start of a value (a model's name, a
  CRFsuite label, a licence's name, a model card's description, a Keras
  configuration kept as text, an author field, a name PyPI answers, a file's
  header) ends before a credential its cut would split, through
  `pitloom.core.masked_cut`; one that stands whole before the cut is left for the
  check of the SBOM.
  *Found 2026-12-28, review of #969.*
- [x] **A malformed tensor dimension leaves no word in the SBOM (S, 0.26.1).**
  Fixed by #1040: the count is claimed `not-measured`, `source-malformed`, the
  `Note` saying that a dimension is no count, as for a Core ML weight blob stated
  with two element counts. The claim carries the reason; the source outcome stays as
  it is, by design (`partial` may not carry that reason,
  [reason.md](../provenance-taxonomy/reason.md)). A dimension with no fixed size
  (Core ML `unknown`, PT2 symbolic) is `format-unsupported` instead, with it.
  *Found 2026-12-29, reading of the user pages.*
- [x] **Two old Keras layouts give no input shape (S, 0.26.1).** Fixed by #1040: a
  `config` that is a list (`Sequential.get_config` of Keras 1.2.2) is read as the
  layers, and `config.build_input_shape` (Keras 2.2.5, 2.15.0; checked with a file
  2.15.0 wrote) as the input shape where neither a layer nor `build_config`
  states one. The layers of a nested Keras 1 model are not searched.
  *Found 2026-12-29, reading of the Keras sources.*
- [x] **A base model URL is unbounded (S, needs a decision).** Found in
  #294: the base model name is cut at 1024 characters, but its `externalRef`
  locator (`https://huggingface.co/<id>`) keeps the whole id read (a 1 MiB id
  gives a 1 MiB locator, `_ai_package.py`). Decide: drop the `externalRef`
  when the id is over `MAX_MODEL_NAME_CHARS` (with an over-cap `WARNING:`
  such as "base model URL dropped"), or cut the locator as the name is cut.
  Fixed by #1051: a URL over the cap is no locator, with one `WARNING:`; the
  stub's comment says that a URL was stated.
- [x] **PT2 tags nested too deeply fail the read (S).** `_tag_text`
  (`extract/ai_model/pytorch_pt2.py`, new in #433) did not catch the
  `RecursionError` of its escape, so the model was unreadable. Hostile input
  only.
  Fixed by #1051: the tags are kept as their raw text, with the `WARNING:` a text
  that is no JSON gets; the rest of the model is read. It was so without a
  surrogate too, about 1,000 levels down.
  *Found 2026-11-03, review of the 0.22.1 release.*
