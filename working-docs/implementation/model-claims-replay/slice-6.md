---
Created: 2026-12-18
Last-Modified: 2026-12-19
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 6: the role of a card's datasets

See also: [README.md](README.md) (the decision log this page is part of),
[relationships.md](relationships.md) (where the claim of a relationship
sits; its "Open for slice 6" note is answered here),
[mapping.md](mapping.md) (the rows "dataset role from a base model's
relation" and "a base model's card"), [slice-5.md](slice-5.md) (several
base models, one relation),
[method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md)
(`relation-implied`) and the user pages `docs/ai-model-formats-fields.md`
and `docs/metadata-provenance-model-claims.md`.

Slice 6 brings to `main`'s claim model what old pull request 589 recorded
of the datasets a model card names beyond what `main` ships: the role a
dataset plays for a fine-tune, implied by the model's relation to its base
models. `main` already ships a card's datasets on both routes (#650, #653:
`core/hub_dataset_id.py`, each once by `dataset_key`, a page and its id one
dataset; #712: `relationship_type`, and `finetunedOn` written as `other`
with a comment). Written anew; the old branch (`model-provenance-kit`) was
read only. No vocabulary word added; the first writer of
`relation-implied`, which stays provisional.

## What was built

| Part | Where |
| --- | --- |
| the relation's kinds (moved from the Hub reader), the field key `base_model_relation`, a card's `base_model_relation` read | `core/base_models.py` |
| the role a relation implies, its claim, applied to a card's datasets | `core/dataset_roles.py` (new) |
| `--enrich` reads a local card's `base_model_relation`: the model's relation, its claim, one enrichment field | `enrich/_readme_base_models.py`, `enrich/readme.py` |
| a local card's new datasets take the implied role | `enrich/readme.py` |
| a Hub card's datasets take it | `extract/remote/huggingface.py` |
| the format gap of `finetunedOn` | FG-35, `working-docs/design/sbom-format-gaps-ai-models.md` |

The output of a fine-tune whose card lists a dataset (`loom model
model.safetensors --enrich`, the card `base_model: org/base`,
`base_model_relation: finetune`, `datasets: [org/ds1]`):

```text
REL model other org/ds1: Intended relationship role 'finetunedOn' is not available in SPDX 3.0.1; upgrade to SPDX 3.1 for native support.
REL model descendantOf org/base: base_model_relation:finetune
org/ds1: Metadata provenance/2: relationship_type: Source: README.md | Kind: card | Location: #/base_model_relation | Asserter: sbom-tool | Method: synthesized | Technique: relation-implied | Basis: inferred
```

On the Hub route the claim cites the tag: `Source: Hugging Face Hub API |
Kind: registry | Location: #/tags/<i> | Asserter: sbom-tool | Method:
synthesized | Technique: relation-implied | Basis: inferred`.

## Mapping

