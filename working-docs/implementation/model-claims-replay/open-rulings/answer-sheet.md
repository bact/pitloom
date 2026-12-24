---
Created: 2026-12-22
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: answer sheet

See also: [open-rulings.md](../open-rulings.md) (the index and the summary
tables) and the group files it lists, which hold each entry in full.

No point is open. R-70 (the kit's score) was ruled again on 2026-12-24: keep as
built. All points of (b) were ruled on 2026-12-24. All of
(a) and (c), R-11 to R-13, R-18 to R-20, R-33, R-37, R-40, R-43, R-47, R-70 to R-73 and
R-76 are ruled as recommended (owner, 2026-12-23), and R-78 is ruled B. The rows of the ruled ones are kept as asked. Re-checked on 2026-12-22 against `main` at 5b98faa3, after #792,
#795, #796 and #797. The lines here are the
advice given; each entry holds its ruling.

How to answer, in one reply:

- "(b) as recommended", or the letter per id: "R-47 A, R-12 B";
- for (c), a letter, a number, or "wait".

What blocks 0.26.0: that release freezes every name it writes (step 9, "a
released term is never renamed"), so no word may still be provisional.
R-71 to R-76 are ruled, and so are `no-match`, `split` and the 13 licence words
(owner, 2026-12-23): `PROVISIONAL` (`core/claim/_vocab.py`) is empty.
**R-79, R-80, R-81** set what the step 9 pull request holds: R-80 is ruled,
R-81 is ruled into step 8 and R-79 into step 9 (owner, 2026-12-24). Nothing else
blocks. The second part of (b)
changes SBOM content, so it is best ruled before the release too.

## (a) Bulk confirm

Ruled: all confirmed (owner, 2026-12-23), with a remark on R-35, R-82 and R-88
(in their entries). 28 points: high confidence, each keeps what is built. `*` marks a name that
0.26.0 freezes.

| Id | Point | Why keep |
| --- | --- | --- |
| R-08 | Card relation recorded on no edge | the card's statement stays a claim; dropping it loses a fact |
| R-09 | `base_model: []` states no base | an empty list is a statement; a blank text is absent (#795), probed |
| R-10 | Two Hub relation tags for one base | first tag, said in an `INFO:`, the other in a `conflict/1` record |
| R-22 | `.tflite` over the weights bound | the bound stops the count only: model kept, count `not-measured` |
| R-23 | `source-malformed` for a bad `.tflite` | one reason, the defect in the line; a word can be added later |
| R-24 | `.tflite` is a read suffix | one role table for every route |
| R-26 | `.mlmodel` is a read suffix | Core ML has no magic bytes |
| R-30 | Format as the `AiModelFormat` word | one vocabulary, already in `FORMAT=` |
| R-31 | Container of a name-decided format is a `Note` | the bytes show a container, not the format |
| R-35 | No type of model for a Core ML network | no ruled word fits; `model_type` keeps the name |
| R-38 | A companion file over a limit is `refused` | nothing of it is parsed |
| R-44 | An unexpected exception fails the run | memory exhaustion is no property of the file |
| R-45 | `loom enrich` reads no companion file | the fragment holds no fact of the model |
| R-51 | A link under a companion file's name is confined | ruled 2026-12-20 (slice 3) and built |
| R-55 | `provenance-kit-unsupported` | the code is by cause; the old one was never released |
| R-57 | Conflict candidates take their own claim's role | built by #775: card `declared`, kit `detected` |
| R-59 | No kit looked for where the scan has no effect | the `WARNING: Options:` line already says it |
| R-61 | A folder path ending in white space is not scanned | the kit strips the path; the skip is said |
| R-67 | `compare` is `Method: matched`, no technique | ruled at #761 question 9 |
| R-69 | A folder scan is recorded of the one file loaded | a claim names the file measured |
| R-74 * | `inconclusive` final | the kit rulings of 2026-12-21 use the word |
| R-75 * | `no-weight-signals` final | ruled in use 2026-12-21 |
| R-77 | No `reference` reason word yet | no reader needs it; addable later (R-78 B) |
| R-80 | `not-able` becomes `unable` with step 9 | one change of schemas and tables, not two |
| R-82 | The fold runs in every builder | two routes of one document disagreed before |
| R-83 | Conflicting completeness or time keeps both edges | two statements; the `INFO:` says so |
| R-87 | TF Lite operators and signatures as properties | a fact not recorded is lost; FG-37 |
| R-88 | Companion properties in the annotation only | a family or a tokenizer class is no hyperparameter |

## (b) Read, then pick

47 points, in three parts by release impact. "Built" is today's output. The
recommended option is marked; confidence is medium unless said.

### Blocks 0.26.0 or sets the step 9 switch

**R-76 Provisional reason words.** Which of `tool-missing`, `reader-not-run`,
`access-denied` and `outside-project` are final?

- A (built): all four provisional; not possible at the release.
- B: drop `tool-missing` and `outside-project`.
- C (recommended): the first three final, each has a writer; `outside-project`
  dropped until one exists. The SBOM does not change; the registry, schemas
  and term pages do.

**R-73 `conventional-file-name`.** Final name of the technique for a format
told by a file's whole name (Flax, `rust_model.ot`)?

- A (built, recommended): final; `Technique: conventional-file-name` on those
  claims. Neither `file-extension` nor `file-name-stem` says the whole name
  decided.
- B: `file-extension` with a `Note`; one word fewer.

**R-71 `file-extension` for a format told by its suffix.**

- A (built, recommended): `Technique: file-extension`; same class and basis.
- B: a new word `model-file-suffix` on those claims. Since R-78 B it breaks
  no reader; it is a second word for one act.

**R-72 A marker file as `format-signature`.**

- A (built, recommended): `Technique: format-signature | Location: <marker>`
  for `saved_model.pb`, `Manifest.json`: the marker's bytes are read.
- B: a new technique `marker-file`.

**R-79 `Reason-Class`: now or with step 9?** Ruled (owner, 2026-12-24): see its entry.

- A (default, recommended): with step 9; no key on a source outcome until
  then.
- B: now; every source outcome gains `Reason-Class`, goldens change twice.

**R-81 `conflict/2`: now or with step 9?** Ruled: in step 8, in three pull
requests by area (owner, 2026-12-24).

- A (default, recommended here): with step 9; every conflict Annotation stays
  `conflict/1` until then. R-68 waits on it.
- B: now; every conflict Annotation's schema string changes at once.

### Changes what the SBOM holds

Recommended against the built default first.

**R-12 A fragment amends the relation edge** (high). Ruled B (owner,
2026-12-23).

- A (built): `loom enrich` says a `WARNING:` of the code
  `field-not-recordable/fragment-relation`; the enriched SBOM's edge has no
  relation.
- B (recommended): the fragment restates `descendantOf` with the comment
  `derivation: <word>`; the merge joins it. The variant, its page and skill
  quotes go. Ruled in principle on 2026-12-21; #777 built the fold.

**R-47 A blank hyperparameter string.** Changed on re-check (was keep, high).
Ruled B (owner, 2026-12-23).

- A (built): `"torch_dtype": ""` is written as an `ai_hyperparameter` entry
  with the value `""` (probed), on both routes.
- B (recommended): a blank value is absent: no entry, no line. The ruling of
  2026-12-21 (#795) counts an empty text as absent where the format gives it
  no meaning; a blank `model_type` is already left out.

**R-13 A library caller's base model text.** Ruled B (owner, 2026-12-23).

- A (built): the claim's asserter is `originator`.
- B (recommended): `Asserter: sbom-author`, and a `conflict/1` record where
  it differs from the file or the card. One asserter is not passed off as
  another.

**R-33 A format a library caller states.** Follows R-13: ruled B with it
(owner, 2026-12-23).

- A (built): the format line, no claim.
- B (recommended): one `declared` claim, `Asserter: sbom-author`.

**R-11 An unknown card relation word** (`base_model_relation: distill`). Ruled
C (owner, 2026-12-23).

- A (built): ignored, no line (probed).
- B: a coded `INFO:` naming the word; the SBOM does not change.
- C (recommended): the edge's comment says `derivation: distill`, with its
  claim and no implied dataset role. A blank word stays absent. Say whether
  `unknown` should be left out: no placeholder word is read for this field.

**R-29 Member files and an ID registry.** Ruled (owner, 2026-12-24): see its entry.

- A (built): `loom model DIR --id-registry` mints `File-member-N`; a project
  with the same registry reuses the registry's id for the same file.
- B (recommended): look each member up first, mint only for a file the
  registry does not hold. One identity rule for both routes.

**R-37 Which tokenizer facts are kept.** Ruled C (owner, 2026-12-23).

- A (built): class and vocabulary size only.
- B: every stated fact and count as properties.
- C (recommended): A plus the stated maximum length, which the Hub route
  already writes (`hf.tokenizer_max_length`), with its "no limit" rule.

**R-40 A model whose own read gave nothing.** Ruled C (owner, 2026-12-23).

- A (built): a failed, refused, gated or library-less model takes no fact of
  the folder; a model with no reader does.
- B: fill all four.
- C (recommended): fill for a gated read and a missing library (the file is
  sound); a failed or refused read stays empty.

**R-68 A `Not Matched` compare.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): `base-model-conflict` `WARNING:`, outcome
  `inconclusive` / `no-match`, no record: `conflict/1` has no value for "not
  this model".
- B: a conflict Annotation with that side. If wanted, say so before
  `conflict/2` is published.

**R-58 The enrich fragment carries no claims.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): relationship and enrichment records only; the claim
  form of that record is step 9's.
- B: add the `fields/2` claims and the outcome to the fragment.

**R-36 A member file that could not be hashed.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended for now): the comment `not measured: ...` on the
  `software_File`.
- B: a `not-measured` claim on the file; needs claim entries on every file
  element (OP6), one decision for all files.

**R-85 SPDX home of the format.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): two lines of `ai_AIPackage.comment`, such as
  `Model file format: gguf`; gap FG-39.
