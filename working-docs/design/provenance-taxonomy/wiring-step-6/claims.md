---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the claim each Hub site becomes

See also: [inventory.md](inventory.md) (sites H1 to H16, D1 to D4),
[git-and-pypi.md](git-and-pypi.md) (A1 to A8 and the Git route),
[joined-fields.md](joined-fields.md) (locations of several keys),
[questions.md](questions.md) (cells marked Q),
[../source.md](../source.md), [../asserter.md](../asserter.md),
[../method.md](../method.md), [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md).

Every row was derived by reading the code and the taxonomy pages; no
claim was built or checked by `claim_problems`.

## The rulings each row applies

- Labels and kinds: rule 2 of [source.md](../source.md). The API is
  `Hugging Face Hub API` (`registry`); the card is `README.md` (`card`);
  `config.json`, `tokenizer_config.json` and `generation_config.json`
  are `repository` ("Hub repository config files", the kinds table);
  a licence file at the root is `package-file` (step 7). A card or a
  file has `Container` naming the repository, spelt as its page URL
  (`https://huggingface.co/<id>`; Q3, ruled B, 2026-12-09). An
  API claim has no `Container`: a registry is no container of its
  record (rule 7; B1).
- Asserter and basis by field: the registry table of
  [asserter.md](../asserter.md). `sha`: `originator`, `declared`; the
  repository owner, `last_modified`, `created_at`: `other-party`,
  `declared`; the tags the Hub adds and `safetensors.total`,
  `gguf.total`: `other-party`, `detected`. A card or repository file:
  `originator`, `declared` (the default table).
- Locations: a JSON value is `<part>#<JSON Pointer>`, or `#<pointer>`
  when the source itself is the JSON document (`#/__metadata__/...`),
  and a location addresses, it does not select
  ([wiring-step-3/rulings.md](../wiring-step-3/rulings.md), "Locations").
  The card's front matter and the API answer: a JSON Pointer from the
  root (`#/<key>` into the front matter; `#/<key>` into the API answer,
  spelt as the API spells it; Q2, ruled A, 2026-12-09). The camel-case
  spellings (`#/lastModified`, `#/createdAt`) are unverified: Pitloom reads the
  library's attributes, and the raw answer was not looked at
  ([questions.md](questions.md), "Not checked").
