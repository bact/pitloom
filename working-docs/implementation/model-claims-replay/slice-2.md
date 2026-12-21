---
Created: 2026-12-19
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 2: the vocabulary

See also: [README.md](README.md) (the decision log this page is part of,
the owner's rulings and what is open) and
[method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md)
(the techniques registered here).

Seven words, registered and documented, with no writer when the slice
landed. Each was put in `PROVISIONAL` (`core/claim/_vocab.py`) and in
`_PINNED_PROVISIONAL` (`tests/core/claim/test_vocab.py`), and the
generated term pages mark such a word `provisional`; four are final
since 2026-12-17 ([README.md](README.md#open-for-the-owner)), `relation-implied`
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

## What an earlier review of this slice changed, and why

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

## What the checks say about them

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

## The `minimal` detail and a companion file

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

## Names that changed, and why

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

## Files and tests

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

## Size limits the next slices will meet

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
