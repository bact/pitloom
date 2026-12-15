---
Created: 2026-12-15
Last-Modified: 2026-12-15
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: decision log

See also:
[../design/provenance-taxonomy/README.md](../design/provenance-taxonomy/README.md)
(the claim model),
[source.md](../design/provenance-taxonomy/source.md#the-kind-companion-file-provisional-2026-12-15),
[method.md](../design/provenance-taxonomy/method.md#provisional-2026-12-15-four-techniques-of-model-provenance)
and
[reason.md](../design/provenance-taxonomy/reason.md#provisional-2026-12-15-two-reasons-of-model-provenance)
(the words added here, each with its reasons),
[model-claims-replay-relationships.md](model-claims-replay-relationships.md)
(how `main` states the provenance of a relationship).

The model provenance work of pull requests 589 and 618 to 621 (base
models, sidecar files, tokenizer facts, the Model Provenance Kit, TF Lite
and Core ML readers) was written on the old provenance strings
(`Source | Field | Method | Evidence`). `main` has since rebuilt
provenance as typed claims (`src/pitloom/core/claim/`). This log records
how that work is replayed on `main`, slice by slice: each mapping choice
with the alternative not taken, every new vocabulary word, and what a
user of the old branches would see change. It starts with slice 2, the
vocabulary; later slices add to it.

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
   it). A finding about a base model is a second claim beside the card's
   own.
3. **A file beside a local model gets a new source kind,
   `companion-file`.** The Hugging Face files of a local model folder
   (`config.json`, `tokenizer.json`, `tokenizer_config.json`, ...). The
   same file fetched from the Hub stays `Kind: repository`.
4. **A recognised format with no reader gets a new reason,
   `reader-absent`** (class `not-able`): Pitloom recognises the format of
   a model file or directory and has no reader for it (Flax, OpenVINO
   IR, `rust_model.ot`, Core ML bundles, SavedModel, Orbax), so the file
   is listed with its digests and no fact is taken from its content.
   It closes (c4) below.

Where `main` already ruled, `main` wins, with no question to the owner
(base-model stubs stay out of the ID registry; `relationship_type`;
Hub ids through `core/hub_*`; a fact that cannot be computed gets no
claim; source paths through `core/source_path.py`).

## Slice 2: the vocabulary

Seven words, registered and documented, with no writer yet. Each is in
`PROVISIONAL` (`core/claim/_vocab.py`) and in `_PINNED_PROVISIONAL`
(`tests/core/claim/test_vocab.py`) until the owner rules its name; the
generated term pages mark each `provisional`. For each word the existing
words were read first (definition and uses); none says the same. Six
were registered first; a review then renamed and narrowed one, reworded
three and added the seventh (the changes are marked **(r)**).

| Word | Vocabulary | Definition | Existing words considered, and why not | Alternative not taken |
| --- | --- | --- | --- | --- |
| `companion-file` | source kind | a file beside the artefact the claim is about, on disk, not part of it, in a folder with no address; `Source` the file, `Container` the folder that holds both, `Location` a pointer into the file. **(r)** By precedence: a model card is `card` wherever it is; inside a wheel or sdist `package-file`; in a checkout fetched from a Git or Hub address `repository`; else this | `artifact-content` (the element's own bytes; a sidecar is outside its digest); `package-file` (shipped inside the package; a model file has no inside); `repository` (a hosting repository with an address and a commit; a local folder has neither); `card`; `linked-document` (reached by a link, read as `other-party`) | `repository` with the folder as `Container` (the local and the Hub file would look alike, and a local sidecar would be dropped at `minimal`) |
| `weights-undecoded` **(r)** | reason, class `not-able` | the model file was read, and the weights it holds are in a form Pitloom does not decode, so nothing was counted from them (a Core ML model type whose weight layout the reader does not decode; an ML Program with compressed, `constexpr_*`, weights) | `format-unsupported` (the reader cannot read the file at all: `failed`, no fact; here the file was read and facts were taken: `partial`); `reader-not-run` (`policy`: an option could read; here none can); `entry-unusable` (an entry of a list; may not stand on a claim); `over-reader-field-limit` (no limit was reached); `tool-missing`, `tool-incompatible` (no library is at fault); `lfs-pointer` (a Git LFS pointer only) | `format-unsupported` widened to `partial` with the case in `Note`; the names `weights-not-read` and `weights-unread` (below) |
| `reader-absent` **(r)** | reason, class `not-able` | Pitloom recognises the format of a model file or directory and has no reader for it; the file is listed with its digests and no fact is taken from its content | `reader-not-run` (`policy`: a reader exists and a gate held it back; an option runs it); `format-unsupported` (a reader exists, ran and could not read the file: `failed`); `tool-missing` (a library a user can install) | `format-unsupported` on `refused`; the names `no-reader`, `reader-missing` (below) |
| `relation-implied` | technique, `synthesized` | a value set from the kind of relationship another claim states (a dataset's role taken from the base model's relation) | `format-implied` (its proxy is the format); `code-lookup` (`derived`: one right answer from a code the content holds) | a `derived` lookup (a role taken from a relation can be wrong, so it is no measurement) |
| `same-folder-grouping` | technique, `synthesized` | **(r)** several model files taken as serialisations of one model, because they lie in one folder whose configuration file describes a model | `bundled-library`, `library-file-suffix`, `file-name-stem` (each one value about one file) | no technique, the grouping said in a comment only (the old branches' form: not a claim); the name `name-grouping` (below) |
| `weight-comparison` | technique, `matched` | **(r)** the model, among a reference set, whose weights best match this one's, by a tool's similarity measure | `license-text`, `content-type` (the best match of a content in a reference set of texts or types) | one technique for both comparisons (they examine different things, and agreement of weights says more) |
| `architecture-comparison` | technique, `matched` | **(r)** the model, among a reference set, whose stated configuration best matches this one's, by a tool's similarity measure | `installed-requirement-match` (a requirement matched to a package by name) | as above |

### What the review changed, and why

- **`weights-unread` is now `weights-undecoded`, and narrower.** The
  first definition put two causes under one class: weights "in a weight
  file outside the file read" is a `reference` cause, weights "in a form
  the reader does not decode" a `not-able` one. The cases the later
  readers need (slice 10) are both the second, so the first clause is
  dropped everywhere and has no word. And `unread` still carried the
  method-class word `read`, of a file that was read.
- **How it differs from `format-unsupported`**: that one is a reader
  that cannot read the file at all (`failed`; no fact; a GGUF file of
  an unknown version); this one is a file that was read, with facts
  taken, whose weights alone were not counted (`partial`; a Core ML
  `.mlmodel` holding a tree ensemble). No input has both: a file read
  either gave facts or gave none, and no outcome may carry both reasons
  (`test_the_two_reasons_are_not_able_and_no_other_reasons_class`).
- **`reader-absent` and its outcome: `refused`.** The outcome rules
  were read to see whether `refused` is for policy only. It is not:
  basis.md, "Outcome of a source", says "a source Pitloom tried and
  could not read (`failed`) or would not read (`refused`)"; reason.md
  says "The outcome `refused` (Pitloom did not read)"; and `refused`
  is written today with reasons of the class `limit`
  (`over-model-extract-size`, `over-reader-model-limit`) as well as
  `policy`. With no reader nothing was tried, so it is not `failed`,
  and no part was read, so it is not `partial`. `reasons_of_outcome`
  lets `reader-absent` stand on `refused` only. The user docs describe
  `refused` as "Pitloom chose not to read the file"
  (`docs/metadata-provenance-source-outcomes.md`): that sentence is
  widened with the first writer (slice 3), not here.
- **The two comparison techniques** said "two models compared by a
  tool", which is not what the class `matched` is (method.md: "the
  value names its best match in a reference set"). Reworded to it; the
  names pass the rules and stay.
- **`same-folder-grouping`: the definition changed, the name stays.**
  The first definition said "by their names in one folder". Read in
  the old stack (`extract/_model_grouping.py`, `_model_variants.py`):
  files are one model only when they lie directly in one folder whose
  `config.json` is a Hugging Face model config and are of different
  formats ("Nothing else is evidence: files in different directories
  never are"). A like file name (`named_alike`) is one more condition
  for a variant, on top of the folder, and is no condition at all for
  an unread file listed under the primary. So the folder decides and
  `name-grouping` would name the lesser fact.
- **`companion-file` got a precedence rule** (source.md), since the
  same `config.json` is found in four places.
- **Counts**: method.md said the words were checked against 39
  registered techniques; `main` has 38 (34 and the four stand-ins,
  `len(TECHNIQUES)`). Corrected; the commit wrote no other count of a
  registry.

### What the checks say about them

Held by `tests/assemble/test_provenance_model_words.py`, each word
through a `Claim` to the comment line and the `fields/2` record and
back, or through a `SourceOutcome` to its line and back.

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
- `weights-undecoded` may stand on a source outcome `partial` and on a
  `not-measured` claim, and nowhere else: not on `refused` or `failed`
  (the file was read; `reasons_of_outcome`), not with another basis
  (`reason-not-allowed`).
- `reader-absent` may stand on a source outcome `refused`, and on no
  other outcome (`reason-not-of-outcome` on `failed`, `partial`,
  `inconclusive`). The general rule that lets any reason stand on a
  `not-measured` claim was not narrowed for it; no such claim is
  planned.

### The `minimal` detail and a companion file

`companion-file` is **not** in `TRANSPARENT_KINDS`: a plain
`originator`/`declared` statement of a sidecar is kept at `minimal`, in
both forms. `repository` is transparent (the file has an address at a
commit, so a reader can read it again) and `package-file` and
`artifact-content` are kept. A sidecar is not in the model's digest and
its folder has no address; dropping its entries would leave exactly the
facts the hashed file does not hold with no source, beside header facts
that have one. So a user sees, at the default detail:

```text
type_of_model: Source: config.json | Kind: companion-file | Location: #/model_type | Container: my-model | Asserter: originator | Basis: declared
```

and nothing for the same fact read from a Hub repository, as today.
Reasons and the neighbours' treatment: source.md, linked above.

### Names that changed, and why

- **`weights-undecoded`, asked for as `weights-not-read`.** Check R2
  (`vocabulary_problems`: a whole value of one vocabulary may not be a
  word of another's value) refuses that: `read` is a method class. Run:
  the registry with `weights-not-read` gives `value-is-word-of-other` at
  `method-class[0]`. `weights-unread` passed and was registered first;
  the review renamed it (above).
- **`reader-absent` is refused by R2 as well, and is let through.**
  `absent` is a value strength: the registry with `reader-absent` gives
  `value-is-word-of-other` at `value-strength[0]`. The name is the
  owner's, so it is kept and `absent` is added to `SHARED_WORDS`
  (`core/claim/_check.py`), with its reason: a value strength is
  internal and never written, so no reader of an SBOM meets `absent` as
  a value. This is the first entry of that list made on purpose (the
  others were found). Names that pass with no exception: `no-reader`,
  `reader-missing` (the old stack's word, close to `tool-missing`,
  which a user can fix by an install). For the owner, below.
- The four technique names passed the naming rules as asked (kebab-case,
  no basis word, no tool or format name).

### Files and tests

- Words: `core/claim/_vocab.py` (`SourceKind`, the technique names,
  `PROVISIONAL`, `VOCABULARIES`), `_vocab_outcome.py` (the reasons),
  `_techniques.py` (registry entries), `_reasons.py` (class,
  `reasons_of_outcome`), `_defaults.py` (default asserter), `_check.py`
  (`SHARED_WORDS`). Public names: `technique_names.py`,
  `outcome_names.py` and `kind_names.py`.
- **`_vocab.py` was split** (it stood at 499 of 500 lines): the outcome
  of a source, the reasons, the no-claim reasons and the no-conclusion
  reasons moved to `core/claim/_vocab_outcome.py` (what happened at a
  source, and why). `_vocab.py` is 375 lines, `_vocab_outcome.py` 179.
  A re-export of 47 names would have cost more lines than it saved
  (ruff writes one `import ... as` statement per name), so importers
  name the module that defines a word: `_vocab.py` imports only the 12
  names `PROVISIONAL` and `VOCABULARIES` need, and
  `tests/core/claim/test_vocab.py` walks both modules and holds that a
  name seen in both is one object.
- `core/claim/__init__.py` went to 502 lines by the second import
  block; `OUTCOME_USED` and `OUTCOME_UNAVAILABLE`, which no module
  outside the package imports, are now public through
  `outcome_names.py` (498 lines).
- No SSSOM row: `mappings/pitloom-provenance.sssom.tsv` maps one source
  kind (`registry`), no technique and no reason, and no external term
  was found that honestly matches a sidecar file or these techniques.
- User docs: `docs/metadata-provenance-model-claims.md`, "Words
  registered, not written yet". The `Reason` table of
  `docs/metadata-provenance.md` gets its rows with the first writer
  (`tests/test_docs_provenance_reasons.py` lists `weights-undecoded`
  and `reader-absent` as registered, unwritten and unlisted, and fails
  when a writer appears).
- Generated: `working-docs/design/provenance-taxonomy/generated/`, by
  `python scripts/generate_claim_schemas.py`.
- Mutation: each of the seven words removed from each registry that
  holds it (the vocabulary tuple or `Literal`, `PROVISIONAL`, the
  technique registry, `REASON_TO_CLASS`, `reasons_of_outcome`, the
  default asserter, the `*_names` module) fails at least one test.
- Output: none changes. No producer exists; a sweep of CLI runs over
  `tests/fixtures/aimodels/` against `main` shows no difference.

### Size limits the next slices will meet

The limit is 500 lines or 30,720 bytes (`tests/test_file_size_limits.py`).
Measured at the end of this slice; split before adding, along the seam
named.

| File | Now | Seam to split along |
| --- | --- | --- |
| `docs/metadata-provenance.md` | 465 lines, 30,653 B of 30,720 | the `Reason` table and its notes to a page of their own (`metadata-provenance-reasons.md`), before the rows of `weights-undecoded` and `reader-absent` are added (slice 3); `tests/test_docs_provenance_reasons.py` reads the table by its page |
| `working-docs/design/provenance-taxonomy/basis.md` | 500 lines, 29,758 B | "Reason codes" and "Outcome of a source" to `outcome.md`, beside reason.md (the next outcome ruling goes there) |
| `working-docs/design/provenance-taxonomy/method.md` | 370 lines, 29,783 B | the dated sections on single techniques ("Provisional (2026-12-15)", the `license-name` section) to `method-techniques.md`; the registry table stays |
| `src/pitloom/core/claim/__init__.py` | 498 lines | no further name here: a new public word goes to a `*_names` module (`kind_names`, `outcome_names`, `technique_names`), as this slice did |
| `src/pitloom/core/claim/_check.py` | 472 lines | `vocabulary_problems`, `SHARED_WORDS` and `is_kebab_case` (the checks of the vocabularies, not of a claim) to `_check_vocab.py` |
| `src/pitloom/core/claim/_string.py` | 472 lines | the parsing half (`SegmentReader`, `parse_claim_string` and their helpers) from the writing half (`claim_string`, `claim_record`) |
| `src/pitloom/core/claim/_techniques.py` | 439 lines | the registry tuple from the lookups and `Technique` (a new technique is four to six lines) |
| `src/pitloom/core/claim/_fields.py`, `_conflict_json.py`, `_legacy.py` | 456, 456 and 448 lines | not touched by the plan; listed so a slice that does touch one splits first |
| this log | about 27 KB after its section on relationships moved to a page of its own | one page per slice (`model-claims-replay/`, a folder at three files), the mapping table and the open points staying here |
| `src/pitloom/core/claim/_vocab.py` | 375 lines (`_vocab_outcome.py` 179) | next, the conflict vocabularies (candidate status, grade, selection rule, conclusion rule) to `_vocab_conflict.py` |

## Provenance of a relationship on `main`

There is no key form for a relationship, and the Relationship element
carries no claim: the claim sits on an element, under an ordinary field
key that names what the relationship says (`base_model`, `dataset`,
`dependencies`). The reading, a serialised example and what follows for
slices 5 and 6: see
[model-claims-replay-relationships.md](model-claims-replay-relationships.md).

## Mapping of the old stack's words

The table of the replay plan, corrected where a reading of `main` showed
it wrong. A corrected or added cell is marked **(c)** and explained
below the table.

| Stack today | Claim model |
| --- | --- |
| `Field:` / `File:` / `Evidence:` | `Location` (JSON Pointer or the format's field path) / `Container` / `Basis` |
| sidecar fact (`config.json`, `tokenizer_config.json`) | `Kind: companion-file` (new), `Container` the model folder, `originator` / `declared` |
| the same file fetched from the Hub | `main`'s `file_claim` (`Kind: repository`), unchanged |
| tokenizer `entry_count`, `special_entry_count` | `derived` / `element-count` (existing), `sbom-tool` / `measured` |
| GGUF `array_length` | **(c1)** counted to the array's end: `derived` / `element-count`, `measured`; a length the header states, the array not read to its end: `originator`, `Technique: stated-length`, `declared` (`array_length_claim(declared=)`) |
| TF Lite and Core ML parameter counts | `derived` / `tensor-element-sum`, `measured`, as GGUF does from `tensor_infos` (shapes the file states); `Location` names the tables summed |
| Core ML compressed weights, and a Core ML model type whose weights the reader does not decode | **(c2)** no count; a `partial` outcome, reason `weights-undecoded` |
| Core ML weightless types | **(c2)** no claim and no outcome: there is nothing to count (absent stays silent) |
| `magic_bytes`, `header_prefix_scan` | `derived` / `format-signature` (existing) |
| `marker_file`, name-and-bytes rules, name-only recognition | **(c3)** no existing technique fits a format told from a file's name; `main` writes no claim for how a format was recognised. Open for slice 3 |
| `coreml_model_type` | `derived` / `code-lookup` (existing) |
| `hub_model_id` (a base stated as a Hub page) | `parsed` / `url-path` (existing) |
| `reader-missing` (no reader for the format) | **(c4)** outcome `refused`, reason `reader-absent` (new, class `not-able`; owner, 2026-12-15); not `reader-not-run` |
| `model-unreadable` | outcome `failed`, with the reason `failure_of` gives: `source-malformed`, `format-unsupported`, **(c5)** `file-unreadable`, `tool-missing` or `tool-incompatible` |
| `over-cap` on a read | `over-reader-field-limit` (`partial`, and `not-measured` on a count not summed) / `over-reader-model-limit` (`refused`) (existing) |
| `weight-reader-missing` | outcome `partial`, reason **(c6)** `weights-undecoded` (new, class `not-able`) |
| base model from a card or GGUF header | `main`'s `card_claim` / `model_claim`, one claim per base (`Location` by index) |
| dataset role from a base model's relation | `synthesized` / `relation-implied` (new), `inferred` |
| kit finding | `sbom-tool`, `matched`, `detected`, `Tool`, techniques `weight-comparison` and `architecture-comparison` (new); `Kind: artifact-content` with the model as `Source`; the kit report's digest in `Note` |
| kit run on an untested version | `Note` on the claim, beside the existing WARNING |
| variants (`hasVariant`), "files of the model" | `synthesized`, `inferred`, technique `same-folder-grouping` (new) |
| relationship comments (`base_model_relation:`, `dataset_role:`, kit scores) | **(c7)** a claim on an element under a field key (`base_model`, `base_model_relation`, `dataset`), not on the Relationship; the free-text comment kept only where `main` keeps one (`base_model_relation:<relation>`) |

What was corrected, and why:

- **(c1)** The plan put every GGUF array length under `element-count`.
  `main` has two cases (`extract/ai_model/_content_claims.py`,
  `array_length_claim`): a count Pitloom made by reaching the array's
  end, and a length the header states (`stated-length`, class `read`,
  the originator's, `declared`). The second is no measurement.
- **(c2)** The plan had one row for compressed weights and weightless
  types, "a `partial` outcome with a reason where weights exist but are
  not counted". Split: a type that stores no weights has nothing unread,
  so by `main`'s rule (absent source data is silent; wiring step 3: a
  fact that cannot be computed gets no claim) it gets nothing.
- **(c3)** The plan gave `file-name-stem` or `file-extension` for a
  format recognised by name. `file-name-stem` is "a name made from the
  file name" and is written only for a model's or a bundled library's
  name (`core/model_name_entry.py`, `assemble/spdx3/deps_phantom.py`);
  `file-extension` is "content type looked up from the file name's
  extension", which a marker file or a whole file name is not. And
  `main` records no claim for how a model format was recognised: a
  format-only stub has a source outcome and its name claim; only the
  PyTorch reader writes `format-signature`, for a raw pickle. Slice 3
  either writes no recognition claim, as `main` does, or asks for a
  word.
- **(c4)** The plan gave `refused` with `reader-not-run`. That reason is
  class `policy` (reason.md: "Pitloom's safety policy did not allow the
  read; an option could"), is written only behind a gate
  (`extract/scanner.py`, `read_model_candidate`: `candidate.gate`), and
  the user docs pair it with the run-record setting `model_reader`
  (`safe-only`). A format Pitloom has no reader for is read by no
  option; saying `reader-not-run` would send a user to a setting that
  changes nothing. `format-unsupported` ("the content may be sound;
  Pitloom cannot read this version or feature of the format") was the
  nearest existing word, and is a reader that ran. Ruled by the owner
  (decision 4): the new reason `reader-absent`, on the outcome
  `refused` (why that outcome: "What the review changed", above).
- **(c5)** The plan named two reasons for a failed read; `failure_of`
  (`extract/_source_outcomes.py`) gives five.
- **(c6)** The word's name and its narrowed meaning, as above. A model
  whose weights are in a file outside the file read is not in this row
  and has no word.
- **(c7)** The plan left the form open ("confirmed in slice 4 before
  use"). Settled here by reading:
  [model-claims-replay-relationships.md](model-claims-replay-relationships.md).

## Open for the owner

- The names of the seven words (all provisional).
- `reader-absent` is refused by the naming check R2 (`absent` is a
  value strength) and is let through by a new entry of `SHARED_WORDS`:
  keep the name with the exception, or take `no-reader` or
  `reader-missing`, which pass without one.
- **A local model card is dropped at `minimal`, a local `config.json`
  is kept.** By the precedence rule a `README.md` is `card` wherever it
  is, and `card` is in `TRANSPARENT_KINDS` (ruled for a card with an
  address). So in one local folder the card's plain statements go and
  the sidecars' stay. Measured by the reviewer on the old stack: for
  the `hf-folder` fixture plus a Safetensors file it wrote 19 sidecar
  entries of 23 and kept all 19 at `minimal`; against `main` this adds
  about 12 to 15 declared entries (about 4 KB) per such folder. To
  rule: keep it so; or keep a local card too (a kind or a rule for a
  card with no address); or make `companion-file` transparent.
- Whether a licence file beside a model keeps `originator` when its
  text is matched: the code's exception covers every kind but
  `linked-document`, so it does today
  (`tests/core/claim/test_defaults.py`, `test_own_licence_text`,
  case `companion`).
- (c3): a word for a format recognised by a file's name.
- Weights kept in a file outside the model file read: a `reference`
  cause with no word, since `weights-undecoded` no longer covers it. No
  reader of the plan needs it yet.
- Where a `relation-implied` role and several base models sit
  ([model-claims-replay-relationships.md](model-claims-replay-relationships.md)).
- Whether a count not made for `weights-undecoded` also gets a
  `not-measured` claim, as a limit does (wiring step 3, OP6), or the
  outcome alone, as the plan has it. The checks allow both.
- The published schemas list each vocabulary as an `enum` (step 9, Q19,
  open): an older copy refuses the seven words.