- A value Pitloom composes: a default in the run record, and an entry
  on an element only where its case differs ("Ruled for steps 3 to 5:
  a value the tool composes", measured page; "Not chosen: an entry for
  the package URL on each element"). The default is keyed by Pitloom's
  field name (O-15). That ruling is headed "steps 3 to 5"; it reaches
  step 6 (Q11, ruled A, 2026-12-09,
  [questions-9-to-11.md](questions-9-to-11.md)). How a reader looks a
  field up: [default-lookup.md](../default-lookup.md).
- The revision: `Rule: default-branch` on the claim of the field that
  holds the commit, since Pitloom always asks with no revision
  ([source.md](../source.md), C1, and C8 of
  [resweep-rulings.md](../resweep-rulings.md)).
- One value from several keys of one file: one claim, a JSON list of
  locations; a table: an entry per part (`extra_data.hf.sha`)
  ([measured page](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources)).
- An entry only for a value the SBOM holds
  ([README.md](../README.md#keys)). Every Hub field below is held: on
  the element, or as a part in its `artifact-metadata/2` Annotation
  ([inventory.md](inventory.md), "Where the extra values are held").
  `keywords` of a dataset is not held, so the SBOM already has no entry
  for it (D4); the reader still writes one in its own table (below).

## The model element

Common: no `Tool`, no `Note` unless said. "new" marks a technique
this step adds (ruled, Q10; below).

| Site, field | Source, kind | Location | Asserter, basis | Class, technique | Rule, change |
| --- | --- | --- | --- | --- | --- |
| H1 `name` | Q1 (ruled B): `Hugging Face Hub API`, `registry` when the Hub answered; else no entry | `#/id` | `other-party`, `declared` | `read` | - |
| H2 `description` | `README.md`, `card` | none: the body has no address (Q2, ruled) | `originator`, `declared` | `parsed`, new `first-paragraph` | `Change: cut` when over 500 characters |
| H3 `type_of_model` | `config.json`, `repository` | `#/model_type` | `originator`, `declared` | `read` | - |
| H4 `architecture` | `config.json`, `repository` | `#/architectures/0` | `originator`, `declared` | `read` | - |
| H5 `hyperparameters.<key>` | `config.json`, `repository` | `#/<key>` | `originator`, `declared` | `read` | - |
| H5 `hyperparameters.generation.<key>` | `generation_config.json`, `repository` | `#/<key>` (today `generation.<key>`: finding 2) | `originator`, `declared` | `read` | - |
| H6 `domain` | `README.md`, `card` | `#/pipeline_tag`; with a task tag also taken, `["#/pipeline_tag", "#/tags"]`, `Note: task names only` | `originator`, `declared` | `read` | - |
| H7 `datasets`, card | `README.md`, `card` | `#/datasets` | `originator`, `declared` | `read` | - |
| H7 `datasets`, tags | `Hugging Face Hub API`, `registry` | `#/tags`, `Note: prefix dataset:` | `other-party`, `detected` | `parsed`, new `tag-prefix` | - |
| H8 `base_model` | `README.md`, `card` | `#/base_model`, or `#/base_model/0` for a list | `originator`, `declared` | `read` | - |
| H9 `base_model_relation` | `Hugging Face Hub API`, `registry` | `#/tags/<index>` | `other-party`, `detected` | `parsed`, new `tag-prefix` | - |
| H10 `doi` | the same | `#/tags/<index>` | `other-party`, `detected` | `parsed`, new `tag-prefix` | - |
| H13 `originators`, `supplier` | `Hugging Face Hub API`, `registry` | `#/author` | `other-party`, `declared` | `read` | - |
| H14 `parameter_count` | the same | `#/safetensors/total` or `#/gguf/total` | `other-party`, `detected` | `read` | - |
| H15 `version` | the same | `#/sha` | `originator`, `declared` | `read` | `Rule: default-branch` |
| H16 `release_time` | the same | `#/lastModified` | `other-party`, `declared` | `read` | - |

`extra_data` and `extra_lists` (H11, H12), an entry per part:

| Part | Source, kind | Location | Asserter, basis | Class, technique |
| --- | --- | --- | --- | --- |
| `extra_data.hf.author` | `Hugging Face Hub API`, `registry` | `#/author` | `other-party`, `declared` | `read` |
| `extra_data.hf.sha` | the same | `#/sha` (and `Rule: default-branch`) | `originator`, `declared` | `read` |
| `extra_data.hf.created_at`, `.hf.last_modified` | the same | `#/createdAt`, `#/lastModified` | `other-party`, `declared` | `read` |
| `extra_data.hf.library_name`, `.hf.model_index` | `README.md`, `card` | `#/library_name`, `#/model-index` | `originator`, `declared` | `read` |
| `extra_data.hf.license_name`, `.hf.license_raw` | `README.md`, `card` | `#/license_name`, `#/license` | step 7 | step 7 |
| `extra_data.hf.tokenizer_class`, `.hf.tokenizer_max_length` | `tokenizer_config.json`, `repository` | `#/tokenizer_class`, `#/model_max_length` | `originator`, `declared` | `read` |
| `extra_data.hf.base_model`, `.hf.base_model_relation`, `.hf.doi` | as H8, H9, H10 | | | |
| `extra_data.hf.model_id` | as H1 (Q1; that it follows `name` is taken, not ruled) | | | |
| `extra_data.hf.url` | none: composed, always, on this route | none | no entry: a run-record default (below) | - |
| `extra_lists.hf.language` | `README.md`, `card` | `#/language` | `originator`, `declared` | `read` |
| `extra_lists.hf.tags` | `README.md`, `card` | `#/tags`, `Note: task names left out` | `originator`, `declared` | `read` |
| `extra_lists.hf.arxiv` | `Hugging Face Hub API`, `registry` | `#/tags`, `Note: prefix arxiv:` | `other-party`, `detected` | `parsed`, new `tag-prefix` |

The prefixed tags (`arxiv:`, `doi:`, `base_model:<relation>:`,
`dataset:`) are read here as "tags the Hub adds" (`other-party`,
`detected`): the Hub derives them from the card's text and fields and
from its own records. Whether a given tag was also in the card cannot
be told from `model_info()` alone; that is a reading of the row, not a
ruling.

## A dataset element (D1 to D4, H7)

Container: the dataset's repository, spelt
`https://huggingface.co/datasets/<id>` (Q3, ruled B).

| Field | Source, kind | Location | Asserter, basis | Class, technique |
| --- | --- | --- | --- | --- |
| `name`, from a bare id or a plain name | the model's `README.md`, `card` | `#/datasets/<index>` | `originator`, `declared` | `read` |
| `name`, from a page URL | the same | `#/datasets/<index>` | `originator`, `declared` | `parsed`, `url-path` (registered) |
| `download_url`, a page URL as stated | the same | `#/datasets/<index>` | `originator`, `declared` | `read` |
| `download_url`, composed from a bare id | none | none | no entry: a run-record default (below) | - |
| `version` (D1) | `Hugging Face Hub API`, `registry` (the dataset's) | `#/sha` | `originator`, `declared` | `read`; `Rule: default-branch` |
| `creator` (D2) | the same | `#/author` | `other-party`, `declared` | `read` |
| `description` (D3) | `README.md` of the dataset, `card` | none | `originator`, `declared` | `parsed`, new `first-paragraph`; `Change: cut` over 500 |
| `keywords` (D4) | not held: no entry in the SBOM (as today) | | | |

D4 as built in PR 6.1: the reader's table (`DatasetMetadata.provenance`)
has held a `keywords` entry all along, which the assembler drops
(`UNWRITTEN_DATASET_FIELDS`). To leave that table as it is, PR 6.1
prints the entry from a claim this page did not plan: `README.md` of the
dataset, `card`, `#/tags`, `originator`, `declared`, `read`. Since PR
6.2 (GitHub PR 715) the Hub dataset reader writes no `keywords` entry:
ruled by the owner, 2026-12-09, "drop for now. but note that we cloud
map this to field like description or comment if we like"
([questions.md](questions.md#later-rulings-of-2026-12-09)). No SBOM byte
changed (the assembler dropped it; a full-detail SBOM of a dataset card
with tags compared before and after: identical). The value stays in
`DatasetMetadata.keywords`. The local dataset card and Croissant readers
write none either since their fields became claims (2026-12-24: taken, owner
to confirm); `UNWRITTEN_DATASET_FIELDS` stays for a caller's own entry. A later
idea, not planned: a dataset's keywords could be mapped to a field such
as description or comment; the entry returns with it.

## Composed values: run-record defaults

By the ruling on a value the tool composes (measured page; ruled for
steps 3 to 5, and for step 6 by Q11, ruled A, 2026-12-09), two
defaults, key names proposed (O-15), `applies_to` words ruled (O-16), each `Asserter:
sbom-tool | Method: synthesized | Technique: identifier-composition |
Basis: inferred` (the technique proposed on the measured page, not
ruled, not registered). The two layers (an element's own entry, a
run-record default) and how a reader looks a field up are a shared
principle: [default-lookup.md](../default-lookup.md). By it, a
dataset whose `download_url` was read from the card keeps its own
entry, or the default would cover it. That entry is a plain
`originator`, `declared` entry of a `card`; at `minimal` it is kept all
the same (ruled 2026-12-09, option A on that page: an entry that
overrides a default is never dropped).

| Default key (proposed) | `applies_to` (word ruled under O-16) | Value composed | Where an element differs |
| --- | --- | --- | --- |
| `download_url` | `dataset` | `https://huggingface.co/datasets/<id>` for a dataset named by a bare Hub id | a page URL the card states: its own entry, `read` (above) |
| `extra_data.hf.url` | `model` (`ai-model` when drafted) | `https://huggingface.co/<id>` | none on this route |

The same question for the PyPI release page (A1) does not arise: its
entry goes with the other values no element holds
([git-and-pypi.md](git-and-pypi.md)).

The name of a dataset comes from the model's card, its other fields from
the dataset's own repository: one element, two containers. Rule B2 of
[source.md](../source.md) gives the element one state, its own
(`version`); the card's container is the model's.

## The legacy lookup

`legacy_lookup(family, text)` run on every label, method word and
evidence word of the three routes (21 calls; 5 more for the three JSON
file names, the new API label and the licence pattern row).

| Family | Text | Row found | Gives |
| --- | --- | --- | --- |
| label | `Hugging Face Hub` | yes | `registry`; note "or the card or file name, Container the repository" |
| label | `README.md` | yes | `card` (area model readers) |
| label | `config.json`, `tokenizer_config.json`, `generation_config.json` | no | should be `repository` |
| label | `Hugging Face Hub API` | no | `registry` (a new label; `claim_entry` does not look labels up) |
| label | `LICENSE` | no; listed unmapped ("the default label") | the pattern row `<licence file name>`, `package-file` (step 7) |
| label | `model file / Hugging Face Hub` | no; listed unmapped ("two sources in one label") | a fault (L5, step 7) |
| label | `PyPI`, `PyPI JSON API` | yes | `registry` |
| label | `downloaded file` | yes | `artifact-content` |
| label | `wheel filename` | yes | `artifact-name`, note `Location: name` |
| method | `repository_owner` | yes | `other-party`, `declared`, `read`, `registry`, note `Location: repository owner` |
| method | `tensor_element_sum` | yes, two variants | Hub route: `other-party`, `detected`, `read`, `registry` |
| method | `hub_dataset_id` | yes, two variants | name: `parsed`, `url-path`, `card`; location: `read`, `card`, note `Change: respelled` |
| method | `licenseid_detection` | yes, two variants | step 7 |
| method | `latest-release`, `running-environment` | yes | `Rule: latest`, `Rule: running-environment` |
| evidence | `measured_read`, `declared` | yes, two variants each | the digest rows of W9 |

Missing rows that matter for PR 6.1: none, since `claim_entry` checks
only the rows of the printed `Method` and `Evidence`
([../wiring-step-4/claims.md](../wiring-step-4/claims.md), "The legacy
lookup"), and every method word of this step has its row. Rows to add
or correct for PR 6.2: the three JSON labels (`repository`), and the
note `Location: repository owner` of `repository_owner`, which becomes
`#/author` (the notation of Q2, ruled A).

## Technique names

Ruled (owner, 2026-12-09, Q10 of
[questions-9-to-11.md](questions-9-to-11.md)): `tag-prefix` and
`first-paragraph`. `identifier-composition` is still proposed (the
measured page), not ruled. None is registered yet (PR 6.2):

| Name | Class | One-line definition | Sites |
| --- | --- | --- | --- |
| `tag-prefix` | `parsed` | the rest of a list item after a fixed prefix (`doi:`, `arxiv:`, `dataset:`, `base_model:<relation>:`) | H7 tag form, H9, H10, `hf.arxiv` |
| `first-paragraph` | `parsed` | the first prose paragraph of a card's body, by a fixed rule of what is not prose | H2, D3 |
| `identifier-composition` | `synthesized` | an identifier or address composed by a fixed rule from values read (already proposed on the measured page for a package URL; used here in the two defaults, not on an element) | the defaults `download_url`, `extra_data.hf.url` |

The three rows of class `read` with no technique need none.
[method.md](../method.md) ("Old values that need no technique") already
gives each its reading: `repository_owner` is `read` on a `registry`
source; the Hub's `tensor_element_sum` is `read`, `other-party`,
`detected`; `hub_dataset_id` for a location is `read` with
`Change: respelled`. Ruling R-3b
([flip.md](../wiring-step-2/flip.md), its table of rulings; recorded
in [flip-rulings.md](../wiring-step-2/flip-rulings.md) as "each other
such way of reading") asks a technique "so that "has a technique"
keeps the entry" at `minimal`. The
`minimal` rule keeps an entry whose asserter is not `originator` or
which has a change step, so the first two (`other-party`) and the third
(`Change`) are kept with no technique. Seen in the `minimal` run: the
entries of the first two are among the 4 the model keeps today. The
location variant of `hub_dataset_id` has no writer on the Hub route
(read: the Hub route writes the stated page URL with the plain card
entry, and the composed one with none). The other writer of
`hub_dataset_id` is the GGUF dataset reader
(`extract/ai_model/_gguf_datasets.py`, step 3); which variant it writes
was not checked here.
