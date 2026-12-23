---
Created: 2026-12-18
Last-Modified: 2026-12-21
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

Since the merge into the derivation mapping
([derivation-mapping.md](derivation-mapping.md)): `drawn_base_relations`
and `draws_a_base_model` are gone; the role follows
`core.base_models.base_relations`, the relations each base model's edges
are mapped from, and a card's relation is stated of the card's base
models only. The edge comment is `derivation: <word>`.

Slice 6 brings to `main`'s claim model what old pull request 589 recorded
of the datasets a model card names beyond what `main` ships: the role a
dataset plays for a fine-tune, implied by the model's relation to its base
models. `main` already ships a card's datasets on both routes (#650, #653:
`core/hub_dataset_id.py`, each once by `dataset_key`, a page and its id one
dataset; #712: `relationship_type`, and `finetunedOn` written as `other`
with a comment). Written anew; the old branch (`model-provenance-kit`) was
read only. No vocabulary word added; the first writer of
`relation-implied`, final since the owner's ruling of 2026-12-20
([below](#ruled-by-the-owner)).

## What was built

| Part | Where |
| --- | --- |
| the relation's kinds (moved from the Hub reader), the field key `base_model_relation`, a card's `base_model_relation` read | `core/base_models.py` |
| the relation of each drawn base model (the assembler's rule) | `core/base_models.py` (`drawn_base_relations`) |
| the role a relation implies, its claim, applied to a card's datasets | `core/dataset_roles.py` (new) |
| `--enrich` reads a local card's `base_model_relation`: the model's relation, its claim, one enrichment field | `enrich/_readme_base_models.py`, `enrich/readme.py` |
| a local card's new datasets take the implied role | `enrich/readme.py` |
| a Hub card's datasets take it | `extract/remote/huggingface.py` |
| the format gap of `finetunedOn` | FG-44, `working-docs/design/sbom-format-gaps-ai-models.md` |

The output of a fine-tune whose card lists a dataset (`loom model
model.safetensors --enrich`, the card `base_model: org/base`,
`base_model_relation: finetune`, `datasets: [org/ds1]`):

```text
REL model other org/ds1: Intended relationship role 'finetunedOn' is not available in SPDX 3.0.1; upgrade to SPDX 3.1 for native support.
REL model descendantOf org/base: base_model_relation:finetune
org/ds1: Metadata provenance/2: relationship_type: Source: README.md | Kind: card | Location: #/base_model_relation | Asserter: sbom-tool | Method: synthesized | Technique: relation-implied | Basis: inferred | Note: derivation: finetune (card-stated)
```

On the Hub route the claim cites the tag of the base model whose
relation implies the role: `Source: Hugging Face Hub API | Kind:
registry | Location: #/tags/<i> | Asserter: sbom-tool | Method:
synthesized | Technique: relation-implied | Basis: inferred | Note:
derivation: finetune (Hub tag only)`.

## Mapping

| Old stack | Claim model |
| --- | --- |
| `role: Source: README.md \| Field: base_model_relation \| Method: dataset_role_from_base_model_relation` on the dataset | `relationship_type`, on the dataset's package: the relation's own source (`Kind: card`, `#/base_model_relation`; or `Kind: registry`, `#/tags/<i>`, the tag of the base model whose relation implies the role), `sbom-tool`, `synthesized`, `relation-implied`, `inferred`, `Note: derivation: <relation> (card-stated)` or `(Hub tag only)` |
| `trainedOn` with `comment` `dataset_role:finetunedOn` | `trainedOn` with `main`'s comment `finetunedOn: SPDX 3.0.1 has no such type; trainedOn is the nearest true one` (#767) |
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
3. **Which relation implies which role.** `finetune` (as in the old
   stack) and `adapter` (ruled 2026-12-20: an adapter is trained on its
   data; its card's datasets are usually that data): `finetunedOn`.
   `quantized` and `merge` leave `trainedOn` with no claim. *Not taken*:
   `quantized` as `pretrainedOn` (a quantised copy's card usually repeats
   the base's datasets).
4. **Several base models: each drawn base's own relation** (ruled
   2026-12-20, #762-9). The relation is read of each base model the SBOM
   draws, by the rule the assembler puts it on that base's
   `descendantOf` (`core.base_models.drawn_base_relations`: a Hub
   model's relation tag naming that base, since #761's R8; else the
   model's one relation, a local card's or a library caller's). The
   first drawn base, in stated order, whose relation implies a role
   gives it to all of the card's datasets (one list, one role: only
   `finetunedOn` is implied), with one claim citing that base's tag (or
   the card's `#/base_model_relation`). A tag naming no drawn base (a
   renamed base, the model itself) implies nothing, though it is the
   first tag. No base model (absent, or a card's `base_model: []`)
   implies nothing, though the card states a relation. *Not taken*: the
   first relation tag's (`AiModelMetadata.base_model_relation`), the
   rule before the ruling, which could type a fine-tune's datasets by a
   tag of a base the SBOM does not draw. The assembler's own copy of the
   rule (`assemble/spdx3/_ai_base_model.py`, lineage code) is held equal
   by a drift-guard test
   (`test_the_role_follows_the_relation_on_each_drawn_edge`).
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
   helper with `before=held_bases`: a base the base document drew. The
   role asks the same fold, base by base (`drawn_base_relations`,
   decision 4). *Not taken*: `model.base_models` non-empty (a role with
   no edge to the base it is relative to).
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
    would hold two `descendantOf` for one base). Replaced by #000: the
    fragment restates the edge and the merge folds it.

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
| `finetune`, one or two bases | edge `trainedOn` + `dataset_role:finetunedOn` -> `trainedOn` + `main`'s comment (#767); dataset claim key `role` -> `relationship_type` in the claim form; new enrichment field `base_model_relation` |
| `quantized`, `adapter`, `merge` | same edges and roles (`trainedOn`); new enrichment field `base_model_relation`; the `descendantOf` comment the same |
| no base, `base_model: []`, an unknown word, 0-2 datasets with no relation, `datasets: []` | same edges and roles (slice 5's `base_models=[]` field aside) |
| duplicates | old: two packages, `org/ds1` and its page URL; new: one, located at the page (`main`'s #650/#653); each `finetunedOn` |
| a dataset URL with credentials | the same package and credential warnings (the field index moves by one: the relation's enrichment field comes first); the Hub page entry is one dataset located at its page (`main`) |
| online, any base model | old asked the Hub for each base model's card (`WARNING: [input-not-found/hub] ... datasets of the base model not recorded` for an unknown one); new makes no request |
| all | model-level provenance of slices 2 to 5 (claims; `base_models` -> `base_model`), not of this slice |

Not swept: the Hub route (network); held by
`tests/core/test_dataset_roles.py` and `test_dataset_roles_bases.py`
with the Hub calls patched.

## What differs from the old stack

- A fine-tune's datasets are `finetunedOn`, written as `trainedOn` with the
  role comment (PR #767's mapping; FG-44; ruled item 1).
- An adapter's card datasets are `finetunedOn` too (ruled item 3).
- No datasets of a base model's own card, and no network read for them.
- The relation of a local card is an enrichment field of its own.

## Checks

- Rulings round (2026-12-21): `tests/core/test_dataset_roles.py` adds
  `adapter` (unit, local card) and the `Note`;
  `tests/core/test_dataset_roles_bases.py` (new, split for size; shared
  cases in `_dataset_roles_support.py`) adds `adapter` on the Hub, two bases with relations of their
  own (the second's tag implying the role, cited at its tag; a first tag
  naming no drawn base; the first drawn base winning), the Hub part
  `hf.base_model_relation` with no tags, the `Note` for a card, a Hub
  tag and another kind, and a drift guard against the assembler's
  edges; `tests/core/claim/` and
  `tests/assemble/test_provenance_model_words.py` hold `relation-implied`
  final.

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
  with no card base, no tag; the SBOM's `trainedOn` edge, its comment and the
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

## Ruled by the owner

The open questions, numbered #762-1 to #762-9 (rulings of 2026-12-20
and 2026-12-21), and where each lands:

| # | Question | Ruling | Lands |
| --- | --- | --- | --- |
| 1 | `finetunedOn` as `other` | reversed #712: SPDX 3.0.1 maps `finetunedOn` and `pretrainedOn` to `trainedOn`, `validatedOn` to `testedOn`, each with a comment naming the role; SPDX 3.1 native. The precise role is recorded as before | PR #767 (`assemble/spdx3/dataset_roles.py`), merged into this branch |
| 2 | read a base model's own card for its datasets (decision 5) | under the explicit lineage-depth fetch option (the one of the kit's base-model comparison: an opt-in download with a user-set depth) | design only; nothing built |
| 3 | `adapter` (and `quantized`) as a role (decision 3) | `adapter` and `finetune` imply `finetunedOn`; `quantized` and `merge` stay `trainedOn` | this commit (`RELATION_ROLES`) |
| 4 | the claim on the model's package (decision 1) | default kept: on the dataset's package | - |
| 5 | keep `trainedOn` with a `Note`, or a `conflict/1` (decision 2) | default kept: a fine-tune narrows "datasets used to train", no conflict | - |
| 6 | `relation-implied` leaves `PROVISIONAL` | final | this commit (`_vocab.PROVISIONAL`, the registry, the tests, the generated term page, the design pages) |
| 7 | retype a Hub card's `dataset:<id>` tags (decision 10) | default kept: typed like the list (the `base_model` tag itself carries the relation) | - |
| 8 | a fragment's relation onto the base's `descendantOf` (decision 12) | proper fix: a merge amends an existing edge (PR fragment-relationship-amend, which also ends the silent dedupe of edges differing in comment) | built in #000; the `field-not-recordable/fragment-relation` `WARNING:` is gone |
| 9 | the role of a drawn base's relation, not the first tag's (decision 4) | each drawn base's own relation | this commit (`drawn_base_relations`) |

Relation provenance (2026-12-21): a relation the card states
(`base_model_relation`) is the originator's, `declared`; one only a Hub
tag states is another party's, inferred. A dataset role derived from
either is `inferred` (`relation-implied`), and its claim's `Note` says
which: `derivation: <relation> (card-stated)` (the relation's claim
cites a card) or `(Hub tag only)` (it cites the Hub API's tags). The
relation's own claim on this branch is unchanged (a card's
`originator`/`declared`; a Hub tag's `other-party`/`detected`, `main`'s
`tag_claim`); moving a tag-only relation to `inferred` is the lineage
PR's, with the comment prefix `derivation: <word>` on the
`descendantOf`.

## Merge with #761's rework

Merged after #761 moved the base-model identity into `pitloom.core`
(`core/base_model_key.py`, `core/base_model_display.py`, a two-pass fold):

- `drawn_base_keys` and `draws_a_base_model` of the deleted
  `extract/remote/base_model_key.py` became one helper,
  `core.base_models.draws_a_base_model(model, before=None)`, over
  `model_bases`; its callers (the local relation, the fragment's
  `WARNING:`) ask it, and the deferred import is gone. The role asks
  `drawn_base_relations` over the same fold since the rulings round
  (decision 4).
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
  names the kept one, and only `finetunedOn` is implied.
- A local card's dataset names keep the older provenance form
  (`yaml_frontmatter`), beside the claim of their role.
- `model-field-conflict/card-dataset-role` always says "the model file
  states"; on the Hub route the earlier source may be the Hub's own
  list, and a library caller's `DatasetReference` is no model file.