- B: a `property.*` entry of the annotation only, or `software_contentType`
  (a media type, on a file).

**R-89 A model's own type against the folder's.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): `ai_typeOfModel` from the file, `model_family` from
  the folder, each with its claim; no record. Two vocabularies, so a record
  would invent conflicts.
- B: a conflict Annotation, or no `model_family` when the file states a type.

**R-84 A restatement under the base's own `spdxId`.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): completeness and times are not amended; a conflict
  is a `fragment-conflict` `WARNING:`. One id is one element.
- B: amend, as for an id of the fragment's own.

**R-42 `NaN` and `Infinity` in a config.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): written as hyperparameter values `NaN` and `INF`
  (probed). #795 agrees: a value that is no text is real.
- B: drop a value that is no finite number, with an outcome on the file.

**R-25 A folder of several serialisations.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): `model-ambiguous`, the user names one file; a
  project scan relates them by `hasVariant`.
- B: one package for the folder by a single-model rule (a silent pick).

**R-28 Core ML `writing_tool`.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): the technique
`format-implied`; B: another technique. No other says it more truly.

**R-32 Keras versions.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): `.keras` v3 is
`format-implied` with no `Location`, the HDF5 generation `code-lookup`. The
source proposes no B.

**R-39 Which file a folder describes.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): NumPy and four trainer state names (and
  `rng_state_<n>.pth`) take no fact of the folder.
