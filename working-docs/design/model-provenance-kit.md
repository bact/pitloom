---
Created: 2026-11-28
Last-Modified: 2026-11-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model provenance: native folder metadata and the Model Provenance Kit

See also: [roadmap.md](roadmap.md) (the summary bullet),
[issue #79](https://github.com/bact/pitloom/issues/79),
[evidence-levels.md](evidence-levels.md),
[sbom-format-gaps.md](sbom-format-gaps.md),
[model-format-mapping-parity.md](../implementation/model-format-mapping-parity.md),
[ai-model-scan-security-lessons.md](../implementation/ai-model-scan-security-lessons.md),
and the captured reports in `tests/fixtures/provenance-kit/`.

Status: built except the sidecar-only tier (work package 10), 2026-11-28. The native part (work packages 1 to 3: folder
sidecars, tokenizer, lineage and model family) is built, its gaps in the
ledger as FG-18 to FG-21. The kit report part (work packages 4, 5, 7 and the
report half of 9) is built: `pitloom.core.provenance_finding`,
`pitloom.enrich.provenance_kit`, `pitloom.assemble.spdx3._ai_provenance_kit`,
`--provenance-report` and `[tool.pitloom] provenance-report`, ledger FG-22
and FG-23. The subprocess runner (`--provenance-scan`, section 4.7, work
package 6) is built: `pitloom.core.bounded_run` (the spawn, read and kill
path shared with git), `pitloom.enrich.provenance_kit._runner`,
`--provenance-kit-command`, `--provenance-scan-timeout`. The base model's
datasets (work package 8) are built: `pitloom.extract.remote.huggingface_base`,
`pitloom.enrich.base_datasets`, `pitloom.assemble.spdx3._ai_lineage_datasets`.
The kit was probed for real (section 2); the decisions in
section 4 follow from that probe.

Built differently from this design (2026-11-28):

- `arch_hash`, `family_hash`, `param_bucket` and `has_weight_signals` are
  `mpk.*` keys of the kit's annotation on the model package, not
  `extra_data` (the `hf.*` route is the source-metadata annotation of a Hub
  model only, which a local folder never gets, and holds the model's own
  metadata, not a third party's).
- A confirmed corroboration is a second `descendantOf` whose comment starts
  `weights-agree-with-declared-base`; the fragment merge now keeps two
  relationships of one type between the same elements when their comments
  differ (it kept one).
- A report given but missing, unreadable, not JSON or not of the kit's
  shape is an `ERROR:` on every route (the run stops before any model is
  read), not only on the CLI.
- The report's SHA-256 is of its bytes, so the same report rerun (new
  timings) changes that digest in the SBOM and nothing else.
- A run's SHA-256 is of its output in RFC 8785 form without the timing
  fields, so two runs of the kit on one model give one SBOM (measured with
  kit 1.2.0: byte-identical).
- A run's provenance is `Method: provenancekit <kind> <directory name>
  [<base id>]` plus `Tool: cisco-ai-provenance-kit==<version>` when read
  from the kit's installation, not `File:`; its annotation names the
  `command` and `toolVersion`.
- A Git URL's clone is not scanned (`option-no-effect`): the kit would load
  an untrusted clone's weights. A Hub page URL as a base model is passed as
  its id. With `HF_ENDPOINT` set, no token is passed.
- The base model's datasets (work package 8) are
  `BaseModelReference.datasets` (`None`: not read; `[]`: its card was read and
  states none), read by `BaseModelDatasetsEnricher` after the card enricher,
  with `--enrich` and not offline, from a base known by a Hub id
  (`hub_model_id`: a Hub page address, a two-part id, the stated repository
  page, then a one-part id such as `gpt2`), once per base per run
  (`model_info()` for the revision and tags, the card at that revision, then
  each dataset looked up like a model's own unless the model lists it
  itself), at most 10 bases per model (`over-cap`). Provenance:
  `Source: Hugging Face Hub | Field: base model <id> <card field> |
  Evidence: declared`. Assembly draws them after every model's own datasets,
  from the base's package (stub or real), with the role mapping of the model's
  own; a dataset any model of the document has a package of is that package
  (`DatasetRegistry`), a relationship of the same type already between the
  two is not written twice. One level only. `--enrich` on a Hub model, no
  effect until now (`option-no-effect`), is the opt-in. A Hub request that
  fails is `download-network-failed` naming the base's page; a missing Hub
  client is `library-missing` (once per run). Ledger: no new gap (the
  relationship is `trainedOn`, as for a model's own datasets). Review
  fixes (2026-11-28):
  - Fetch policy: every route with one passes it to the enricher (CLI and
    library model, a Git URL's model file, project, `enrich_model`,
    `embed-wheel --project-dir`); the hook passes its own config's (no
    `check_url`: no caller). `--offline` and `--max-download-bytes` are
    inert for a local target only with enrichment off
    (`enrichment_requested`; `--offline` also with `--provenance-scan`):
    the caller passes the option to `settle_inert` only then, the row's
    reason says "without enrichment". `enrich_model` gained
    `max_download_bytes` and `check_url`.
  - A card that is there but not read (download failed or over the cap,
    unreadable, YAML malformed: `HubFiles.read_checked`,
    `read_card_strict`) leaves `datasets` `None`, cached; a 404 card falls
    back to the tags.
  - `RepositoryNotFoundError` for a one-part id no Hub page stated (a
    guess: `llama-2`) is `DEBUG`; for a two-part id or a Hub page it is a
    new `WARNING:` line of `input-not-found/hub` (not a network failure);
    gated, 401/403 and the rest stay `download-network-failed`.
  - Provenance adds `Value: model_info sha <hash>` (the field the model's
    own route takes its version from) when the Hub states a commit hash.
  - `DatasetRegistry` reuses a package only on an exact `dataset_identity`
    (name key and version): an unversioned and a versioned entry are two
    packages, so no version is lost and no order decides.
  - A cap warning of a base's datasets names the base's page, not the
    scanned model, so two bases over a cap are two lines.
  - Determinism: with `enrich = true` the hook's SBOM depends on the Hub;
    documented in `docs/hatchling-build-hook.md`, behaviour unchanged.
- The kit reads every `PROVENANCEKIT_*` variable (`pydantic-settings`),
  `PROVENANCEKIT_TRUST_REMOTE_CODE` among them: the environment is an
  allow-list, and that one is set to `false`.

## 1. Goal

Issue #79: check whether a model's provenance claims are accurate, using
Cisco's Model Provenance Kit (PyPI `cisco-ai-provenance-kit`, command
`provenancekit`), and take whatever else it offers.

Two parts, each shipping alone:

1. **Native** (no kit): a local Hugging Face-style folder gets the declared
   metadata a Hub model already gets (config, tokenizer, lineage).
2. **Kit**: a kit report turns a declared lineage claim into a declared
   claim plus an independent, weight-based check, with disagreement visible.

Decided with the user (2026-11-28):

- Pitloom reads a kit JSON report file; it can also run `provenancekit` as
  a bounded subprocess behind an explicit opt-in. No new dependency.
- A declared claim and a kit finding are separate records. A disagreement
  is a coded `WARNING:`; the declared record is never retyped or dropped,
  and the exit code does not change.

### Principle: precise inside, mapped at the edge

Ruling (user, 2026-11-28): the internal record keeps every extracted fact
as precisely as the source states it. What a format cannot say is a
serialisation matter (a looser mapping, a comment, a ledger entry) and
never a reason to store less. A fact not recorded at extraction is lost
even after the format improves.

For this work:

- Extraction dataclasses carry the precise value: the dataset role
  (`finetunedOn`, `pretrainedOn`, `validatedOn`), the derivation kind of
  each base model (fine-tune, quantised, merge, adapter), the model family
  with its source, tokenizer facts, and a kit finding in full (every score,
  `match_type`, `verification`, decision, including candidates that are
  not confirmed).
- Only the SPDX assembler decides what is written, through one
  role-to-type table per SPDX version. A fact with no precise target gets
  the nearest type plus a comment and a ledger entry.
- No extraction code tests "can SPDX say this".

## 2. The kit, measured

Probe: kit 1.2.0, Python 3.12, `torch` 2.15.0+cpu, `transformers` 5.5.4,
Linux, 2026-11-28. Models: `distilbert/distilgpt2`, its declared fine-tune
`bkwalsh/distilgpt2-finetuned-wikitext2`, `sshleifer/tiny-gpt2`,
`openai-community/gpt2`.

### What it is

It answers "do model A and model B share weights?". `compare A B` scores
one pair; `scan A` scores A against a bundled database of about 179
reference models. Requires Python >= 3.12, `torch`,
`transformers>=5.5,<5.6`; loads whole weights below 20 GB. Apache-2.0;
the deep-signal database (752 MB download) is CC-BY-4.0. Beta.

It does **not** output a licence, `base_model`, datasets, a relation kind
(fine-tune, quantised, merge), a digest of any weight file, or an SBOM. It
reads only safetensors and PyTorch weights in a folder holding
`config.json`: no GGUF, no ONNX, no single file.

### Measured behaviour

| Probe | Result |
|---|---|
| `--version` | not a flag: exit 2. The version comes from package metadata only |
| stdout with `--json` | the JSON document only; progress, hints and warnings go to stderr |
| stderr | emoji, `ESC[2K`, ANSI colour codes, `huggingface_hub` warnings |
| Fine-tune vs its declared base (`compare`) | `Confirmed Match`, `weights_agree`, pipeline 0.8293 |
| Unrelated pair (`compare`) | `Not Matched`, `weights_only`, pipeline 0.4639 |
| Two runs, `--no-cache` | identical except `time_seconds` and `timing` |
| Local folders, `HF_HUB_OFFLINE=1` | works; `model_a`/`model_b` hold the path as typed |
| Hub id not cached, offline | exit 1, empty stdout, `Error: Failed to extract ...` on stderr |
| A local path that does not exist | **treated as a Hub repo id** (exit 1 here; a network request for an id-shaped path) |
| A single weights file | exit 1 (`not a valid JSON file`) |
| `scan` without the deep-signal database | exit 0; every match is `mfi_only`, `Metadata Match (unverified)`. The distilgpt2 fine-tune "matched" `roberta-base` at 0.79 |
| `scan` with the database, fine-tune of a model **not in the database** | exit 0; three `matches`, all `Not Matched` |
| `scan` with the database, `openai-community/gpt2` | `gpt2`: `exact_arch`, `Confirmed Match`, 1.0; two more entries `Not Matched` |
| Folder with an edited `config.json` (`n_layer` 6 to 12, `vocab_size`) | `config_inconsistent` lists both fields; the decision stays `High-Confidence Match`, `weights_only` |
| Fine-tune repo with no tokenizer files | `tokenizer_score` 0.092, `voa` 0.0 against its own base |

### What follows from the probe

- **`matches` is a candidate list, not a list of matches.** An entry can be
  `Not Matched` or metadata-only. Pitloom records lineage only for an entry
  whose `verification` is `weights_agree` and whose decision is a confirmed
  one; everything else is reported on stderr, never as a relationship.
- **`compare` against the declared base is the dependable mode.** The
  database holds about 179 base models, so `scan` says nothing for most
  fine-tunes. Pitloom already knows the declared base, so it can ask the
  precise question.
- **A tokenizer score is not a tokenizer fact.** It is low when one side
  ships no tokenizer files. Pitloom records it as a score only and draws no
  "tokenizer changed" conclusion from it.
- **Reference ids are short names** (`gpt2`, not `openai-community/gpt2`);
  the namespace is in `family_id` (`openaicommunity--gpt`), lossily. A
  match is compared with a declared base on the last path segment plus the
  family id, and a comparison that cannot be decided is said, not guessed.
- **The report names its subject by a typed path or id only.** No digest
  binds it to the weights (FG entry, section 6).
- **A missing path becomes a network lookup.** The runner checks that every
  local operand exists as a directory holding `config.json` before it
  starts the kit.

### Report fields (measured)

`scan --json`: `model_info` {`model_path`, `model_type`, `architectures`,
`hidden_size`, `num_hidden_layers`, `num_attention_heads`,
`num_key_value_heads`, `head_dim`, `intermediate_size`, `vocab_size`,
`tie_word_embeddings`, `hidden_act`, `num_parameters`, `arch_hash`,
`family_hash`, `param_bucket`, `has_weight_signals`, `config_inconsistent`},
`matches[]` {`asset_id`, `model_id`, `family_id`, `family_name`,
`param_bucket`, `match_type`, `scores`, `provenance_decision`,
`elapsed_ms`}, `match_count`, `elapsed_ms`, `extract_seconds`,
`lookup_seconds`. Match `scores`: `pipeline_score`, `identity_score`,
`mfi_score`, `mfi_tier`, `mfi_match_type`, `tokenizer_score`, `eas`, `nlf`,
`lep`, `end`, `wvc`, `tfv`, `verification`.

`compare --json`: `model_a`, `model_b`, `signals` {`eas`, `nlf`, `lep`,
`end`, `wvc`, `tfv`, `voa`}, `scores` {`mfi_score`, `mfi_tier`,
`mfi_match`, `identity_score`, `tokenizer_score`, `pipeline_score`,
`provenance_decision`, `verification`}, `interpretation` {`label`,
`colour`}, `time_seconds`, `timing`, `config_inconsistent[]` {`field`,
`declared`, `observed` (a list), `model`}.

Values seen: `match_type` `exact_arch`, `similarity`, `mfi_only`
(documented also: `exact`); `verification` `weights_agree`, `weights_only`,
`unverified` (documented also: `weights_weak`, `weights_conflict`,
`weights_shallow`); decisions `Confirmed Match`, `High-Confidence Match`,
`Metadata Match (unverified)`, `Not Matched`. Any score can be `null`.
Note the two spellings `mfi_match` and `mfi_match_type`.

## 3. Field matrix

Evidence: everything from the kit is `declared` with source "Model
Provenance Kit" and its report; nothing is `measured` by Pitloom.

| Kit field | Pitloom | SPDX | Note |
|---|---|---|---|
| confirmed match, `weights_agree` | kit lineage finding | relationship (section 4.1) | scores in the comment, fixed key order |
| other `matches[]` entries | kept in the finding list with their decision | none | `INFO:` count on stderr |
| `config_inconsistent[]` | finding per field | annotation on the model package | coded `WARNING:` |
| `arch_hash`, `family_hash`, `param_bucket` | `extra_data["mpk.*"]` | same route as `hf.*` | |
| `model_type`, `architectures`, `hidden_size`, layer and head counts, `vocab_size`, `hidden_act` | fill only a field still absent | `ai_typeOfModel`, `ai_hyperparameter` | the file's own statement and the sidecar config win |
| `num_parameters` | fill only if absent | `ai_hyperparameter` `parameters` | declared (the kit takes it from the Hub), FG-1 |
| `tokenizer_score`, `tfv`, `voa` | score in the finding comment | relationship comment | no conclusion drawn |
| `time_seconds`, `timing`, `elapsed_ms`, `*_seconds`, `interpretation.colour` | dropped | none | not reproducible, not data |
| `model_path`, `model_a`, `model_b` | used to bind the report | never embedded when a local path | absolute-path rule |

## 4. Decisions

### 4.1 Relationship for a kit finding

The kit proves shared weights. It does not prove direction, and an
`exact` match can be the same model.

- The match is the declared base: a second `descendantOf` from the model
  to the same base package, under the enrichment `CreationInfo` naming the
  kit as a `Tool`. The declared edge stays as it is.
- The match is not a declared base, or nothing is declared: relationship
  type `other`, comment starting `shares-weights-with`, to a stub package
  for the reference model. Never `descendantOf`.
- The declared base and a confirmed match differ, or a `compare` against
  the declared base is `Not Matched`: both records as above (the `Not
  Matched` case adds no relationship, only an annotation on the declared
  edge's source package) and a coded `WARNING:`.

### 4.2 Binding a report to a model

A report applies to a model when its subject (`model_info.model_path`, or
`model_a`/`model_b`) is that model's Hub id, or resolves to its folder. For
`pitloom model <one target>` with one report, a subject that matches
neither is a coded `WARNING:` and the report is not applied. The report
file's SHA-256 goes into the provenance string. Several reports are
allowed (a `scan` and one `compare` per declared base).

### 4.3 Sidecar files of a local folder

`config.json`, `generation_config.json`, `tokenizer_config.json` and
`tokenizer.json` beside a weight file describe every model file in that
same directory (not subdirectories, which commonly hold another export
such as `onnx/`). Read through the same mapping functions as the Hub
route. Precedence: the weight file's own statement, then the sidecar
config, then the card. A GGUF file takes nothing from its folder (ruling
2026-11-28): it describes itself, and a GGUF quantisation kept beside its
source checkpoint would otherwise take that checkpoint's `torch_dtype` and
tokenizer.

### 4.4 Tokenizer in SPDX

Tokenizer files become `software_File` elements `contains`ed by the model
package, each with its measured digest. Facts (`tokenizer_class`,
`model_max_length`, vocabulary size, counts of added and special tokens;
GGUF `tokenizer.ggml.model` and `.pre`) go to `ai_hyperparameter`. SPDX
has no relationship saying "this file is the model's tokenizer" (FG
entry).

### 4.5 Model family

Sources, in precedence order: the weight file's own statement (GGUF
`general.basename`), the sidecar `config.json` `model_type`, then the kit
(`matches[].family_name` and `family_id` of a confirmed match only;
`family_hash` of the model itself). A candidate that is not confirmed gives
no family.

SPDX has no model-family property, in 3.0.1 or in the 3.1 development
model (checked 2026-11-28: `AIPackage` there adds only
`isoAutomationLevel`). Recorded as `ai_hyperparameter` `model_family`,
with a ledger entry; `ai_typeOfModel` is not used for it (FG-2 already
notes that list is overloaded).

### 4.6 `finetunedOn`

Checked 2026-11-28 against the SPDX model sources:

- 3.0.1 (what Pitloom emits, and all `spdx_python_model` binds): no
  `finetunedOn`. Lineage types present: `trainedOn`, `testedOn`,
  `ancestorOf`, `descendantOf`, `hasVariant`, `modifiedBy`.
- 3.1 development: adds `finetunedOn`, `pretrainedOn`, `validatedOn`
  ("The `from` Element has been finetuned on the `to` Element(s)."). The
  `to` end is untyped: a dataset or a base model are both allowed.
  Nothing for quantised, merged, distilled, adapter or tokenizer.

Pitloom already carries the `finetunedOn`, `pretrainedOn` and
`validatedOn` roles for datasets and writes them as `other` plus a comment
(`assemble/spdx3/dataset.py: _ROLE_TO_RELATIONSHIP`). So:

- Extraction records the precise role: a dataset a fine-tune's card names
  is `finetunedOn` when the model declares a base model with relation
  `finetune` (the card's datasets describe the fine-tuning, the base's own
  datasets are the pre-training); otherwise `trainedOn`. The provenance
  string says the role was derived from the base-model relation.
- Serialisation under 3.0.1: `finetunedOn` and `pretrainedOn` are written
  as `trainedOn` with the precise role in the comment (both are training,
  so the looser type is true and a reader keyed on `trainedOn` keeps the
  edge); `validatedOn` stays `other` plus a comment (it is neither
  training nor testing). This replaces today's `other` for the first two.
- A fine-tuned model to its base stays `descendantOf` under 3.0.1, with
  the relation kind in the comment. Under 3.1 it could also be
  `finetunedOn` the base; noted in the ledger, not built.
- One table maps role to relationship type per SPDX version, so a 3.1
  output switches three roles on without touching extraction.

### 4.7 Running the kit

- Opt-in flag `--provenance-scan`, CLI and library argument only; not a
  `pyproject.toml` key (same reasoning as `--trust-model-files`: it loads
  weights and starts network clients).
- For each model: one `compare <model> <declared base>` per declared base,
  and one `scan <model>`.
- Operands: a local operand must be an existing directory with
  `config.json`, checked before the start. `--offline` refuses a Hub-id
  operand and sets `HF_HUB_OFFLINE=1`; a base known only by Hub id is then
  "not attempted", said once.
- Never passes `--trust-remote-code`. Always `--json`; a private
  `--cache-dir` in a temporary directory.
- Bounded: wall-clock timeout, stdout byte cap, process-group kill. The
  shared core is factored out of `extract/remote/_git_run.py`.
- stderr is attacker text with control sequences: one line each, through
  `loggable()`, relayed, never parsed.
- Version: read from the `cisco-ai-provenance-kit` distribution metadata of
  the interpreter behind the command when it can be found; else absent.
- Not installed, an unsupported target (single file, GGUF, ONNX), a
  timeout, a non-zero exit: each a coded message; the model is still
  listed.

### 4.8 Determinism

A report file is input: same report, same SBOM bytes. Timing fields are
dropped and floats are written as the report spells them (four decimals in
1.2.0), not re-rounded. A subprocess run depends on the kit version and
its database; both are named in the provenance string, and the docs say a
reproducible build pins a report file instead.

### 4.9 Sidecar-only tier: every source we can reach

Ruling (user, 2026-11-28): use every source that can be reached. A model
whose weight format has no reader yet is still listed, with what the files
around it say.

The facts beside the weights (`config.json`, `generation_config.json`,
tokenizer files, the model card) do not depend on the weight format. So a
recognised but unread format gets a sidecar-only entry:

- **Recognise**: the format is named by a file-name or magic-byte rule
  only; no weight is parsed. First set: Flax (`flax_model.msgpack`),
  TensorFlow Lite (`.tflite`, `TFL3` at offset 4), Core ML (`.mlmodel`,
  an `.mlpackage` directory by its `Manifest.json`, a compiled
  `.mlmodelc` directory), `rust_model.ot`, OpenVINO IR
  (`openvino_model.xml` with its `.bin`), TensorFlow SavedModel (a
  directory with `saved_model.pb`), Orbax (per
  [jax-orbax-support.md](jax-orbax-support.md)). The probe below
  corrected this list.
  Already covered with no new code: MLX `.safetensors` and `tf_model.h5`
  (supported formats, sidecars now read).
- **Record**: the model file (or directory) with its measured digest and
  size; config, tokenizer, family, base models and dataset roles through
  the same sidecar and card path as a read format; the format name.
- **Say what was not read**: every field that needs the weights
  (parameter count, tensor types, the format's own metadata) is
  `not_measured` with reason "no reader for this format", once per model,
  through the existing unread-format message and evidence segment. Never
  silent, never a guessed value.
- **A lone file with no sidecars** is listed as today's unread stub: name,
  format, digest.
- **Directory-shaped models** (SavedModel, `.mlpackage`, Orbax) need the
  directory-target branch the JAX and TensorFlow design docs already call
  for; the tier defines what such a candidate records, that branch defines
  how it is discovered. They ship second.
- A later header reader for a format replaces `not_measured` facts with
  measured ones and changes nothing else (precedence is unchanged: the
  file's own statement, then sidecars, then the card).

#### Probe of real repositories (Hub file listings, 2026-11-28)

Listings only; no file was downloaded or parsed. Repositories:
`google-bert/bert-base-uncased`, `openai-community/gpt2`,
`distilbert/distilgpt2`, `cross-encoder/ms-marco-MiniLM-L6-v2`,
`sentence-transformers/all-MiniLM-L6-v2`,
`mlx-community/parakeet-tdt-0.6b-v3`,
`lmstudio-community/Qwen3.8-27B-MLX-4bit`, `argmaxinc/whisperkit-coreml`,
`Synaptics/MobileNetV2`, `Steenslid/ecg-ptbxl-classification`.

| Seen | Consequence |
|---|---|
| One folder holds the same model in many formats: `model.safetensors`, `pytorch_model.bin`, `flax_model.msgpack`, `tf_model.h5`, `rust_model.ot`, `64.tflite`, `model.onnx`, `coreml_model.mlmodel` | The first set of names is right; add `rust_model.ot`. All share one `config.json`, so the tier fills them at once |
| These are serialisations of **one** model, not several models | Open: one `ai_AIPackage` per file (today) says N models. Needs a ruling: one package with N files, or N packages linked `hasVariant`. Record the grouping fact internally either way (same folder, same config) |
| Exports in subfolders: `onnx/` carries its own `config.json` and tokenizer files; `coreml/.../*.mlpackage/` and `openvino/` carry none | "Same directory only" is right for `onnx/`. For a subfolder with no sidecars the parent's `config.json` is a weaker source (same repository, export of the same model): record it as such, lower in precedence, with its path in the provenance |
| MLX repositories are `.safetensors` (single or sharded with `model.safetensors.index.json`) plus `config.json`; none of the two used `.npz` | MLX needs no new code. Drop the `.npz` rule: a `.npz` beside a Keras model was normalisation parameters, not weights |
| Tokenizer files beyond the list in 4.4: `tokenizer.model`, `tokenizer.vocab`, `vocab.txt`, `chat_template.jinja` | Add to the tokenizer file list (digest only; `tokenizer.model` is SentencePiece and is not parsed) |
| More sidecars: `preprocessor_config.json`, `processor_config.json`, `config_sentence_transformers.json`, `modules.json`, `model.safetensors.index.json` | Candidate sources for a later pass; list them with digests now |
| Core ML appears three ways: `.mlmodel` file, `.mlpackage` directory (`Manifest.json`), compiled `.mlmodelc` directory (`metadata.json`, `model.mil`) | Three recognisers; `.mlmodelc/metadata.json` is itself a readable metadata source |
| OpenVINO pairs `openvino_model.xml` + `.bin`; `.mlir` beside `.tflite` | Add OpenVINO IR to the format list; `.mlir` is not a model file |
| `base_model:quantized:` tags on MLX and ONNX-export repositories | The lineage work already records this relation |

Still to do before building: download one small file per format to confirm
the magic-byte rules, and settle the one-model-many-files question.

## 5. Work packages and file ownership

One owner per file; an agent touching another's file asks first.

| WP | Scope | Owns | Agent |
|---|---|---|---|
| F | fixtures | `tests/fixtures/aimodels/hf-folder/`, `tests/fixtures/provenance-kit/`, GGUF lineage generator, `tests/_model_fixtures.py` additions | Haiku/Sonnet, low |
| 1 | shared config mapping, local sidecar reader | `extract/remote/huggingface_field.py`, new `extract/ai_model/hf_sidecar.py`, scanner hook-in | Opus, high |
| 2 | tokenizer facts and files | new `extract/ai_model/tokenizer_facts.py`, GGUF tokenizer keys, `_ai_package.py` tokenizer part | Sonnet, medium |
| 3 | lineage list, GGUF base model, multi-base edges | `core/ai_metadata.py`, `extract/ai_model/gguf.py` lineage part, `assemble/spdx3/ai.py` lineage part, `enrich/readme.py` | Opus, high |
| 4 | report reader and enricher | new `enrich/provenance_kit/`, `core/enrich_config.py` | Opus, high |
| 5 | kit findings in assembly, conflicts | assembly of findings, conflict detection | Opus, high; Fable review |
| 6 | subprocess runner | shared runner core, `enrich/provenance_kit/_runner.py` | Opus, high; Fable security review |
| 7 | messages, flags, config keys, CLI matrix | `messages/`, `cli/parser.py`, `core/_config_keys.py`, `scripts/manual_cli_checks/_matrix_plan.py` | Sonnet, medium |
| 8 | base model's datasets on the base package (built) | `extract/remote/huggingface_dataset.py` caller | Sonnet, medium |
| 9 | docs, skills, changelog, ledger | `docs/`, `skills/`, `CHANGELOG.md`, ledger | Haiku, low |
| 10 | sidecar-only tier (4.9): probe real repositories; recognise single-file formats; then directory-shaped ones | `core/ai_metadata.py` format list, `extract/scanner.py` candidate rules, new recognisers under `extract/ai_model/`, fixtures | probe: Fable; single-file: Sonnet, medium; directories: Opus, high |

Order: F, 1, (2 with 3), 4, (5 with 7), 6, 8, 9. Four PRs: native metadata
and tokenizer; lineage; kit report; kit subprocess.

## 6. Format gaps to enter in the ledger (with the code that meets them)

- No relationship type for "shares weights with" (similarity without
  direction); `other` plus a comment is used.
- The kind of derivation (fine-tune, quantised, merge, adapter) has no
  property; it stays in the `descendantOf` comment.
- No relationship marks a file as a model's tokenizer.
- A kit report carries no digest of the weights it examined, so the SBOM
  cannot prove which bytes a finding is about (a gap in the report format,
  not in SPDX). Also a field-notes finding.
- No property for a model family; `ai_hyperparameter` `model_family` is
  used.
- `finetunedOn`, `pretrainedOn` and `validatedOn` exist only in the 3.1
  development model; under 3.0.1 the first two are `trainedOn` plus a
  comment, `validatedOn` `other` plus a comment (section 4.6, FG-21).
- Scores are confidence values: existing FG-13.

## 7. Suggestions for the kit's maintainers (draft, not sent)

A `--version` flag and a version field in the JSON; digests of the weight
files examined; the reference model's full Hub id and revision in a match;
a refusal, not a Hub lookup, for a path-shaped operand that does not
exist; `matches` limited to matches, or a separate candidate list.
