---
Created: 2026-12-15
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: decision log

See also: [mapping.md](mapping.md) (the old stack's words and the Model
Provenance Kit's outputs in the claim model; what `main` ruled and did
not build), [relationships.md](relationships.md) (how `main` states the
provenance of a relationship), [slice-3.md](slice-3.md) (slice 3: formats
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
vocabulary; later slices add to it, each on a page of its own
(slice 3: [slice-3.md](slice-3.md); slice 4: [slice-4.md](slice-4.md); slice 5: [slice-5.md](slice-5.md);
slice 6: [slice-6.md](slice-6.md); slice 7: [slice-7.md](slice-7.md);
slice 8, the Model Provenance Kit: [slice-8.md](slice-8.md), its review
fix round: [slice-8-review.md](slice-8-review.md); slice 9, the TensorFlow
Lite reader: [slice-9.md](slice-9.md)). It was one page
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
   `not-able`): Pitloom recognises the format of a model file or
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
  `not-able`), on the outcome `failed`, not `refused`. It replaces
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
  `not-able`), on the outcome `partial` and on a `not-measured` claim.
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
  `TRANSPARENT_KINDS` (`assemble/spdx3/_provenance_encoders.py`): a
  plain `originator`/`declared` claim from a sidecar is dropped at the
  provenance detail `minimal` and kept at `full`, as for `repository`
  and `card`; an `sbom-tool` claim made from a sidecar (a counted
  vocabulary size) is kept at `minimal`. This reverses the branch's
  decision of 2026-12-15 ("The `minimal` detail", below) and closes the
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

