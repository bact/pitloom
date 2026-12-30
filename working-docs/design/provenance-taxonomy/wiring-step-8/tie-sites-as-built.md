---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-30
Last-Modified: 2026-12-30
---

# Conflict records at the last sites of 8.4, as built

See also: [conflict.md](../conflict.md#sites-of-rules-9-and-10) (the sites and
the rulings), [fragment-conflict-as-built.md](fragment-conflict-as-built.md).

## ONNX: a repeated `metadata_props` key

`extract/ai_model/_onnx_properties.py` makes the record, as it alone sees every
entry; `AiModelMetadata.field_conflicts` holds it; `add_file_conflicts`
(`assemble/spdx3/_ai_conflicts.py`) writes it. The value written is the same as
before: the last. Taken, owner to confirm:

- The record is of the property (`property.metadata_props.<key>`), for every key
  alike, `model_license` too. The element's `license` has no record of its own:
  the one record of `license` (step 8 Q13) is that of the file and its card.
- Equal values are no conflict: the `WARNING:` alone says the key repeats.
- An empty value passed over is absent, so no candidate; an empty value that
  stands over a real one is `selected`, as the real one is lost.
- A file's records list 1,000 other values together (`MAX_MODEL_ENTRIES`), the
  rest counted in a `note`: measured, 20,000 values of one key took 7.1 s with
  no cap, 0.9 s before.
