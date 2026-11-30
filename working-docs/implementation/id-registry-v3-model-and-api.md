---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Loom ID registry v3: sections 4-5, model, invariants and API

See also: [id-registry-v3.md](id-registry-v3.md) (the design; this
file is its sections 4 and 5, split out for size, numbering kept),
[id-registry-v3-file-format.md](id-registry-v3-file-format.md) (sections 6-7),
[id-registry-v3-build-notes.md](id-registry-v3-build-notes.md),
[id-registry-v3-rollout.md](id-registry-v3-rollout.md).

## 4. v3 model and invariants

```text
key   = (compact type, name)   # _element_key(type, name): name@version for software_Package
entry = {spdxId, sha256?}      # sha256 only on software_File / ai_AIPackage, when the element has one
```

- **I1, harvest records and never classifies.** Every named element with
  an `spdxId` and a compact type other than `"object"` is written under
  its own key. Only `software_File` and `ai_AIPackage` entries (the
  content-gated types) get `sha256_of(obj)` or no hash; every other type
  never keeps one. `sha256_of()` lives in `export/hashes.py`,
  lowercases, and replaces both extractors (problem 5).
- **I2, the lookup chooses the gate.** A gated lookup passes `sha256=`
  and hits only when the entry's sha256 is equal (case-insensitive). An
  entry with no sha256 never satisfies a gated lookup. An ungated lookup
  ignores the entry's sha256.
- **I3, candidate keys are ordered, and the first gated hit wins** (amended:
  one lookup key per element, raw, then display-escaped, then a layout alias).
  A lookup takes one type, so mixing types cannot even be written.
- **I4, one key per id** (strict since 2026-10-16: the src-layout alias
  exception and `_is_files_path_alias` are gone). A run's harvest writes the
  key its lookup used; promoting a held layout alias replaces it.
- **I5, ambiguity covers every key**, file paths included (problem 4).
  Both elements are skipped and any existing entry is left unchanged;
  `import_sbom` returns the key in its skipped set. A wheel whose two
  members normalise to one name (#251) is therefore no longer harvested
  for that name.
- **I6, typed ids (D2).** `register()` mints `type_id_prefix(type)`. A
  lookup can only return an id stored under the requested type (I3).
- **I7, determinism.** `save()` sorts every level and writes LF with a
  trailing newline, as today. Two saves of an unchanged registry are
  bit-for-bit identical, and `load(save(R)) == R`, `project_root` and
  `id_counters` included.
- **I8, a retired id is never minted again** (user ruling, 2026-10-15,
  found by the order matrix). An id leaves the table when a harvest
  replaces its entry (a changed file's `project` run writes a document
  id) or a content change re-mints it; the number is still in older SBOMs
  and fragments, so minting it for another key would give two files one id
  across versions, and a same-type merge by id would fold them. The file
  keeps `id_counters`: for each id prefix, the highest number minted or
  seen in the registry's namespace. A mint takes one more than the
  counter and than every held id, and raises the counter at once; a
  harvest or `id import` raises it for every id of the registry's
  namespace it reads (stored, or skipped as ambiguous); an id in another
  namespace leaves it alone. `rebase()` merges counters by maximum, so no
  run lowers one, and a run that minted saves its counter even when its
  entries were replaced or refused. A harvest, `id import` or SBOM reserves
  numbers only up to 10**9 (a larger one cannot be minted past), and an id
  whose prefix is not a valid IRI segment (`/`, `?`, space, `#`, a
  lowercase `%xx`) reserves nothing; `register("")` raises. The
  `id_counters` check also applies on save. Rejected: deriving the counter from the
  held ids alone (that is the bug), and a counter per type rather than per
  prefix (the id text is what collides).

## 5. API

The `id_registry/_*.py` modules are private; public names are re-exported
from `id_registry/__init__.py`. Load/save moves to a new `_format.py` so
`_registry.py` (309 lines) stays well under the limit.

v2 -> v3:

- `IdRegistry.files`, `.entities` -> `IdRegistry.elements:
  dict[tuple[str, str], RegistryEntry]`, plus `project_root: Path |
  None` (absolute, realpath'd). The keyword call shapes
  `IdRegistry(namespace=..., path=...)` and `IdRegistry.new("demo",
  path=...)` stay valid.
- `FileEntry`, `EntityEntry` -> `RegistryEntry(spdx_id: str, sha256: str
  | None = None)`; the sha256 is lowercased in `__post_init__`.
- `lookup_file(path, sha256)`, `lookup_entity(name, type)` ->
  `lookup(type, names, *, sha256=None) -> str | None`; `get(type, name)
  -> RegistryEntry | None`.
- `register_file(path, sha256)`, `register_entity(name, type)` ->
  `register(type, name, *, sha256=None) -> str`, by this table (D12):

  | existing entry | given `sha256` | result |
  | --- | --- | --- |
  | none | any | mint, store the sha (if any) |
  | yes, no sha | `None` | reuse, unchanged |
  | yes, with sha | `None` | reuse, unchanged (never erases a sha) |
  | yes | equal | reuse |
  | yes | differs, or entry had none | INFO `content changed`, mint, replace |

- `has_entity_named(name)` -> `has_name(name)` (any type).
- New `id_count()`: distinct spdxIds, the one count every summary uses.
- New `root_dir()`: `project_root`, else the registry file's directory,
  else cwd (all realpath'd).
- New `id_counters: dict[str, int]` (also an `IdRegistry(...,
  id_counters=)` keyword) and `reserve_id(spdx_id)`, which harvest calls
  for every id it reads (I8).
- `harvest() -> (new_files, new_entities, changed)` -> `harvest() ->
  (new_ids, changed)`.
- `generate(paths, project_root, *, exclude=None)`: `exclude` is D7.
- `_entity_key(name, type)` -> `_element_key(type, name)`, still the
  single place where PEP 503 canonicalisation happens. **The argument
  order flips**; both are `str`, so a swapped call type-checks.
- `IdRegistrySession.file_id(...)`, `.entity_id(...)` ->
  `.lookup_id(claimant, type, names, *, sha256=None, on_miss=None)`. First
  claimant wins, unchanged.
- New public helpers: `save_registry(registry) -> Rebase`, the one routine
  every write goes through (`id generate`, `id import`, harvest, loom): it
  calls `rebase()` and saves only when the file differs. `Rebase` is
  `(refused, pending, added)`; `added` counts the distinct ids a save adds
  to the file that the table last read did not hold, under keys it did not
  hold. `persist_registry(registry, new_ids, changed)` (the
  save-and-log tail of `_sync_registry`, shared with loom; 8.4), now calls
  it and logs `added` (at most `new_ids`),
  `registry_key_for_path(registry, path)` (D9; 8.3), `type_id_prefix`,
  and the constants `FILE_TYPE`, `PACKAGE_TYPE`, `AI_PACKAGE_TYPE`,
  `DATASET_PACKAGE_TYPE` (replacing the hand-typed literals and
  `DIRECTORY_ENTITY_TYPE`/`PACKAGE_ENTITY_TYPE`).

`generate()` registers `(software_File, rel_path, sha256)` for each file,
and `(ai_AIPackage, stem, sha256)` for each model file (D3).

v2 behaviours v3 keeps:

- `IdRegistrySession` lookup retries each name display-escaped
  (`escape_display_controls`).
- `generate()` registers only files passing `is_model_candidate_name` plus
  `detect_ai_model_format != UNKNOWN` as models.
- `save()` writes via `canonical_json_indented`.