- B: a pattern (`optimizer*.pt`), or only the folder's primary takes the
  facts; both change more models than the sweep covered.

**R-41 `Container` of a model named on its own.** Ruled (owner, 2026-12-24): see its entry.

- A (built, recommended): the caller's name for the folder, else the
  folder's own name; a bare file name names none. One SBOM whatever the
  working directory.
- B: always the caller's name, or no `Container`.

**R-27 Core ML has no conventional name.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): none, the
same-stem rule links `model.mlmodel`; B: invent a conventional name.

### No change to what the release freezes

Lines, codes, limits, which files are read or scanned, and features not
built. Recommended against the built default first.

**R-54 A companion file over the reader limit.** Ruled (owner, 2026-12-24): see its entry.

- A (built): the plain `[over-cap]` line; the outcome's reason is
  `over-reader-model-limit` (probed).
- B (recommended): a line of the variant `over-cap/reader-model-limit` for a
  file beside a model, so code and reason agree.

**R-66 Skill discovery of the kit.** Ruled (owner, 2026-12-24): see its entry.

- A (built): the description of `sbom-generate` is at 1,024 characters; no
  trigger names the kit.
- B (recommended): trim the format list or split a model skill off, then
  re-run the trigger audit. A skill is found through its description only.

**R-15 Lineage fetch: name and config** Ruled (owner, 2026-12-24): see its entry. (not built). A (recommended):
`--base-model-depth`, flag and library keyword only, said in the docs as an
exception to the cascade; B: a `--config` key too.

**R-16 Lineage fetch: who downloads** Ruled (owner, 2026-12-24): see its entry. (not built, high). A (recommended):
Pitloom, with its byte cap and timeout; B: the kit, unbounded.

**R-17 Lineage fetch: where downloads go** Ruled (owner, 2026-12-24): see its entry. (not built). A (recommended): the
user's Hugging Face cache, each file said in an `INFO:`; B: a private
temporary cache, downloaded again each run.

**R-21 Reason for a depth refusal** Ruled (owner, 2026-12-24): see its entry. (not built). A (recommended): keep
`not-cached`, the depth in a `Note`; B: a word of its own, addable later.

**R-14 Online Hub rename lookup.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): none, the `INFO:`
says the relation is on no edge; B: follow the Hub's redirect when online.

**R-34 Core ML bundles.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): `.mlpackage` and
`.mlmodelc` recognised, unread; B: a reader for each, a follow-up.

**R-46 Per-field limits.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): a cut hyperparameter is
said in the model's own `over-cap` line; B: an outcome on the file.

**R-48 Wheel and sdist members.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): not read as files
beside a model; B: read them, a feature with its own precedence case.

