---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-30
Last-Modified: 2027-01-01
---

# Conflict records of a dataset's references, as built

See also: [conflict.md](../../../design/provenance-taxonomy/conflict.md#sites-of-rules-9-and-10) (the site and
the ruling).

`dataset-conflict`: `core/dataset_merge.py` holds each value it does not keep
(`DatasetMetadata.passed_over`, `core/dataset_passed_over.py`), through the merge
in a GGUF reader, in `--enrich` and in the assembler;
`assemble/spdx3/_dataset_conflicts.py` makes the records from what stands at the
end. The value kept stays, but a credential in it is written masked in every place
(the location, the PURL), accepted or not, as of each value of a conflict record
([url-credentials.md](../../../../docs/url-credentials.md#values-of-a-conflict-record)).
A PURL written masked is no credential, except that a URL in it with a later
`@` too, in its path or query (`https://***:***%40x.org/@s/p`), is still told of and refused: the
`@` cannot be told from the end of a password. Taken, owner to confirm:

- The licence too: one that stands is `selected` in `license_declared` by
  `tie-break`; of several, each is `coexisting`. A licence of the other
  reference that is declared anyway is no candidate, so two lists that differ in
  order only have the `WARNING:` and no record.
- A list is a JSON array with `value_type` `list`, a size `integer`.
- `keywords` has no record: no SPDX 3.0.1 element holds it; nor has a size that
  the SBOM cannot state, and such a size passed over is no candidate.
- A licence is recorded as the SBOM writes it (`MIT` for `mit`). A claim of the
  other reference that names a licence it does not state is left out, no error.
- `loom.Dataset(...)` twice in one script makes no record: the script's one
  collector keeps the first value before any reference is made, as before.
- A value with no provenance is the library caller's; where no caller can be
  told there is no record, as no claim is made up.
- At most 1,000 other values a dataset, each licence of a list one, up to
  1,048,576 characters as written (`core/passed_over_room.py`), the rest counted in a `note`, with an
  `[over-cap]` `WARNING:`. Measured, 20,000 entries of one dataset in a GGUF:
  4.6 s before, 14.3 s with no cap, 5.7 s with it.

Found beside it: the outcomes of the sources of two references were compared as
a field, one side lost with a `dataset-conflict` of `source_outcome`. They are
joined now.
