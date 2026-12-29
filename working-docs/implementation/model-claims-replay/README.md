---
Created: 2026-12-15
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: decision log

> Superseded in part: 0.26.0 writes no provenance form of 0.25.2 or
> earlier, and only its credential check reads one (to stop too). What this log and its slice pages say of the old strings,
> `conflict/1` and the state of `main` on a given date is history.

See also: [mapping.md](mapping.md) (the old stack's words and the Model
Provenance Kit's outputs in the claim model; what `main` ruled and did
not build), [relationships.md](relationships.md) (how `main` states the
provenance of a relationship), [slice-2.md](slice-2.md) (slice 2: the
vocabulary), [slice-3.md](slice-3.md) (slice 3: formats
with no reader, model directories, the grouping of one folder's files),
[slice-4.md](slice-4.md) (slice 4: the files beside a model),
[slice-5.md](slice-5.md) (slice 5: several base models; its review
rounds: [slice-5-review-rounds.md](slice-5-review-rounds.md); its
follow-ups: [slice-5-follow-ups.md](slice-5-follow-ups.md); the GGUF
header against card study behind its 2026-12-20 rulings:
[gguf-card-study/README.md](gguf-card-study/README.md); the derivation
mapping and the slice-5 rulings built after it:
[derivation-mapping.md](derivation-mapping.md)),
[slice-6.md](slice-6.md) (slice 6: the role of a card's datasets),
[slice-7.md](slice-7.md) (slice 7: model variants, `hasVariant`),
[slice-9.md](slice-9.md) (slice 9: the TensorFlow Lite reader),
[slice-10.md](slice-10.md) (slice 10: the Core ML reader; what its count
leaves out: [coreml-count.md](coreml-count.md)),
[coreml-package.md](coreml-package.md) (its `.mlpackage`),
[format-fact.md](format-fact.md) (a model's format as a fact),
[../../design/provenance-taxonomy/README.md](../../design/provenance-taxonomy/README.md)
(the claim model), and the words added here, each with its reasons:
[source.md](../../design/provenance-taxonomy/source.md#the-kind-companion-file-final-2026-12-17),
[method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md),
[reason.md](../../design/provenance-taxonomy/reason-model-provenance.md).

The model provenance work of pull requests 589 and 618 to 621 (base
models, sidecar files, tokenizer facts, the Model Provenance Kit, TF Lite
and Core ML readers) was written on the old provenance strings
(`Source | Field | Method | Evidence`). `main` has since rebuilt
provenance as typed claims (`src/pitloom/core/claim/`). This log records
how that work is replayed on `main`, slice by slice: each mapping choice
with the alternative not taken, every new vocabulary word, and what a
user of the old branches would see change. It starts with slice 2, the
vocabulary ([slice-2.md](slice-2.md)); later slices add to it, each on a page of its own
(slice 3: [slice-3.md](slice-3.md); slice 4: [slice-4.md](slice-4.md); slice 5: [slice-5.md](slice-5.md);
slice 6: [slice-6.md](slice-6.md); slice 7: [slice-7.md](slice-7.md);
slice 8, the Model Provenance Kit: [slice-8.md](slice-8.md), review:
[slice-8-review.md](slice-8-review.md), owner points:
[slice-8-owner-points.md](slice-8-owner-points.md); slice 9, the
TensorFlow Lite reader: [slice-9.md](slice-9.md); slice 10, the Core ML
reader: [slice-10.md](slice-10.md); a model's format as a fact:
[format-fact.md](format-fact.md)). It was one page
(`model-claims-replay.md`) and a second on relationships until
2026-12-16; at three pages it became this folder.

## Decisions of the owner (2026-12-15)

1. **Replay on `main`, with new pull requests.** A fresh branch from
   `main` (`076ee5f4`); the work is re-applied in slices, each written
   directly in the claim model. The old pull requests stay untouched as
   reference and are closed when the new ones land. Model provenance may
   add to or extend the vocabularies.
2. **A finding of the Model Provenance Kit is Pitloom's own.** Pitloom
   runs the kit, so its findings are `Asserter: sbom-tool`, `Method:
   matched`, `Basis: detected`, with `Tool: cisco-ai-provenance-kit
   <version>` (asserter rule 3: a tool's output belongs to whoever ran
   it). Where the finding goes: ruling R4, below.
3. **A file beside a local model gets a new source kind,
   `companion-file`.** The Hugging Face files of a local model folder
   (`config.json`, `tokenizer.json`, `tokenizer_config.json`, ...). The
   same file fetched from the Hub stays `Kind: repository`.
4. **A recognised format with no reader gets a new reason** (class
   `unable`): Pitloom recognises the format of a model file or
   directory and has no reader for it (Flax, OpenVINO IR,
   `rust_model.ot`, Core ML bundles, SavedModel, Orbax), so the file is
   listed with its digests and no fact is taken from its content. Named
   `reader-absent` that day; renamed and moved to `failed` by R1.

Where `main` already ruled, `main` wins, with no question to the owner
(base-model stubs stay out of the ID registry; `relationship_type`;
Hub ids through `core/hub_*`; a fact that cannot be computed gets no
claim; source paths through `core/source_path.py`).

## Rulings of the owner (2026-12-16), final

Made after an independent design review of the taxonomy. Each was read
against the code before it was applied; "held" says what was found.

- **R1. No reader for a recognised format: reason `no-reader`** (class
  `unable`), on the outcome `failed`, not `refused`. It replaces
  `reader-absent`, which is removed everywhere (constant, registries,
  tests, pages, generated artefacts), and the entry `absent` this branch
  had added to `SHARED_WORDS` (`core/claim/_check.py`) is removed:
  `no-reader` passes the naming check R2 with no exception. Its
  definition says that no install and no option changes the result;
  reason.md states the three contrasts (`tool-missing`,
  `reader-not-run`, `format-unsupported`).
  *Held, with one limit:* `reasons_of_outcome` gives `refused` and
  `failed` one list on `main`, so the check cannot refuse `no-reader`
  on `refused`. No restriction was invented: `failed` is the outcome a
  writer must give, and that is documented (reason.md, the user docs),
  not checked.
- **R2. Weights not counted: reason `weights-undecoded`** (class
  `unable`), on the outcome `partial` and on a `not-measured` claim.
  Refined the same day (R2b, below): `partial` accepted only the
  `limit` reasons and `entry-unsupported`; it is widened by two reasons,
  `weights-undecoded` and the existing `format-unsupported`, recorded
  in basis.md ("Outcome of a source") with its date.
  *Held:* the branch had already widened `partial`, and had also added
  two restrictions `main` does not have (`weights-undecoded` refused on
  `refused` and `failed`; `reader-absent` on `refused` alone). Both are
  removed: `reasons_of_outcome` is `main`'s function with two reasons
  more on `partial`. So the check now takes `weights-undecoded` on
  `failed` and `refused` as it takes every reason of `REASONS`; a
  writer gives it on `partial`.
- **R2b. The split for uncounted weights.** `format-unsupported` (and
  `entry-unsupported`) say: the content is there, its bytes can be read,
  and Pitloom does not know how to interpret it. `weights-undecoded`
  says: the bytes of the weights can be read too, but they are not the
  weights yet; an operation Pitloom does not perform (decompression,
  de-quantisation, a lookup-table expansion) stands between. So a model
  type whose weights Pitloom has no rule to count is `partial` with
  `format-unsupported` and a `Note` naming the part, and
  `weights-undecoded` is narrowed to compressed weights. The three
  cases: [mapping.md](mapping.md#weights-not-counted-three-cases-r2b).
  `format-unsupported` on `failed` keeps its meaning.
  *Held:* `reasons_of_outcome("partial")` now ends `entry-unsupported`,
  `format-unsupported`, `weights-undecoded`; tests hold
  `format-unsupported` on `partial` and still on `failed`.
- **R2c. `entry-unsupported` came from `main`.** The reason was renamed
  from `entry-unusable` in a separate change (#751), merged into this
  branch; the pages here use the new name.
- **R5. Clean names, no history in code.** A replaced word
  (`reader-absent`; `weights-unread`, `weights-not-read`) has no shim
  and no alias, and no comment, docstring, test name or id in a `.py`
  file names it or a rename; no `was` field is filled for it. The
  record of names considered is in the design pages and this log only.
  *Held:* a search of `src`, `tests`, `scripts`, `docs` and `skills`
  for the old spellings prints nothing.
- **R3. `companion-file` is transparent.** It is in
  `TRANSPARENT_KINDS` (`assemble/spdx3/_provenance_minimal.py`): a
  plain `originator`/`declared` claim from a sidecar is dropped at the
  provenance detail `minimal` and kept at `full`, as for `repository`
  and `card`; an `sbom-tool` claim made from a sidecar (a counted
  vocabulary size) is kept at `minimal`. This reverses the branch's
  decision of 2026-12-15 ("The `minimal` detail",
  [slice-2.md](slice-2.md#the-minimal-detail-and-a-companion-file)) and
  closes the
  open point on `card` against `companion-file`: a local card and the
  `config.json` beside it are now treated alike.
  *Held:* at `full` the plain claim is in the `fields/2` Annotation
  only; the comment line holds what `minimal` keeps at every detail
  (`main`'s rule, `docs/metadata-provenance.md`).
- **R4. The kit's finding against the model card.** The card's claim
  stays the value of `base_model`. The kit's scan match goes under its
  own field key, with `Asserter: sbom-tool`, `Method: matched`,
  `Basis: detected`, `Tool: cisco-ai-provenance-kit <version>`; where
  the two differ a conflict record is written in the form `main` writes
  today (`conflict/1`), the card first, by a documented source order.
  No producer is written in this slice. The exact shape, the proposed
  key (`base_model_match`) and what conflict.md must gain:
  [mapping.md](mapping.md#the-kits-finding-and-the-model-card-r4). This
  replaces the earlier reading "a second claim of the field
  `base_model`".

## Corrections from the design review (2026-12-16)

Consequences of `main`'s own rules, applied with the rulings.

| | What | Where it is written |
| --- | --- | --- |
| C1 | `companion-file` has its row in `_READ_COLUMN` (`core/claim/_defaults.py`; it was there, and `tests/core/claim/test_defaults.py` and `test_a_count_made_from_a_companion_file_is_the_tools` hold it: without the row `default_asserter` gives `None`). Its precedence rule is completed: a member file of a directory-format model is part of the model (`artifact-content`, `Source` the directory, `Location` `metadata.json#/...`); a model found in a local project scan has `companion-file` sidecars. `Container` of a sidecar is written only through `core/source_path.source_names()` on the folder: project-relative, else the folder's name alone, omitted where the folder is the root (the helper gives `.`). No code in this slice | source.md, "The kind `companion-file`" |
| C2 | `same-folder-grouping` is for the judgement "these files are one model" only; "the files of the model directory" is a listing and gets no claim | method-model-techniques.md; the registry row of method.md; `core/claim/_techniques.py` |
| C3 | `weight-comparison` and `architecture-comparison` are for the kit's scan mode only; compare mode, relayed values, the reference set, a scan with no match and a kit that could not run each have another form | [mapping.md](mapping.md#the-model-provenance-kit-c3) |
| C4 | eight corrections of the mapping table; `artifact-content` widened by one sentence so a directory may be a `Source` (provisional) | [mapping.md](mapping.md#mapping-of-the-old-stacks-words); source.md, "Kinds" |
| C5 | what `main` ruled and did not build, which no later slice may depend on | [mapping.md](mapping.md#ruled-on-main-not-built) |
| C6 | the scratch `PLAN.md` is stale against these rulings and is not edited | this log is the record |

The local-project-scan case of C1 is this slice's reading, not a
ruling (the reason is in source.md, precedence step 5): open for the
owner, below.

## Slice 2: the vocabulary

The seven words slice 2 registered, the review that changed them, their
checks and the size limits the later slices meet: see
[slice-2.md](slice-2.md).

## Open for the owner

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-77 ([vocabulary
and schema](open-rulings/vocabulary-and-schema.md)).

- A word for a format recognised by a file's name: none is needed
  while no element holds the value (mapping.md, c3); now one does:
  [format-fact.md](format-fact.md).
- Weights kept in a file outside the model file read: a `reference`
  cause with no word, since `weights-undecoded` does not cover it. No
  reader of the plan needs it yet.
- Where a `relation-implied` role and several base models sit
  ([relationships.md](relationships.md)): built in slice 6 on the
  dataset's package, one role per model; its alternatives are in
  [slice-6.md](slice-6.md#ruled-by-the-owner).
- The rows of `format-unsupported` in the user docs: settled, they say
  `partial` too ([open-rulings.md](open-rulings.md)).
- The generated schemas list no vocabulary (step 9, Q19, ruled B and
  built): a copy accepts a word registered after it.
- The TensorFlow Lite reader (slice 9): the weights bound, malformed
  files, `.tflite` as a read suffix;
  [slice-9.md](slice-9.md#awaiting-the-owner).
- The Core ML reader (slice 10): no type of model for a neural network,
  `.mlmodel` as a read suffix, variants,
  bundles still unread; [slice-10.md](slice-10.md#awaiting-the-owner).

Closed on 2026-12-16: the name `reader-absent` and its exception (R1);
a local card dropped at `minimal` beside a kept `config.json` (R3).

Accepted by the owner on 2026-12-16, as the log proposed them:

- a model directory is the outcome's source, kind `artifact-content`
  (mapping d6), and a member file of a directory model is
  `artifact-content` (d1);
- the sidecars of a model found in a local project scan are
  `companion-file` (source.md, precedence step 5);
- a parameter count a sidecar declares beside a measured one is a
  `basis-order` conflict, the measured one first;
- a Core ML model type that holds no weights gets no count claim and no
  outcome for it.

Ruled by the owner on 2026-12-17:

- four words leave `PROVISIONAL` and are final under their names:
  the kind `companion-file`, the reasons `no-reader` and
  `weights-undecoded`, the technique `same-folder-grouping`. Their
  rows are in the user tables; the other three techniques were
  ruled later (`relation-implied` 2026-12-20,
  [slice-6.md](slice-6.md#ruled-by-the-owner); the two comparisons
  2026-12-21, below);
- the field key of the kit's finding is `base_model_match`
  ([mapping.md](mapping.md#the-kits-finding-and-the-model-card-r4));
- a count not made for `weights-undecoded`, or for a part that is
  `format-unsupported`, gets a `not-measured` claim on the count as
  well as the `partial` outcome on the source, as a limit does (wiring
  step 3, OP6);
- the replay writes no claim for how a format was recognised (mapping
  c3). Recording the format as a fact of the model element, with its
  claim, is a change of its own, for every format, in a later pull
  request;
- a base model's card, read for the derived model's datasets, is
  `linked-document`, asserter `other-party` (mapping d7);
- sidecars (slice 4): each sidecar read (`config.json`,
  `tokenizer.json`, `tokenizer_config.json`) is listed as a file of the
  model, with its hash; the tokenizer's class and vocabulary size stay
  as facts; the count of special entries is not written, since the
  listed file holds it;
- the kit (slice 8): in compare mode its claim carries `Agrees` for
  the card's `base_model` claim; the similarity score goes in `Note`;
  no match is the outcome `inconclusive` / `no-match`; a kit that
  cannot run is `failed` with `tool-missing` or `tool-incompatible`;
  the identity of its reference set is written under the key
  `Reference`, looked at again as basis.md foresaw for a match whose
  data ships apart from its tool and has no property in the format.

Ruled by the owner on 2026-12-21:

- model variants (slice 7): the rule, GGUF quantisations unrelated, the
  claim `variant_of` on the variant's package, no comment, as built; a
  variant whose read failed or was refused stays linked; the set of
  network formats in its own module; a stated conversion gets both
  `hasVariant` and `descendantOf`
  ([slice-7.md](slice-7.md#ruled-by-the-owner-2026-12-21));
- the techniques `weight-comparison` and `architecture-comparison` are
  final under these names: out of `PROVISIONAL`, the "(provisional
  name)" mark gone from their registry entries and the claim schemas;
  their rows were already in the user table;
- the check pins two reasons: `no-reader` only under `failed`,
  `weights-undecoded` only under `partial` (`reasons_of_outcome`;
  `refused` takes neither);
- a licence file whose text is matched keeps `originator`, `declared`,
  the same on every command: `loom project` writes its `LICENSE` so;
  `loom model` and `loom enrich` read no licence file beside a local
  model (`tests/assemble/test_model_licence_file_asserter.py`).
