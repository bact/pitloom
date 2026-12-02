---
Created: 2026-11-02
Last-Modified: 2026-12-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: AI model readers and metadata

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[model-metadata-readers.md](../model-metadata-readers.md),
[canonical-output-followups.md](../canonical-output-followups.md),
[model-format-mapping-parity.md](../../implementation/model-format-mapping-parity.md).

AI model files (GGUF, ONNX, PyTorch PT2, Keras and HDF5, Safetensors,
fastText, CRFsuite, NumPy): what each reader records, what the SBOM shows of
it, and how metadata is escaped, capped and spelt across formats. Entries are
ranked by priority tier, then by size tag; see the severity scale in the
index. Open entries come first; fixed entries stay in the last section for
history.

## Open

### P3: after 0.20.0

- [ ] **`AiModelUsage` has no producer (M).** `limitations`,
  `safety_risk_assessment`, `known_biases`, `intended_use` and
  `unintended_use` are assembled (`_ai_package.py`) but no reader or Hugging
  Face fetch fills them. Wire a source (model card sections) or drop them.
- [ ] **ONNX loads the whole protobuf into memory (M).** `onnx.load(...,
  load_external_data=False)` still parses every graph node. fastText's full
  load is logged above; both go with the metadata-only readers in
  [model-metadata-readers.md](../model-metadata-readers.md).
- [ ] **Model provenance cites fields the SBOM never shows (S-M).** Found
  in the CRFsuite review (same for fastText and others): `framework`,
  `format_version` and `properties.*` get provenance in the package comment
  and fields annotation, but nothing in `assemble/` emits those fields, and
  a shipped model skips the artifact-metadata annotation under
  `preserve-source-metadata=auto` (the default today; `never` is planned,
  decided 2026-11-05), so the values (e.g. CRFsuite labels
  beyond the 20 in the description) appear nowhere. Either emit them or
  drop their provenance. Repro: `loom project` (or `loom wheel`, auto mode)
  on pythainlp gives 8 `ai_AIPackage` and 0 artifact-metadata annotations,
  while each `fields` provenance still cites `properties.*`.
- [ ] **Model dtype vocabularies differ across formats (S-M).** Found in
  #294: ONNX and NumPy write NumPy names (`float32`), Safetensors its own
  (`F32`, `BF16`). Pick one vocabulary for `inputs`/`outputs` `dtype`.
- [ ] **Deep metadata text depends on call-stack depth (S).**
  `core/ai_metadata.py` `_collection_text` falls back to
  `<nested over 32 levels>` on `RecursionError`, so the CLI and the
  Hatchling hook (deeper stack) can write different bytes for a 500-950
  deep PT2 `extra/tags`. Decide from an explicit depth count.
- [ ] **Label count recorded differently (S, cross-format).** CRFsuite
  always has `properties.num_labels`; fastText only `outputs[0].shape`,
  and nothing when all labels are dropped. CRFsuite with 0 labels emits
  `labels = "[]"`, supervised fastText with none emits nothing.
- [ ] **Escape/cap hardening from the Opus review of #294 (S each).**
  (a) Hangul fillers U+115F, U+1160, U+3164, U+FFA0 render blank but are
  not in `DISPLAY_CONTROLS`; add, plus a test that every Bidi_Control is
  in the set or on a named exclusion list. (b) U+200B-U+200D are escaped
  in prose, so Thai/Persian/Indic ZWNJ/ZWJ text is mangled and warns;
  escape them only in identity fields. (c) done in #426: fastText
  caps its labels at 1,000 as CRFsuite does (over the cap it records none,
  keeps the label count and warns once). (d)
  Lone-surrogate escape runs before the name cut, which may split `\udXXX`.
  (e) Format-only stub entries skip `settle_read_text` (non-UTF-8 stem would
  raise `CanonicalizationError`); `physical_path` should stay out of the walk.
  (f) `_license_classify._replace_surrogates` uses U+FFFD, the shared
  rule `\udXXX`.
- [ ] **A model licence that is a name or URL becomes licence text (S).**
  Found in the #292 black-box round: ONNX `model_license` "Apache License
  2.0" gives a `SimpleLicensingText` holding the name, not `Apache-2.0`; a
  URL is kept as text, not a reference. The rule to apply is open: C12 and
  C18 in [canonical-output-followups.md](../canonical-output-followups.md).
