---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-30
Last-Modified: 2027-01-01
---

# Conflict records at the last sites of 8.4, as built

See also: [conflict.md](../../../design/provenance-taxonomy/conflict.md#sites-of-rules-9-and-10) (the sites and
the rulings), [fragment-conflict-as-built.md](fragment-conflict-as-built.md).

## ONNX: a repeated `metadata_props` key

`extract/ai_model/_onnx_properties.py` makes the record, as it alone sees every
entry; `AiModelMetadata.field_conflicts` holds it; `add_file_conflicts`
(`assemble/spdx3/_ai_conflicts.py`) writes it. The value kept is the same as
before: the last. Its text is too, but for a credential in it: that is written
masked in every field, accepted or not (an id keeps it, as
before), as of each value of a conflict record
([url-credentials.md](../../../../docs/url-credentials.md#values-of-a-conflict-record)).
Taken, owner to confirm:

- The record is of the property (`property.metadata_props.<key>`), for every key
  alike, `model_license` too. The element's `license` has no record of its own:
  the one record of `license` (step 8 Q13) is that of the file and its card.
- Equal values are no conflict: the `WARNING:` alone says the key repeats.
- An empty value passed over is absent, so no candidate; an empty value that
  stands over a real one is `selected`, as the real one is lost.
- A file's records list 1,000 other values together, up to 1,048,576 characters
  as written (`written_chars`: a control character but a line break or a tab is nine)
  with the keys and the values that stand (`core/passed_over_room.py`), in file
  order, one that has no room passed by; the rest of a
  key is counted in a `note`, and a key with none listed has no record. Measured:
  20,000 values of one key took 7.1 s with no cap (0.9 s before), 1,000 values of
  20 KB took 23 s and 20 MB with the first cap alone (now 1.4 s and 1.1 MB).
- The `WARNING:` names the keys, never a value: a secret of no known form would
  reach a build log. The record holds the values as stated.
- A record names the file as the property's claim does, in a wheel too:
  `place_record`, beside `place_entry` (`extract/_model_file_read.py`).

Known gap, of every record of a model file: merging the SBOM of the model with
that of a project that holds the same file leaves each record twice, on the two
elements' one survivor, as the `fields` annotation was before.
