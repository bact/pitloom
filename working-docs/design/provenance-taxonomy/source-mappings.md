---
Created: 2026-11-14
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Source: mappings to other vocabularies

See also: [source.md](source.md) (the kinds and their rules),
[alignment.md](alignment.md).

## Mappings (loose)

| Part | PROV-O | PAV | Wikidata | CycloneDX |
| --- | --- | --- | --- | --- |
| source | `prov:wasDerivedFrom` (the entity read; not `prov:hadPrimarySource`, since a source may be a relay) | `pav:retrievedFrom` | P248 stated in | `evidence.occurrences[].location` |
| `registry`, `environment` relaying the originator | `prov:wasQuotedFrom` | `pav:importedFrom` | P248 with P813 retrieved | - |
| location | - | - | P958 section, verse, paragraph, or clause | `occurrences[].symbol` |

PROV-O has a term for the location too: `prov:atLocation`, whose
`prov:Location` may be "a non-geographic place such as a directory, row,
or column". The table's first row is the short form; in full, the source
is what Pitloom's act `prov:used`, and the recorded value is derived from
a statement inside it ([alignment.md](alignment.md)).

A quotation in PROV-O is "the repeat of (some or all of) an entity, such
as text or image, by someone who may or may not be its original author".
It holds twice: between the value Pitloom copied unchanged and the
statement in the source, and, for a relay, between the registry's record
and the originator's own metadata. The second hop is what the kinds
`registry` and `environment` stand for; it is not recorded. SIO's `has
source` ("another entity from which it stems") is a loose match for the
facet, and its `quote` for a relayed value.
