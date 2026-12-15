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
[reason.md](../design/provenance-taxonomy/reason.md#provisional-2026-12-15-a-models-weights-that-were-not-read)
(the words added here, each with its reasons).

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

Where `main` already ruled, `main` wins, with no question to the owner
(base-model stubs stay out of the ID registry; `relationship_type`;
Hub ids through `core/hub_*`; a fact that cannot be computed gets no
claim; source paths through `core/source_path.py`).

## Slice 2: the vocabulary

Six words, registered and documented, with no writer yet. Each is in
`PROVISIONAL` (`core/claim/_vocab.py`) and in `_PINNED_PROVISIONAL`
(`tests/core/claim/test_vocab.py`) until the owner rules its name; the
generated term pages mark each `provisional`. For each word the existing
words were read first (definition and uses); none says the same.

| Word | Vocabulary | Definition | Existing words considered, and why not | Alternative not taken |
| --- | --- | --- | --- | --- |
| `companion-file` | source kind | a file that travels beside the artefact the claim is about and is not part of it; `Source` the file, `Container` the folder that holds both, `Location` a pointer into the file | `artifact-content` (the element's own bytes; a sidecar is outside its digest); `package-file` (shipped inside the package; a model file has no inside); `repository` (a hosting repository with an address and a commit; a local folder has neither); `card`; `linked-document` (reached by a link, read as `other-party`) | `repository` with the folder as `Container` (the local and the Hub file would look alike, and a local sidecar would be dropped at `minimal`) |
| `weights-unread` | reason, class `not-able` | a model file was read and the bytes of its weights were not (a weight file outside the file read, or weights stored in a form the reader does not decode), so nothing was counted from them | `format-unsupported` (nearest: says the compressed case only; written for a whole file whose read `failed`; no reason of `partial`); `reader-not-run` (`policy`: an option could read; here none can); `entry-unusable` (an entry of a list; may not stand on a claim); `over-reader-field-limit` (no limit was reached); `tool-missing`, `tool-incompatible` (no library is at fault); `lfs-pointer` (a Git LFS pointer only) | `format-unsupported` widened to `partial` with the case in `Note`; the name `weights-not-read` (refused by check R2, below) |
| `relation-implied` | technique, `synthesized` | a value set from the kind of relationship another claim states (a dataset's role taken from the base model's relation) | `format-implied` (its proxy is the format); `code-lookup` (`derived`: one right answer from a code the content holds) | a `derived` lookup (a role taken from a relation can be wrong, so it is no measurement) |
| `same-folder-grouping` | technique, `synthesized` | several files taken as parts or serialisations of one model, by their names in one folder | `bundled-library`, `library-file-suffix`, `file-name-stem` (each one value about one file) | no technique, the grouping said in a comment only (the old branches' form: not a claim) |
| `weight-comparison` | technique, `matched` | the weights of two models compared by a tool | `license-text`, `content-type` (a content against a reference set of texts or types) | one technique for both comparisons (they examine different things, and agreement of weights says more) |
| `architecture-comparison` | technique, `matched` | the stated structure or configuration of two models compared by a tool | `installed-requirement-match` (a requirement matched to a package by name) | as above |

### What the checks say about them

Held by `tests/assemble/test_provenance_model_words.py`, each word
through a `Claim` to the comment line and the `fields/2` record and back.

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
- `weights-unread` may stand on a source outcome `partial` and on a
  `not-measured` claim, and nowhere else: not on `refused` or `failed`
  (the file was read; `reasons_of_outcome`), not with another basis
  (`reason-not-allowed`).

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

- **`weights-unread`, asked for as `weights-not-read`.** Check R2
  (`vocabulary_problems`: a whole value of one vocabulary may not be a
  word of another's value) refuses it: `read` is a method class. Run:
  the registry with `weights-not-read` gives `value-is-word-of-other` at
  `method-class[0]`. `weights-unread` is the nearest name that passes.
  Not taken: `read` added to `SHARED_WORDS` (that list of exceptions
  waits for a review).
- The four technique names passed the naming rules as asked (kebab-case,
  no basis word, no tool or format name).

### Files and tests

- Words: `core/claim/_vocab.py` (constants, `SourceKind`, `REASONS`,
  `PROVISIONAL`), `_techniques.py` (registry entries), `_reasons.py`
  (class, `reasons_of_outcome`), `_defaults.py` (default asserter).
  Public names: `technique_names.py`, `outcome_names.py` and the new
  `kind_names.py` (the package's `__init__` is at its size limit).
- `_vocab.py` is now at 499 of its 500 lines (a stale paragraph of its
  docstring was dropped to stay within the limit): the next word needs
  the module split first.
- No SSSOM row: `mappings/pitloom-provenance.sssom.tsv` maps one source
  kind (`registry`), no technique and no reason, and no external term
  was found that honestly matches a sidecar file or these techniques.
- User docs: `docs/metadata-provenance-model-claims.md`, "Words
  registered, not written yet". The `Reason` table of
  `docs/metadata-provenance.md` gets its row with the first writer
  (`tests/test_docs_provenance_reasons.py` lists `weights-unread` as
  registered, unwritten and unlisted, and fails when a writer appears).
- Generated: `working-docs/design/provenance-taxonomy/generated/`, by
  `python scripts/generate_claim_schemas.py`.
- Output: none changes. No producer exists; a sweep of 60 CLI runs over
  `tests/fixtures/aimodels/` against `main` shows no difference.

## Provenance of a relationship on `main`

Asked for the later slices (lineage, datasets, variants, kit): how does
`main` state the provenance of a relationship, such as the
`descendantOf` link to a base model or `trainedOn` to a dataset?

**There is no key form for a relationship, and the Relationship element
carries no claim. The claim sits on an element, under an ordinary field
key that names what the relationship says.**

- Base model: the model's package carries `base_model` and
  `base_model_relation` (and the same claims for the parts
  `extra_data.hf.base_model`, `extra_data.hf.base_model_relation`):

  ```python
  shared["hf.base_model"] = card_claim("base_model", pointer, repo)
  shared["hf.base_model_relation"] = tag_claim(
      "base_model_relation", f"#/tags/{tag_data.relation_at}"
  )
  ```

  (`extract/remote/huggingface_field.py`, `_repeated_parts`; the entries
  expected in `tests/extract/remote/test_hub_route_claims.py`:
  `"base_model": _card("#/base_model/0")`). The `descendantOf`
  Relationship itself gets only a comment, `base_model_relation:<relation>`
  (`assemble/spdx3/_ai_base_model.py`, `_add_base_model_lineage`:
  `rel.comment = f"base_model_relation:{rel_relation}"`), no claim.
- Datasets: the model's package carries one claim, field `dataset`, for
  the list; each dataset package carries the claims of its own fields
  (`name`, `download_url`, ...). The `trainedOn` Relationship has
  neither comment nor Annotation (`assemble/spdx3/dataset.py` writes a
  comment only for a role SPDX has no type for).
- Dependencies: ruled 2026-12-09 (wiring step 5, Q1, option A): the
  claim for an edge sits on the dependency package, field
  `dependencies`. Option B, "on the relationship element", was put and
  not chosen.
- The one place `emit_provenance` is called with a Relationship as its
  subject is a licence relationship whose value was normalised
  (`assemble/spdx3/deps_license.py`, `_build_license_relationship`,
  field `license`, still in the old form until step 7). So an entry on a
  Relationship can be written; no claim in the claim form is.

A real serialised example (run on this branch: `loom model m.gguf` on a
GGUF file with `general.name` and one `general.dataset.0` entry). The
model's package comment (the property entries left out here):

```text
Metadata provenance/2: dataset: Source: m.gguf | Kind: artifact-content | Location: general.dataset.0.name, general.dataset.0.repo_url | Asserter: originator | Basis: declared; name: Source: m.gguf | Kind: artifact-content | Location: general.name | Asserter: originator | Basis: declared
```

and in its `fields/2` Annotation:

```json
"dataset":{"asserter":"originator","basis":"declared","kind":"artifact-content","location":["general.dataset.0.name","general.dataset.0.repo_url"],"source":"m.gguf"}
```

The dataset package's comment is `Metadata provenance/2: name: Source:
m.gguf | Kind: artifact-content | Location: general.dataset.0.name |
Asserter: originator | Basis: declared; download_url: ...`; the
`trainedOn` Relationship between the two has no `comment`.

What follows for the later slices:

- A kit finding about a base model is a second claim of the field
  `base_model` on the model's package (`claims_entry(*claims)` holds
  several claims of one field), not an entry on the Relationship.
- A dataset role taken from a base model's relation (`relation-implied`)
  needs a field on an element. A dataset package can be shared by two
  relationships of different types (`core/dataset_merge.py` keeps
  `relationship_types` as a list), so the dataset's own
  `relationship_type` cannot always carry it. Open for slice 6.
- Several base models: the Hub route claims one, by index
  (`#/base_model/0`). Slice 5 needs one claim per base under one field
  (a claims entry) or a field per base; `main` has no example of either
  for a relationship.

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
| Core ML compressed weights | **(c2)** no count; a `partial` outcome, reason `weights-unread` |
| Core ML weightless types | **(c2)** no claim and no outcome: there is nothing to count (absent stays silent) |
| `magic_bytes`, `header_prefix_scan` | `derived` / `format-signature` (existing) |
| `marker_file`, name-and-bytes rules, name-only recognition | **(c3)** no existing technique fits a format told from a file's name; `main` writes no claim for how a format was recognised. Open for slice 3 |
| `coreml_model_type` | `derived` / `code-lookup` (existing) |
| `hub_model_id` (a base stated as a Hub page) | `parsed` / `url-path` (existing) |
| `reader-missing` (no reader for the format) | **(c4)** not `reader-not-run`. Nearest existing: `format-unsupported` (class `not-able`); the outcome word is open for slice 3 |
| `model-unreadable` | outcome `failed`, with the reason `failure_of` gives: `source-malformed`, `format-unsupported`, **(c5)** `file-unreadable`, `tool-missing` or `tool-incompatible` |
| `over-cap` on a read | `over-reader-field-limit` (`partial`, and `not-measured` on a count not summed) / `over-reader-model-limit` (`refused`) (existing) |
| `weight-reader-missing` | outcome `partial`, reason **(c6)** `weights-unread` (new, class `not-able`) |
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
  Pitloom cannot read this version or feature of the format") is the
  nearest existing word. Neither `refused` ("Pitloom chose not to read")
  nor `failed` ("it tried and could not") describes it well: for the
  owner, in slice 3.
- **(c5)** The plan named two reasons for a failed read; `failure_of`
  (`extract/_source_outcomes.py`) gives five.
- **(c6)** The word's name, as above.
- **(c7)** The plan left the form open ("confirmed in slice 4 before
  use"). Settled here by reading: the section above.

## Open for the owner

- The names of the six words (all provisional), `weights-unread` in
  particular, and whether that one word should serve both of its causes.
- Whether a licence file beside a model keeps `originator` when its
  text is matched: the code's exception covers every kind but
  `linked-document`, so it does today
  (`tests/core/claim/test_defaults.py`, `test_own_licence_text`,
  case `companion`).
- (c3) and (c4): a word for a format recognised by a file's name, and
  the outcome and reason of a recognised format with no reader.
- Where a `relation-implied` role and several base models sit (above).
- Whether a count not made for `weights-unread` also gets a
  `not-measured` claim, as a limit does (wiring step 3, OP6), or the
  outcome alone, as the plan has it. The checks allow both.
- The published schemas list each vocabulary as an `enum` (step 9, Q19,
  open): an older copy refuses the six words.