**R-49 A link out of a clone.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): its `WARNING:`, no
file listed, no outcome (follows the ruling of 2026-12-20); B: an outcome
`refused` / `outside-project`, which R-76 C drops.

**R-50 A Git LFS pointer for a companion file.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended):
listed with no digest and the reason, no line; B: an outcome `unavailable`,
which is never written by rule.

**R-52 Vocabulary count without a parse.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): memory is
the file's bytes, a duplicate key counts as written; B: a full parse (about
600 MiB) or the grammar over the whole file (slower).

**R-53 `tokenizer.json` limits.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): 64 MiB and
16,777,216 tokens; B: other bounds.

**R-56 A model the kit is not run on.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): the
`WARNING:` only; B: an outcome, for which no word fits.

**R-60 `provenance-scan-unsafe`.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): a code of its own;
B: a variant of `provenance-scan-unusable`, which denies a report was read.

**R-62 `transformers_weights`.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): no run unless it is
`null` or the model's own file; B: no run whenever the key is present.

**R-63 An unreadable model is still scanned.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): yes,
two `failed` outcomes of two sources; B: no scan.

**R-64 `configuration_files`.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): no run; B: resolve
the file as transformers does, a private algorithm.

**R-65 `adapter_config.json`.** Ruled (owner, 2026-12-24): see its entry. A (built, recommended): no run; B: allow it
when `peft` is absent from the kit's environment.

## (c) Close calls

6 points of low confidence. None blocks; R-86 and R-70 change SBOM content.

**R-86 `contains` for a config file.** Ruled: `contains` for all, and
`hasMetadata` beside it for `config.json` and `generation_config.json` (owner,
2026-12-23).

- A (built, leaning): `contains` for all nine companion files, gap FG-34.
- B: `hasMetadata` for `config.json`.
- Settles it: a rule for which files are metadata (`generation_config.json`,
  `tokenizer_config.json`), and whether a consumer you target looks for
  `hasMetadata`.

**R-70 Caps of the kit's report.** Ruled C (owner, 2026-12-23).

- A (built): 10 matches, 1,000 items, nesting 16, no score range;
  `pipeline_score` can sit on a `weight-comparison` claim.
- B: a range of 0 to 1, and a list over the cap refused as malformed.
- C (leaning): A, but `pipeline_score` on the claim of its tier's technique.
- Settles it: the kit's report format (what `pipeline_score` is at each tier
  and its range), already a deferred study.

**R-43 Config files not in UTF-8.** Ruled A (owner, 2026-12-23).

- A (built, leaning): a UTF-16 `config.json` is parsed; a UTF-16
  `tokenizer.json` gives `json-malformed` (probed).
- B: refuse both, or read both.
- Settles it: whether any real config or tokenizer file is not UTF-8. None is
  known; if none, either option is safe and A needs no work.

**R-18 Lineage fetch: byte cap** (not built). Ruled: 8 GiB per model by default
(owner, 2026-12-23).

- Options: per file, per model (leaning, a setting of its own, counted on
  bytes received) or per run; the default number.
- Settles it: your number. 512 MiB refuses most base models; 8 GiB is
  suggested. The sizes of the bases you expect to fetch would fix it.

**R-19 Lineage fetch: base models per generation** (not built). Ruled: depth 0
and 1 only (owner, 2026-12-23).

- Options: depth 0 and 1 only (leaning); a bound per generation; no bound.
- Settles it: whether anything will read a base model of generation 2.
  Nothing does today.

**R-20 Lineage fetch: depth and base model cards** (not built). Ruled: the same
depth (owner, 2026-12-23).

- Options: the same depth governs reading a base model's card for datasets
  (leaning), or a setting of its own.
- Settles it: whether #762 decision 5 is built. Until then it can wait.

## Noticed in the re-check, not among the 89

Each needs an owner's word before any change.

- A card's `base_model: UNKNOWN`, `N/A` or `none` draws a package of that
  name and a `descendantOf` edge (probed). No placeholder word is read for a
  base model; the ruling of 2026-11-23 adds words only with real inputs and
  a sweep. **Ruled (owner, 2026-12-23), built (#820):** `UNKNOWN` and `N/A` are
  absent, so the next source is asked; `none` states that there is no base; no
  package is written for any of them, and an `INFO:` says so.
- The Hub route keeps a hyperparameter of any type and a `model_type` of
  spaces; a local folder keeps scalars only and drops the blank type (read in
  `_hub_config_fields.py`, not run).
- `Infinity` in a config is written `INF` (R-42).
- The masking of `code` and `model_key` in every URL is on an unmerged
  branch; it changes no recommendation here (notes at R-12, R-13, R-17, R-29).