| Old stack | Claim model |
| --- | --- |
| `role: Source: README.md \| Field: base_model_relation \| Method: dataset_role_from_base_model_relation` on the dataset | `relationship_type`, on the dataset's package: the relation's own source (`Kind: card`, `#/base_model_relation`; or `Kind: registry`, `#/tags/<i>`), `sbom-tool`, `synthesized`, `relation-implied`, `inferred` |
| `trainedOn` with `comment` `dataset_role:finetunedOn` | `other` with `main`'s comment (#712) |
| the card's `base_model_relation`, read with the card's `base_model` | `base_model_relation`: `originator`, `declared`, `Kind: card`, `#/base_model_relation`; an enrichment field of that name |
| a dataset a card names | unchanged from `main`: a Hub card's in the claim form, `originator`/`declared`; a local card's in the older form (`yaml_frontmatter`), as `main` writes it |
| `base_model_datasets:<id>` (datasets of a base model's own Hub card) | not built (decision 5) |

## Decisions

Each with the alternative not taken.

1. **Where the claim sits: the dataset's package, field
   `relationship_type`.** The field is `main`'s name for the role (#712)
   and the claim of an edge sits on its object end, as a dependency's
   does (wiring step 5, option A). Within one model a dataset is one
   package (`dataset_merge`), so the claim is that model's. *Not taken*: a
   claim on the model's package (`dataset_relationship_type`), which
   cannot say which of a model's datasets it covers when the file names
   some and the card others.
2. **The card's statement and the implied role: no conflict.** A card's
   `datasets` states training data (`trainedOn`), and states no role of
   its own; `finetune` narrows it, it does not contradict it. So the
   implied role replaces `trainedOn` and no `conflict/1` record is
   written. A dataset the model file names keeps its own role: the card
   fills it in place, as on `main`, and does not retype it (a second
   source adds, never retypes). *Not taken*: keep `trainedOn` and write
   `finetunedOn` only as a claim's `Note`; or a `conflict/1` with the
   card's `trainedOn` kept.
3. **Which relation implies which role.** Only `finetune`, as in the old
   stack: `finetunedOn`. `quantized`, `merge` and `adapter` leave
   `trainedOn` with no claim. *Not taken*: `adapter` as `finetunedOn`
   too (an adapter is trained on its data; its card's datasets are
   usually that data), `quantized` as `pretrainedOn` (a quantised copy's
   card usually repeats the base's datasets).
4. **Several base models.** The relation is the model's, one for every
   base (slice 5, decision 5), so one role is implied for all of the
   card's datasets, with one claim citing the one relation, whatever the
   number of bases. No base model (absent, or a card's `base_model: []`)
   implies nothing, though the card states a relation. *Not taken*: a
   role per base (waits on a relation per base, slice 5's item 3). Since
   #761's R8 a Hub model's edges carry a relation per tag; the role
   still follows `AiModelMetadata.base_model_relation`, the first
   relation tag's (as before the merge), and a local card's relation is
   of every base model.
5. **Datasets of a base model's own card: not read.** The old stack
   fetched each base model's Hub card with `--enrich` online and drew
   `trainedOn` from the base's package to its datasets. On `main`
   `--enrich` reads local cards only (its help: "Run local
   README/model-card enrichment"), and the one networked enrichment, the
   kit, has its own flag; the replay adds no network fetch without an
   explicit flag. So nothing is fetched and no flag was added: the
   owner names it. When it is built, the read is `linked-document`,
   `other-party` (mapping d7, ruled 2026-12-17). *Not taken*: a fetch on
   `--enrich` when not `--offline` (the old stack's: a network read the
   user did not ask for).
6. **A local card's relation is read** (the old stack did; `main` read
   only a Hub tag). Gap-filling: only when it is one of the four kinds
   the Hub defines (as written, white space stripped; another value,
   another case or a list is no relation, silently: absent source data),
   the SBOM draws a base model for it after the card's are added
   (decision 9), and the model states no relation (a relation it holds stands, silently: only a
   library caller can hold one). *Not taken*: an `INFO:` for a held
   relation the card contradicts (no source but a library caller reaches
   it).
7. **Duplicates and spelling** are `main`'s: each dataset once by
   `dataset_key`, a Hub page and its id one dataset, a non-string or
   blank entry dropped, `datasets: []` none. Covered by main; the role
   is applied after.
8. **The role's claim without a relation claim.** A model whose relation
   has no claim that reads whole (a library caller's) still gets the role,
   with no claim on the dataset. *Not taken*: no role without a claim (a
   value would then depend on whether its source was recorded).
9. **"A base model is named" is the assembler's rule** (review fix): a
   relation is read, and a role implied, only when the SBOM draws a
   `descendantOf` for it, by the fold the assembler draws with
   (`draws_a_base_model` in `core/base_models.py`, over
   `model_bases`, #761's one rule of every route): a blank base or one
   naming the model itself (any letter case, its Hub URL) draws none, so
   implies none. The fragment's `WARNING:` (decision 12) asks the same
   helper with `before=held_bases`: a base the base document drew. *Not taken*: `model.base_models` non-empty (a role with no edge
   to the base it is relative to).
10. **Tag-only datasets are retyped** (review fix). On the Hub route a
    card with no `datasets` list falls back to its `dataset:<id>` tags,
    which the Hub derives from that list: they state the same training
    data, so the relation narrows them alike. *Not taken*: `trainedOn`
    for tags (one card's datasets typed by which field the Hub returned).
11. **A dataset the model file names keeps its role**, now said: one
    `INFO:` per dataset, `model-field-conflict/card-dataset-role`, when
    the implied role differs (review fix). Only from a local card: a Hub
    card's datasets are the model's first datasets on that route.
12. **The fragment route's relation limit is warned** (review fix): a
    `loom enrich` fragment cannot write a comment on the base document's
    `descendantOf` (a base model the model file names), so it says so
    once, `WARNING: [field-not-recordable/fragment-relation]`, beside
    slice 5's `field-not-recordable/fragment`. A base model only the card
    names is drawn in the fragment, with the relation. *Not taken*: a new
    relationship in the fragment duplicating the base's edge (a merge
    would hold two `descendantOf` for one base).

## The parity sweep

Inputs (`make.py`, one local folder each, a 16-byte Safetensors file and a
`README.md`): cards naming 0, 1 and 2 datasets with no base model; one
base with no relation; `finetune`, `quantized`, `adapter`; `merge` and
`finetune` with two bases; a relation with no base, with `base_model: []`;
an unknown relation word; duplicates (`org/ds1`, `ORG/DS1`, its page URL, a
number, a blank); a dataset URL with credentials; `datasets: []`. Each run:
`loom model <dir>/model.safetensors -o <out> --creation-datetime
2026-01-01T00:00:00Z --enrich`, with and without `--offline`, old tip
against this branch. Also `loom model` + `loom enrich` + `loom merge` on the
`finetune` card: the same elements, relationships and provenance as `loom
model --enrich`.

| Input | Difference (old -> new) |
| --- | --- |
| `finetune`, one or two bases | edge `trainedOn` + `dataset_role:finetunedOn` -> `other` + `main`'s comment; dataset claim key `role` -> `relationship_type` in the claim form; new enrichment field `base_model_relation` |
| `quantized`, `adapter`, `merge` | same edges and roles (`trainedOn`); new enrichment field `base_model_relation`; the `descendantOf` comment the same |
| no base, `base_model: []`, an unknown word, 0-2 datasets with no relation, `datasets: []` | same edges and roles (slice 5's `base_models=[]` field aside) |
| duplicates | old: two packages, `org/ds1` and its page URL; new: one, located at the page (`main`'s #650/#653); each `finetunedOn` |
| a dataset URL with credentials | the same package and credential warnings (the field index moves by one: the relation's enrichment field comes first); the Hub page entry is one dataset located at its page (`main`) |
| online, any base model | old asked the Hub for each base model's card (`WARNING: [input-not-found/hub] ... datasets of the base model not recorded` for an unknown one); new makes no request |
| all | model-level provenance of slices 2 to 5 (claims; `base_models` -> `base_model`), not of this slice |

Not swept: the Hub route (network); held by
`tests/core/test_dataset_roles.py` with the Hub calls patched.

## What differs from the old stack

- A fine-tune's datasets are `other`, not `trainedOn` (`main`'s mapping;
  FG-35, and Awaiting item 1).
- No datasets of a base model's own card, and no network read for them.
- The relation of a local card is an enrichment field of its own.

## Checks

- Review fix round: `tests/core/test_dataset_roles.py` adds a self-named
  base (local and unit), a base as the model's Hub URL, a blank base, a
  drawn base beside those, and the held dataset's `INFO:` for each held
  role and a relation implying none; `tests/assemble/test_enrich_base_relation.py`
  (new) runs `loom model --enrich` and `loom enrich` on a GGUF file
  naming its base, a card naming it too, only the card naming it, each
  naming another, and a self-named base, plus `enrich_model()`'s wording.
  Reruns: full suite (`-n 4`) 39,713 passed, the same 78 known
  failures; 100% branch coverage of the seven changed modules; 13 new
  mutants (each condition of the shared rule, the two call sites, the
  fragment warning's three conditions, the `INFO:`'s three, the table),
  all killed; linters and generator checks as before; manual checks 138
  pass, 2 skipped.
- Tests: `tests/core/test_dataset_roles.py` (new: each relation, no
  relation, no base, `base_model: []`, two bases, a relation with or
  without its claim, a local card's unknown word, a list, `datasets: []`
  and absent, duplicates and a non-string entry, a held relation, a held
  dataset; the Hub route for `finetune`, two bases, `quantized`, a tag
  with no card base, no tag; the SBOM's `other` edge, its comment and the
  claim at the default detail), `tests/core/test_base_models.py` (the
  relation's words), and the expected entries of
  `tests/extract/remote/test_hub_route_claims.py` (its model is a
  fine-tune) and `tests/assemble/test_enrich_readme.py` (the cap
  warning's field list).
- Branch coverage of the changed modules: 100% for `core/dataset_roles.py`,
  `core/base_models.py`, `enrich/_readme_base_models.py`,
  `extract/remote/huggingface.py`, `huggingface_field.py`;
  `enrich/readme.py` 99%, one partial branch in `find_card_file` that is
  partial on the base tree too.
- Mutants tried by hand (17), each a rule of this slice: the relation table,
  the base-model guard, the claim's source, basis and presence, the role
  set, each call site (local, Hub), each condition of reading a local
  relation, its claim and its field, the word list and its stripping. 16
  killed (one after a test of a caller's plain claim-form text was added);
  one equivalent: `held[0]` against `held[-1]` (a relation has one claim).
- Full suite (`-n 4`): 39,687 passed; the 78 failures are the known
  `tests/scripts/action` (no `rm`) and the live network sweep.
- Linters: ruff, flake8, pylint (with `tests/*/`), mypy, pyright, pyrefly
  (0 errors), bandit; the three generator checks;
  `scripts/manual_cli_checks -j 4` for `M/model/*` and `M/enrich/*`: 138
  pass, 2 skipped (network).

## Awaiting the owner

1. **`finetunedOn` as `other`** (`main`'s mapping, kept). A check that
   follows `trainedOn`/`testedOn` (G7's) no longer counts a fine-tune's
   card datasets, which it counted before this slice. Alternative: map
   `finetunedOn` (and `pretrainedOn`) to `trainedOn` with the comment, the
   nearest true type (the old stack's form).
2. Decision 5: read a base model's own card for its datasets? Alternative:
   an explicit flag (its name, a `[tool.pitloom]` key or none), the read
   `linked-document`/`other-party`, edges from the base's package.
3. Decision 3: `adapter` as `finetunedOn`; `quantized` as `pretrainedOn`?
4. Decision 1: the claim on the model's package instead?
5. Decision 2: keep `trainedOn` and put the role in a `Note`, or a
   `conflict/1`?
6. Whether `relation-implied` leaves `PROVISIONAL` now it has a writer.
7. Decision 10: retype a Hub card's `dataset:<id>` tags (done) or keep
   them `trainedOn`?
8. Decision 12: is the fragment route's `WARNING:` enough, or should the
   merge carry a relation onto the base's `descendantOf` (a fragment
   field naming the edge to amend, which the merge does not have)?
9. Decision 4 after #761's R8: with Hub relation tags per base (say
   `finetune` of one base, `quantized` of another), should the role follow
   the relation of a drawn base rather than the first tag's?

## Merge with #761's rework

Merged after #761 moved the base-model identity into `pitloom.core`
(`core/base_model_key.py`, `core/base_model_display.py`, a two-pass fold):

- `drawn_base_keys` and `draws_a_base_model` of the deleted
  `extract/remote/base_model_key.py` became one helper,
  `core.base_models.draws_a_base_model(model, before=None)`, over
  `model_bases`; its three callers (the role, the local relation, the
  fragment's `WARNING:`) ask it, and the deferred import is gone.
- The fragment's `WARNING:` finds the base document's bases by
  `EnrichmentResult.held_bases` (#761) instead of the texts not added.
- The fragment messages moved to `messages/_model_field_fragment.py`
  (file-size ratchet), sharing #761's line builder.

## Known minor points

- A relation a local card adds is not on an edge the base SBOM already
  holds when the run is `loom enrich` and the model file names the base:
  a fragment adds no comment to an element it does not draw. Said, not
  silent (decision 12).
- The `INFO:` of a held dataset does not name the implied role (no message
  field types a relationship role; `value` is a file's value): the line
  names the kept one, and only `finetune` implies a role.
- A local card's dataset names keep the older provenance form
  (`yaml_frontmatter`), beside the claim of their role.
- `model-field-conflict/card-dataset-role` always says "the model file
  states"; on the Hub route the earlier source may be the Hub's own
  list, and a library caller's `DatasetReference` is no model file.
