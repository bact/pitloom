---
Created: 2026-11-02
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: AI model readers and metadata

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[model-metadata-readers.md](../model-metadata-readers.md),
[canonical-output-followups.md](../canonical-output-followups.md),
[model-format-mapping-parity.md](../../implementation/model-format-mapping-parity.md),
[ai-models-readers-and-metadata-fixed.md](ai-models-readers-and-metadata-fixed.md).

AI model files (GGUF, ONNX, PyTorch PT2, Keras and HDF5, Safetensors,
fastText, CRFsuite, NumPy): what each reader records, what the SBOM shows of
it, and how metadata is escaped, capped and spelt across formats. Entries are
ranked by priority tier, then by size tag; see the severity scale in the
index. Fixed entries are in
[ai-models-readers-and-metadata-fixed.md](ai-models-readers-and-metadata-fixed.md).

## Open

### P3: after 0.20.0

- [x] **`--content-type` can call a Safetensors or GGUF file `text/plain`
  (S, 0.26.1).** Magika 1.0.3 does not know either format, and a file with a long
  text header reads as text; 4 of our 9 test files. Pitloom's own reader knows
  the format from its signature, but only HDF5 has a type of its own there. A
  file Pitloom reads as a binary model must not be typed as text. Magika 2.0
  knows both: [magika-2-adoption.md](../magika-2-adoption.md).
  *Found 2026-12-29.* Fixed by #1005: a text type is not taken for a file with
  the signature of a binary model format; it is `application/octet-stream`.
- [ ] **A model name or a CRFsuite label that is shortened in the middle of a
  URL's password is not masked (S, low).** The masker reads the shortened text,
  which no longer looks like a URL with a credential. Mask before shortening.
  *Found 2026-12-28, review of #969.*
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
  `core/source_metadata.py` `_collection_text` falls back to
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
  (correct) and cites `Location: metadata_props.model_license`, a key no
  longer in the capped `properties`. Harmless (the field name is a pointer
  into the file, not the SBOM); decide whether the cap keeps keys that
  other fields cite.
- [ ] **PT2 reader never sets `type_of_model` (S).** No
  `ai_typeOfModel` for a `.pt2` (framework `pytorch`).
  *Proposed ruling (2026-11-30, review):* set `neural network` as a fixed
  fact only when `model.json` parsed with a `graph_module`, as ONNX sets it
  (`_onnx_type_of_model`, though PT2 has no counterpart to ONNX's ML-domain
  case); the claim (technique `format-implied`, location
  `models/model.json`) is proposed, not an ONNX precedent; never an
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
- [x] **The fastText layout walk has no cap on the dictionary's entry count
  (S).** `check_fasttext_layout` (`extract/ai_model/formats/fasttext_layout.py`)
  bounds the entry count only by the file size (at least 10 bytes an entry),
  and `MAX_FASTTEXT_SUBWORD_UNITS` counts n-gram work, so a sparse file with
  `maxn` 0 (no n-grams) that declares about 2**31 empty entries passes the
  size check and the walk reads every one: slow, though bounded in memory.
  Cap the walk (entries or time) as the layout check does for subword units.
  *Done 2026-12-28 (#000): at most 30,000,000 entries walked (fastText's
  own `MAX_VOCAB_SIZE`), about 1 s a million.*
  *Found 2026-12-02, review of #634.*
- [ ] **A malformed tensor dimension leaves no source outcome (S).** A parameter
  count over the cap gives the file the outcome `partial` and the count a
  `not-measured` claim; a tensor dimension of -1 gives only
  `[parameter-count-invalid]` on stderr, so the SBOM does not say why the
  count is missing. For 0.26.1.
  *Found 2026-12-29, reading of the user pages.*
- [ ] **Two old Keras layouts give no input shape (S).** `Sequential.get_config`
  of Keras 1.2.2 returns a list of layers as `config` (later ones an object
  with `layers`): said as `[model-field-unreadable]`, and the name, layer count
  and shape are not read. A `Sequential` built after it was made (Keras 2.2.5,
  2.15.0) states the shape as `config.build_input_shape`, which is passed over
  in silence. For 0.26.1.
  *Found 2026-12-29, reading of the Keras sources.*
- [ ] **`no-match` is said where nothing was compared with (S, 0.26.2).** A
  kit scan without a fingerprint database gives `inconclusive`, `no-match`,
  as a real negative does: every reference score is `null` while
  `has_weight_signals` is `true`, so `no-weight-signals` does not apply.
  Proposal, for the owner: a reason `no-reference` where no reference score is
  a number. *Found 2026-12-30, from captured 1.2.0 reports; the kit was not
  run.*