Seven words, registered and documented, with no writer when the slice
landed. Each was put in `PROVISIONAL` (`core/claim/_vocab.py`) and in
`_PINNED_PROVISIONAL` (`tests/core/claim/test_vocab.py`), and the
generated term pages mark such a word `provisional`; four are final
since 2026-12-17 ([below](#open-for-the-owner)), `relation-implied`
since 2026-12-20. For each word the
existing words were read first (definition and uses); none says the
same.

| Word | Vocabulary | Definition | Existing words considered, and why not | Alternative not taken |
| --- | --- | --- | --- | --- |
| `companion-file` | source kind | a file beside the artefact the claim is about, on disk, not part of it, in a folder with no address; `Source` the file, `Container` the folder that holds both, `Location` a pointer into the file; transparent at `minimal` (R3). By precedence: a member of a directory-format model is `artifact-content`; a model card is `card` wherever it is; inside a wheel or sdist `package-file`; in a checkout fetched from a Git or Hub address `repository`; else this | `artifact-content` (the element's own bytes; a sidecar is outside its digest); `package-file` (shipped inside the package; a model file has no inside); `repository` (a hosting repository with an address and a commit; a local folder has neither); `card`; `linked-document` (reached by a link, read as `other-party`) | `repository` with the folder as `Container` (the local and the Hub file would look alike) |
| `weights-undecoded` | reason, class `not-able` | the model file was read and gave claims; the stored bytes of its weights are not the weights yet, and Pitloom does not perform the operation between (decompression, de-quantisation, a lookup-table expansion), so nothing was counted from them (a Core ML ML Program with compressed, `constexpr_*`, weights); on `partial` and on a `not-measured` claim (R2, R2b) | `format-unsupported` (content Pitloom does not interpret: here it is interpreted, and one operation short of the weights); `reader-not-run` (`policy`: an option could read; here none can); `entry-unsupported` (an entry of a list; may not stand on a claim); `over-reader-field-limit` (no limit was reached); `tool-missing`, `tool-incompatible` (no library is at fault); `lfs-pointer` (a Git LFS pointer only) | one word for both uncounted cases (the owner split them, R2b); the names `weights-not-read` and `weights-unread` (below) |
| `no-reader` | reason, class `not-able` | Pitloom recognises the format of a model file or directory and has no reader for it; the file is listed with its digests and no fact is taken from its content; no install and no option changes that; on `failed` (R1) | `tool-missing` (a library, database or program outside Pitloom, absent, which a user can install); `reader-not-run` (`policy`: a reader exists and a gate held it back; an option runs it); `format-unsupported` (a reader exists, ran and could not read the file) | `format-unsupported` widened; the names `reader-absent` (first registered; refused by R2 without an exception) and `reader-missing` (the old stack's word) |
| `relation-implied` | technique, `synthesized` | a value set from the kind of relationship another claim states (a dataset's role taken from the base model's relation) | `format-implied` (its proxy is the format); `code-lookup` (`derived`: one right answer from a code the content holds) | a `derived` lookup (a role taken from a relation can be wrong, so it is no measurement) |
| `same-folder-grouping` | technique, `synthesized` | several model files judged to be one model, because they lie in one folder whose configuration file describes a model; a listing of a model directory's files is no judgement and gets no claim (C2) | `bundled-library`, `library-file-suffix`, `file-name-stem` (each one value about one file) | no technique, the grouping said in a comment only (the old branches' form: not a claim); the name `name-grouping` (below) |
| `weight-comparison` | technique, `matched` | the model, among a reference set, whose weights best match this one's, by a tool's similarity measure; a scan's result only (C3) | `license-text`, `content-type` (the best match of a content in a reference set of texts or types) | one technique for both comparisons (they examine different things, and agreement of weights says more) |
| `architecture-comparison` | technique, `matched` | the model, among a reference set, whose stated configuration best matches this one's, by a tool's similarity measure; a scan's result only (C3) | `installed-requirement-match` (a requirement matched to a package by name) | as above |

### What an earlier review of this slice changed, and why

- **`weights-unread` became `weights-undecoded`, and narrower.** The
  first definition put two causes under one class: weights "in a weight
  file outside the file read" is a `reference` cause, weights "in a form
  the reader does not decode" a `not-able` one. The cases the later
  readers need (slice 10) are both the second, so the first clause is
  dropped everywhere and has no word. And `unread` still carried the
  method-class word `read`, of a file that was read.
- **How it differs from `format-unsupported`**: superseded by R2b. The
  review told the two apart by outcome (`failed` against `partial`) and
  put a tree ensemble under `weights-undecoded`; the owner tells them
  apart by what is missing (a rule to interpret, or an operation to
  perform), and a tree ensemble is `format-unsupported` on `partial`.
- **The two comparison techniques** said "two models compared by a
  tool", which is not what the class `matched` is (method.md: "the
  value names its best match in a reference set"). Reworded to it.
- **`same-folder-grouping`: the name stays.** Read in the old stack
  (`extract/_model_grouping.py`, `_model_variants.py`): files are one
  model only when they lie directly in one folder whose `config.json`
  is a Hugging Face model config and are of different formats. A like
  file name is one more condition for a variant, on top of the folder.
  So the folder decides and `name-grouping` would name the lesser fact.
- **Counts**: method.md said the words were checked against 39
  registered techniques; `main` has 38 (34 and the four stand-ins,
  `len(TECHNIQUES)`).

### What the checks say about them

Held by `tests/assemble/test_provenance_model_words.py`, each word
through a `Claim` to the `fields/2` record (and the comment line, where
`minimal` keeps it) and back, or through a `SourceOutcome` to its line
and back.

- A `matched` technique carries `Tool` (`tool-missing-matched`), has the
  basis `detected` (`tool-basis-by-method`) and is `sbom-tool`'s
  (`asserter-not-tool` for `other-party`): the owner's decision 2 is what
  the existing rules already require, so `ALLOWED_PAIRS` did not change.
- A technique in another class is refused (`technique-wrong-class`).
- `companion-file` has no pairing rule of its own. Its default asserter
  is `originator` for `read` and `parsed` (basis `declared`) and
  `sbom-tool` for a value Pitloom makes (a tokenizer's entries counted:
  `derived`, `element-count`, `measured`), as for every file kind. The
  general rules refuse the rest (`basis-tool-only`, `tool-declared`,
  `asserter-not-tool`).
- **What the code allows per outcome** (`reasons_of_outcome`,
  `outcome_problems`):

  | Reason | `failed` | `refused` | `partial` | `inconclusive` | `used` | a `not-measured` claim |
  | --- | --- | --- | --- | --- | --- | --- |
  | `no-reader` | taken (the outcome a writer gives) | taken (not checked apart from `failed`) | `reason-not-of-outcome` | `reason-not-of-outcome` | `reason-not-allowed` | taken by the general rule; none planned |
  | `weights-undecoded` | taken (not checked apart) | taken (not checked apart) | taken (the outcome a writer gives) | `reason-not-of-outcome` | `reason-not-allowed` | taken; with another basis `reason-not-allowed` |
  | `format-unsupported` | taken (as today) | taken (not checked apart) | taken (new; `Note` names the part) | `reason-not-of-outcome` | `reason-not-allowed` | taken by the general rule |

### The `minimal` detail and a companion file

Reversed by R3. On 2026-12-15 the kind was kept out of
`TRANSPARENT_KINDS` (a sidecar is outside the model's digest and its
folder has no address, so its plain statements were kept at `minimal`).
The owner ruled it transparent: at the default detail a user sees no
entry for a plain statement of a sidecar, as for the same fact read
from a Hub repository, and sees

```text
vocabulary_size: Source: tokenizer.json | Kind: companion-file | Location: #/model/vocab | Container: my-model | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured
```

for a value Pitloom made from one. At `full` the plain statement is in
the Annotation. The test that held "kept at `minimal`" now holds
"dropped", with the Hub file, the model's own header (kept) and the
count (kept) beside it
(`test_minimal_drops_a_plain_statement_of_a_companion_file`). The user
page that lists the transparent kinds
(`docs/metadata-provenance.md`, 30,653 of 30,720 bytes) names the kind
with the first writer, after its split (below); the row of the model
page says it now.

### Names that changed, and why

- **`weights-undecoded`, asked for as `weights-not-read`.** Check R2
  (`vocabulary_problems`: a whole value of one vocabulary may not be a
  word of another's value) refuses that: `read` is a method class.
  `weights-unread` passed and was registered first; a review renamed it.
- **`no-reader`, first registered as `reader-absent`.** R2 refused that
  name (`absent` is a value strength) and it was let through by an
  entry of `SHARED_WORDS` made on purpose. The owner ruled `no-reader`
  (R1), which passes; the entry is gone, and
  `test_every_shared_word_is_needed` fails on a leftover one.
- The four technique names passed the naming rules as asked (kebab-case,
  no basis word, no tool or format name).

### Files and tests

- Words: `core/claim/_vocab.py` (`SourceKind`, the technique names,
  `PROVISIONAL`, `VOCABULARIES`), `_vocab_outcome.py` (the reasons),
  `_techniques.py` (registry entries), `_reasons.py` (class,
  `reasons_of_outcome`), `_defaults.py` (default asserter). Public
  names: `technique_names.py`, `outcome_names.py` and `kind_names.py`.
  The `minimal` filter: `assemble/spdx3/_provenance_encoders.py`.
- **`_vocab.py` was split** (it stood at 499 of 500 lines): the outcome
  of a source, the reasons, the no-claim reasons and the no-conclusion
  reasons moved to `core/claim/_vocab_outcome.py`. A re-export of 47
  names would have cost more lines than it saved, so importers name the
  module that defines a word, and `tests/core/claim/test_vocab.py`
  walks both modules and holds that a name seen in both is one object.
- `core/claim/__init__.py` is at 498 lines: `OUTCOME_USED` and
  `OUTCOME_UNAVAILABLE` are public through `outcome_names.py`, and no
  new name goes into `__init__`.
- No SSSOM row: `mappings/pitloom-provenance.sssom.tsv` maps one source
  kind (`registry`), no technique and no reason, and no external term
  was found that honestly matches a sidecar file or these techniques.
- User docs: `docs/metadata-provenance-model-claims.md`, "Words
  registered, not written yet". The `Reason` table of
  `docs/metadata-provenance.md` gets its rows with the first writer
  (`tests/test_docs_provenance_reasons.py` lists `weights-undecoded`
  and `no-reader` as registered, unwritten and unlisted, and fails
  when a writer appears). `docs/metadata-provenance-source-outcomes.md`
  says `refused` as "Pitloom chose not to read the file" and `failed`
  as "it tried and could not": the second is widened for `no-reader`
  with its first writer (slice 3).
- Generated: `working-docs/design/provenance-taxonomy/generated/`, by
  `python scripts/generate_claim_schemas.py`.
- Design pages split for size on 2026-12-16: basis.md's open points to
  `basis-open-points.md`; method.md's section on the four techniques to
  `method-model-techniques.md`.
- Mutation: each of the seven words removed from each registry that
  holds it (the vocabulary tuple or `Literal`, `PROVISIONAL`, the
  technique registry, `REASON_TO_CLASS`, `reasons_of_outcome`, the
  default asserter, `TRANSPARENT_KINDS`, the `*_names` module) fails at
  least one test.
- Output: none changes. No producer writes `companion-file`, so R3
  changes no SBOM; a sweep of CLI runs over `tests/fixtures/aimodels/`
  against `main` shows no difference.

### Size limits the next slices will meet

The limit is 500 lines or 30,720 bytes (`tests/test_file_size_limits.py`).
Split before adding, along the seam named.

| File | Now | Seam to split along |
| --- | --- | --- |
| `docs/metadata-provenance.md` | 465 lines, 30,653 B of 30,720 | the `Reason` table and its notes to a page of their own (`metadata-provenance-reasons.md`), before the rows of `weights-undecoded` and `no-reader` are added (slice 3); `tests/test_docs_provenance_reasons.py` reads the table by its page |
| `working-docs/design/provenance-taxonomy/basis.md` | 480 lines, 28.4 KB, after its open points moved out | next, "Reason codes" and "Outcome of a source" to `outcome.md`, beside reason.md (23 links name that anchor, and docstrings name the heading) |
| `working-docs/design/provenance-taxonomy/method.md` | 351 lines, 27.9 KB, after the four techniques moved out | next, the `license-name` section to a page of its own; the registry table stays |
| `working-docs/design/provenance-taxonomy/conflict.md` | 464 lines, 30,251 B of 30,720 | before the `source-order` entry of R4 is added: "Sites of rules 9 and 10" to a page of its own |
| `src/pitloom/core/claim/__init__.py` | 498 lines | no further name here: a new public word goes to a `*_names` module |
| `src/pitloom/core/claim/_check.py` | 469 lines | `vocabulary_problems`, `SHARED_WORDS` and `is_kebab_case` (the checks of the vocabularies, not of a claim) to `_check_vocab.py` |
| `src/pitloom/core/claim/_string.py` | 472 lines | the parsing half (`SegmentReader`, `parse_claim_string` and their helpers) from the writing half (`claim_string`, `claim_record`) |
| `src/pitloom/core/claim/_techniques.py` | 441 lines | the registry tuple from the lookups and `Technique` (a new technique is four to six lines) |
| `src/pitloom/assemble/spdx3/_provenance_encoders.py` | 451 lines | the `minimal` filter (`TRANSPARENT_*`, the high-signal rules) from the encoders |
| `src/pitloom/core/claim/_fields.py`, `_conflict_json.py`, `_legacy.py` | 456, 456 and 448 lines | not touched by the plan; listed so a slice that does touch one splits first |

## Open for the owner

- Whether the two techniques `weight-comparison` and
  `architecture-comparison` leave `PROVISIONAL`: no name is ruled. One
  line each to lift. (`companion-file` has had a writer since slice 4;
  `relation-implied` is final, ruled 2026-12-20, below.)
- Whether the check should hold `no-reader` to `failed` and
  `weights-undecoded` to `partial`. `main`'s rule gives `refused` and
  `failed` one list; this slice added no restriction.
- Whether a licence file beside a model keeps `originator` when its
  text is matched: the code's exception covers every kind but
  `linked-document`, so it does today
  (`tests/core/claim/test_defaults.py`, `test_own_licence_text`,
  case `companion`).
- A word for a format recognised by a file's name: none is needed
  while no element holds the value (mapping.md, c3).
- Weights kept in a file outside the model file read: a `reference`
  cause with no word, since `weights-undecoded` does not cover it. No
  reader of the plan needs it yet.
- Where a `relation-implied` role and several base models sit
  ([relationships.md](relationships.md)): built in slice 6 on the
  dataset's package, one role per model; its alternatives are in
  [slice-6.md](slice-6.md#awaiting-the-owner).
- The rows of `format-unsupported` in the user docs
  (`docs/metadata-provenance.md`, at its size limit, and
  `metadata-provenance-source-outcomes.md`) say `failed` only; they
  gain `partial` with the first writer. The model page says it now.
- The published schemas list each vocabulary as an `enum` (step 9, Q19,
  open): an older copy refuses the seven words.
- The TensorFlow Lite reader (slice 9): the weights bound, malformed
  files, `.tflite` as a read suffix;
  [slice-9.md](slice-9.md#awaiting-the-owner).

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
  rows are in the user tables; the other three techniques stay
  provisional (`relation-implied` final since 2026-12-20,
  [slice-6.md](slice-6.md#ruled-by-the-owner));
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
  ([slice-7.md](slice-7.md#ruled-by-the-owner-2026-12-21)).
