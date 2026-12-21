---
Created: 2026-12-15
Last-Modified: 2026-12-18
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: provenance of a relationship on `main`

See also: [README.md](README.md) (the decision log this page was split
from, for size), [mapping.md](mapping.md) (the kit's finding, ruling
R4).

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-78 ([vocabulary
and schema](open-rulings/vocabulary-and-schema.md)).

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

- A kit finding about a base model is a claim on the model's package,
  not an entry on the Relationship, and not a second claim of the
  field `base_model`: by the owner's ruling R4 (2026-12-16) it has a
  field key of its own, and a difference from the card is a
  `conflict/1` record ([mapping.md](mapping.md#the-kits-finding-and-the-model-card-r4)).
  The first form of this page said "a second claim of `base_model`
  (`claims_entry(*claims)`)"; reversed.
- A dataset role taken from a base model's relation (`relation-implied`)
  needs a field on an element. A dataset package can be shared by two
  relationships of different types (`core/dataset_merge.py` keeps
  `relationship_types` as a list), so the dataset's own
  `relationship_type` cannot always carry it. Settled in slice 6: the
  claim sits on the dataset's package under `relationship_type` (each
  model has its own dataset packages, and a card's datasets take one
  role); [slice-6.md](slice-6.md).
- Several base models: one claim per base under the one field
  `base_model` (a claims entry, `#/base_model/<index>`), one
  `descendantOf` per distinct base package. See
  [slice-5.md](slice-5.md).