- [ ] **`loom model` on a 100-byte truncated `lid.176.ftz` ran to about
  20 GB RSS (S).** Native fastText reader on a hostile header, found in the
  CRFsuite review (a 400-byte cut reached about 7 GB); the metadata-only fastText reader in
  [model-metadata-readers.md](../model-metadata-readers.md) closes it.
- [ ] **ONNX graph and input names are not in the artifact-metadata
  annotation (S).** Found in #294: the docs say the annotation keeps the
  text the display escape changed, but ONNX `raw_metadata` holds only
  opsets and `metadata_props`, so an escaped graph or input name has no
  original in the SBOM. Add them, or narrow the claim per format.
- [ ] **A base model URL is unbounded (S, needs a decision).** Found in
  #294: the base model name is cut at 1024 characters, but its `externalRef`
  locator (`https://huggingface.co/<id>`) keeps the whole id read (a 1 MiB id
  gives a 1 MiB locator, `_ai_package.py`). Decide: drop the `externalRef`
  when the id is over `MAX_MODEL_NAME_CHARS` (with an over-cap `WARNING:`
  such as "base model URL dropped"), or cut the locator as the name is cut.
- [ ] **Over-cap CRFsuite model keeps only its name (S).** A model with more
  than 1,000 labels (or a hostile `num_labels`) gets the stub entry, though
  the header counts are cheap to read. Same stub rule as every format;
  revisit with the metadata-only readers.
- [ ] **Licence provenance can cite a property key the entry cap
  dropped (S).** Found in the #292 black-box round: with 1,500
  `metadata_props` and `model_license` last, the licence is still read
  (correct) and cites `Field: metadata_props.model_license`, a key no
  longer in the capped `properties`. Harmless (the field name is a pointer
  into the file, not the SBOM); decide whether the cap keeps keys that
  other fields cite.
- [ ] **PT2 reader never sets `type_of_model` (S).** No
  `ai_typeOfModel` for a `.pt2` (framework `pytorch`).
  *Proposed ruling (2026-11-30, review):* set `neural network` as a fixed
  fact only when `model.json` parsed with a `graph_module`, as ONNX sets it
  (`_onnx_type_of_model`, though PT2 has no counterpart to ONNX's ML-domain
  case); the provenance (`Method: derived_from_format`, `Field:
  models/model.json`) is proposed, not an ONNX precedent; never an
  `nn_module_stack` class name. It
  reverses the docs matrix's `--` for PT2, so the maintainer decides;
  closing as by design is the alternative.
