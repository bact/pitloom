---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# 8.3b as built: `artifact-metadata/3`

See also: [pull-requests.md](../../../design/provenance-taxonomy/wiring-step-8/pull-requests.md) (row 8.3b),
[questions-7-to-12.md](../../../design/provenance-taxonomy/wiring-step-8/questions-7-to-12.md) (Q8) and
[steps-8-and-9-remaining.md](../../../design/provenance-taxonomy/steps-8-and-9-remaining.md) (slice 6a).

The record is `schema`, `kind`, `format`, `metadata`, `value_type`,
`truncated`, `truncated_key_count` and `truncated_key`. The values of
`metadata` are as they were in `/2`.

- `maxMetadataBytes` is gone: the budget is `source_metadata_size` in the
  run record (slice 4b).
- `maxEntries` is gone: the run record says `reader_field_limit: fixed`, and
  the source outcome of the file `Note: per field, entry limit 1000`.
- `truncated` and `truncated_key_count` both stay. The count holds the keys
  a reader left out, which no list names, so neither can be derived from
  `truncated_key`.
- The assembler takes one count of the keys a reader left out. Keys over
  the entry cap and keys a read in part did not reach differed only in
  `maxEntries`.
- The schema is `generated/artifact-metadata-1.schema.json`. Every scalar
  is text at any depth; a type name is a word (a later one passes).
  `truncated` and its count go together. A schema cannot say that the count
  is no less than the names listed.
- `scripts/content_sweep` has the class `metadata-record-3`: a `/2` record
  that differs from its `/3` one by these keys only.

Measured, a `.pt2` with a 400-byte budget. Before: `"maxMetadataBytes": 400,
"truncated": true, "truncatedKeyCount": 1, "truncatedKeys":
["archive_content"]`. After: `"truncated": true, "truncated_key":
["archive_content"], "truncated_key_count": 1`.

A known limit of the ruling (Q8 B), measured: a model that a project (budget
13000) and a fragment (14000) both hold keeps both records after the merge,
and no key says which budget cut which. With 8.5 the model is in the scope of
neither run record. The `/2` record held its own budget. Nothing is wrong in
what is left; the owner may want the size back in the record, or an
Annotation in a run's scope.

The record is shorter, so a tight budget can keep a key it dropped before.
