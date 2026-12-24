---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Rulings of 2026-12-24: the names of the fields

See also: [the ledger of names](name-ledger/README.md) (every name, with its
ruling), [wiring step 5, Q8](wiring-step-5/questions.md) (the naming rule).

The owner ruled on the names the ledger listed as open, and on the three pairs
of words with one meaning. Each is a clean rename: no old name is written
beside the new one. A statement that 0.25.2 wrote is still read where Pitloom
reads one (the credential check, a merge).

## A singular name in snake_case

| Was | Is |
| --- | --- |
| `dataset_types` | `dataset_type` |
| `file_contributors` | `file_contributor` |
| `property.functions` | `property.function` |
| `property.lossName` | `property.loss_name` |
| `property.num_attributes` | `property.attribute_count` |
| `property.num_features` | `property.feature_count` |
| `property.states` | `property.state` |
| `property.training_inputs` | `property.training_input` |
| `property.undeclared_fields` | `property.undeclared_field` |

By the same rule, not named by the owner, as the ledger did not list it: Core
ML's `property.type_members` is `property.type_member`.

A `property.<name>` is also the key `<name>` under `metadata` of the artifact
metadata record: the two change together. A Python attribute that holds a list
keeps its plural name (`DatasetMetadata.dataset_types`, `file_contributors`,
`AiModelMetadata.originators`): only the provenance key changes.

## One word for one thing

| Was | Is | State |
| --- | --- | --- |
| `originator`, as a field | `author` | built; the value `originator` of `asserter` stays |
| `download_url` | `download_location` | to build; the PURL qualifier `download_url` stays |
| `license_concluded` | `concluded_license` | to build, after the licence changes of step 7 |

## Names that stay

A name taken from a file or from the Hub stays as it is spelt there:
`minCount`, `wordNgrams`, `ws`, `num_labels`, the `tags` of a PT2 file and of
the Hub, `metadata_props`, `metrics`, `TFLITE_METADATA`.