- [ ] **GGUF licence comma lists (S, needs a decision).** `other` alone is
  fixed (see Fixed, below). Questions, moved to
  [canonical-output-followups-licences.md](../canonical-output-followups-licences.md#6-licence-identifiers-expressions-and-texts)
  (C15, and C16 for a `LicenseRef-` from a stated name).
- [ ] **GGUF `general.license` with a zero-width character (S).** A
  question, moved to
  [canonical-output-followups-licences.md](../canonical-output-followups-licences.md#c17-invisible-characters-at-the-edges-of-a-licence-value)
  (C17).
- [ ] **Safetensors name candidate (S).** The framework is no longer the raw
  `format` value (`pt` reads as `pytorch`, `tf`, `flax`, `np`, `mlx` likewise;
  an unknown token stays as written; #606). The name no longer falls back to
  `ss_base_model_version` (Fixed, below); kohya-ss `ss_output_name` (the
  trainer's output name) is an unread name candidate, to decide.
- [ ] **Keras `layer_count` counts `InputLayer` (S, needs a decision).**
  `len(layers)` in `hdf5_config.py`, shared by the Keras v3 reader since
  2026-11-09 (the fixture's `Sequential` of `InputLayer`, two `Dense` gives 3).
  Keras 3 and a Sequential's `model.layers` leave the `InputLayer` out, but a
  Keras 2 functional model counts it. Pick the rule for both readers;
  `test_hdf5_hostile_attrs.py` and `test_keras_config.py` pin the current
  count and must flip.
  *Proposed ruling (2026-11-30, review):* keep `len(config.layers)`: it is
  what the file stores and what the provenance cites (`config.layers
  (count)`), and `docs/ai-model-formats-fields.md` already says an
  `InputLayer` counts. `model.layers` is a binding view that disagrees with
  itself across Keras versions. A "real layers" count, if wanted, is a
  second property. Close as by design once agreed.
- [ ] **Type of model holds a class or training mode (S).** PyTorch
  `OrderedDict` (a state dict; a full save gives its module class, `Linear`,
  since 2026-11-14) and fastText `supervised`/`cbow`/`skipgram` reach
  `ai_typeOfModel`; neither is a model type. Map or drop.
- [ ] **`software_primaryPurpose` never set on `ai_AIPackage` (S).**
  Documented as fragment-only; decide whether a model gets `model` by default.
- [ ] **Quantised fastText (`.ftz`) leaves `quantization` empty (S).**
  `args.qout`/the quantised state is never read.
- [ ] **CRFsuite description ambiguous; hash-table offset 0 (S).** Empty,
  comma or backslash labels read ambiguously in `CRFsuite model with N
  labels: a, b` (quote them). `_check_hash_tables` skips a table with offset
  0 even when its count is non-zero.
- [ ] **Unreadable model handling differs by case (S).** A truncated
  `.crfsuite` or `.onnx` exits 0 with a `WARNING:`; an empty `.model`
  exits 1 with `ERROR: ... not an AI model file`. The ONNX warning repeats
  itself: `failed to extract metadata; Failed to load ONNX model from <path>`.
- [ ] **Model metadata spellings differ across readers (S).** Found in the
  #294 review: counts are `num_labels`/`num_features` in CRFsuite and
  fastText but `GGUF.tensor_count`, `layer_count` and
  `archive_member_count` elsewhere; `type_of_model` mixes class names,
  training modes and families (see the type-of-model entry above).
- [ ] **CRFsuite description ambiguity (low).** Labels joined by `", "`
  (a label may contain it or a newline); `backslashreplace` `\xff` looks
  like a real 4-character label.
- [ ] **fastText `getArgs()` failure drops `domain` silently (low).**
  The warning does not name `domain`.
- [ ] **Empty `x.crfsuite` and empty `x.model` give different messages from
  `loom model` (cosmetic).** `file is empty` vs `not an AI model file of a
  supported format`; the shared-suffix rule explains it.
- [ ] **`_loom_model.py` names the provenance document `declared.name or
  "model"` (low; was `_loom_active_run.py:185`).** Not in this diff; check it
  against the name cascade.

- [ ] **A Hub model gets no per-file format or hash (M).** The Hugging Face
  route reads the card, `model_info`, config JSON files and licence files and
  never opens a model file, so a repository whose weights are a `.keras` file
  has no Keras-derived field, no format, no file entry and no hash. A range read
  of the archive's two JSON members was evaluated and not built (decision D10,
  2026-11-09): see
  [hub-model-file-range-read.md](../hub-model-file-range-read.md). Documented in
  `docs/ai-model-formats.md`. Workaround: download the file, `loom model`.
- [ ] **`pytorch_model.bin` is never recognised as a model (S).** `.bin` is a
  shared suffix and a classic PyTorch checkpoint has no magic, so the file is a
  model only when it carries fastText's magic. Hugging Face repositories name
  PyTorch weights this way. A header check would have to tell a pickle or ZIP
  from any other `.bin`.
- [ ] **A Keras v3 archive named `.zip` is never recognised (S).** `.zip` is a
  candidate suffix, but nothing confirms a Keras archive without `.keras`; the
  same holds for a copy of an ONNX, Keras, PyTorch or PT2 file renamed to
  `x.dat` (`NEEDS_SUFFIX` in `tests/_model_fixtures.py`). By design for now:
  the header alone does not confirm them.
- [ ] **A repository root whose models are only in subfolders gives
  `project-or-model-not-found` (S).** Folder discovery is non-recursive, by
  decision (D4), so `loom generate <repo>` on a repository that keeps its
  models under `models/` fails and the user names the folder or the file.
  Recursive discovery needs a cap, an order and a rule for several models.
- [ ] **`shown` is wrapped in `Path` for a refusal on one route (low).**
  `refuse_not_a_model` builds `Path(shown)` for `refusal_error`, so on Windows
  a path in a repository (`models/m.gguf`) prints with backslashes in that one
  error, where every other message prints it with `/`. Pass the string through.
- [ ] **A Git model SBOM does not record where the file came from (S).**
  The SBOM names the file by its own name and hash; the URL, ref and commit
  are not in it (no temporary path, by design), and `GitCheckout.commit` is
  not passed on. Origin provenance for a Git-sourced package is also open for
  projects.

### Found in review rounds, not yet prioritised

- [ ] **A lone surrogate is escaped only on the scanner path (S, test-helper
  trap).** `cap_and_warn` escapes it, so `read_model_candidate` returns safe
  text; `read_ai_model` called directly returns the raw surrogate, and a
  failing assertion on it crashes pytest's repr under xdist. Tests go through
  `read_model_candidate`; decide whether the readers should return escaped
  text.
  *Found 2026-11-03, review of the merges #426 to #429.*
- [ ] **A PT2 tag nested about 330 levels or more that holds a lone surrogate
  fails the read (S).** `_tag_text` (`extract/ai_model/pytorch_pt2.py`, new in
  #433) escapes the surrogate on `copy.deepcopy(tag)` with the recursive
  `escape_lone_surrogates_in`; past the recursion limit that raises
  `RecursionError`, which nothing catches, so the model is unreadable.
  Hostile input only. A loop-based escape (an explicit stack) would fix it and
  could serve the Keras training-config collections too (they now escape the
  same way and report a collection too deep to copy as unreadable).
  *Found 2026-11-03, review of the 0.22.1 release.*
- [ ] **A collection nested over 32 levels that holds a lone surrogate shows
  as `<nested over 32 levels>` (low).** `_collection_text`
  (`core/ai_metadata.py`) catches the `ValueError` of RFC 8785 together with
  `RecursionError`, so the text is the placeholder, not the collection with the
  surrogate escaped. Display text only; the same fallback as "Deep metadata
  text depends on call-stack depth" above.
  *Found 2026-11-03, review of the 0.22.1 release.*
- [ ] **A text file starting with `GGUF` is treated as a model by content (S).**
  A file named on its own is a model when its header has a magic, so
  `generate notes.txt` on text that begins `GGUF` is read as GGUF and fails or
  gives a thin entry. By design for the content rule; decide whether a
  non-model suffix should need more than four bytes.
  *Found 2026-11-09, review of #464.*
- [ ] **The `git.url-invalid` ERROR carries no catalogue code (S).** `Invalid
  path in URL` is a plain `RemoteSourceError` text, so a skill sees no
  `[code]`. Add a catalogued message when the `git.*` family is catalogued.
  *Found 2026-11-09, review of #464.*
- [ ] **One readable and one unreadable model file in a folder picks the
  readable one (S).** The ambiguity check is suppressed on an access failure,
  so `model-ambiguous` is not raised; the unreadable file is silently not the
  model.
  *Found 2026-11-09, review of #464.*
- [ ] **`has_project_config` and `subproject_hint` disagree on case (low).**
  The first uses `os.path.exists` (case-insensitive on macOS and Windows), the
  second exact names, so `Pyproject.toml` is a project in one and not the other
  there.
  *Found 2026-11-09, review of #464.*
- [ ] **`core/_models_wheel.py` is 501 lines (low).** Over the soft limit; split
  a cohesive part out (the clone helpers are already in
  `_models_wheel_clone.py`).
  *Found 2026-11-09, review of #464.*
- [ ] **The parameter-count note says "stored tensors" (S).**
  `PARAMETER_COUNT_NOTE` reads "the number of elements in the model's stored
  tensors"; a CRFsuite count is its feature count (one weight each, no
  tensor), and a PT2 count leaves out lifted constants, stored in their own
  config. The website says what each format counts; rewording the note
  changes every SBOM's comment.
  *Found 2026-11-22, review of #509.*
  *Proposed ruling (2026-11-30, review):* reword format-neutrally, pointing
  at the provenance, e.g. `Parameter count: ai_hyperparameter "parameters"
  holds the model's parameter count, as derived or stated by the source
  named in the provenance, because SPDX 3.0.1 has no model-size property
  (it is not a hyperparameter).` (no `;`). `with_parameter_count_note`
  strips the note by exact match, so keep the old text in a strip list,
  else a merged old fragment carries both. Every golden changes: batch it
  with another comment-changing release.
- [ ] **A base model listed after its finetune is not reused (S).** `[t with
  base o/m, then model o/m]` gives a stub `o/m` plus the real package:
  `_find_or_create_base_pkg` (`assemble/spdx3/_ai_base_model.py`) sees only
  packages added before it.
  *Found 2026-12-02, round-2 review of #604.*

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

### Fixed, Found in review rounds, not yet prioritised

- [x] **The Azure DevOps `path=` value is decoded twice (S).** Fixed by
  #597: the query parse alone decodes `path=`, so a folder named `a%20b`
  keeps its name; a `%` left in it is never a separator.
  *Found 2026-11-09, review of #464.*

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
  dropped by `_drop_outside_links` (`extract/remote/git.py`); the vector was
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
  other is still read. (Was: `keras.py` had its own `_parse_model_config`;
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
