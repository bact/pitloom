---
Created: 2026-12-23
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 8 and 9, slice 4: output-shaping settings in the run record (C7)

See also: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (the
slices, whose numbers this page uses), [questions.md](questions.md)
(question 2: the names, the values, the merge's own record),
[owner-questions.md](../../../implementation/combined-review-2026-12-09/owner-questions.md)
(C7), [default-lookup.md](../default-lookup.md) (the run record's reach).

Marks as on the first page: **read**, **measured**, **ruled**, **proposed**.

**Ruled (owner, 2026-12-23):** settings that shape the output (provenance
detail, format, offline mode and the like) are recorded in the run record.
This widens the present rule, that a setting is listed when a `Reason` can
point at it (`core/run_settings.py`, module docstring).

**Measured** on a copy of `sampleproject-setuptools`: the run record is
byte-identical for the default, `detail = "full"`, `format = "comment"`,
`format = "annotation"`, no file headers, content types on, relationship
text on, and online, while the rest of the SBOM differs in each. Only
`max-dataset-hash-bytes` changed the record.

Recorded today (read, `RunSettings.written`): `dataset_hash_size`,
`model_extract_size`, `model_reader`, `reader_field_limit`,
`reader_model_limit`, `size_number_limit`; in a Hub run also
`hub_fetch_limit`, `hub_timeout`.

## State and decisions (4b)

**Built** 2026-12-23, branch `run-record-output-settings`, on 4a's. The names
and shapes are in `core/output_settings.py`; the one constructor is
`run_settings_of` (`core/run_route.py`), called by each generator with its
target kind of `core/inert_options.py`; `run_settings` left
`AssembleOptions`, and no builder has a default for it. The user's page is
the run record's (`docs/metadata-provenance-run-record.md`).

**Taken, owner to confirm** (each reversible before the tag):

- **2 a** the names and values of the table below, with content types as two
  settings (below), so 17. **2 b** the
  word asked for. **2 c** the environment is left out. **2 d** the merge's own
  record keeps the limits and `model_reader` only, so it no longer folds with a
  run's: a merged SBOM holds one more record than before.
- **A setting that cannot act on the route** is written as configured
  (`lock_file_use: on` for a wheel). An *optional* step (enrichment, content
  types, model usage scan, relationship descriptions, provenance scan) is
  `off` on a kind that never takes it, by the table of
  `core/inert_options.py`: `on` would claim a step that did not run.
- **An option dropped with "has no effect"** never reaches the record, on any
  surface, but `--offline` on a local model, below (`overrides_without`, `core/config_cascade.py`):
  `--no-extract-file-header` on a wheel leaves `on`, while the key in a
  `--config` file gives `off`. The alternative, recording dropped flags,
  would need each route to carry them on.
- **`id_registry`** is whether the route resolved a registry, so `off` for a
  Hub model, which uses none.
- **`download_size`** is the cap the fetch ran under, on the Git and PyPI
  routes too, where the fetch consumes the option before the SBOM is built.
- **Two settings for content types**: `content_type_detection` (`on`, `off`;
  off where the target never does it) and `content_type_detector` (`auto`,
  `magika`, `extension`), always the one in force. The detector also steers
  whether and how a dependency's authors file is fetched and typed, with
  detection off: with one setting, two SBOMs differed with equal records.
- **`--offline` on a local model** changes nothing but the record (measured:
  no reader of any format opens a connection, `enrich` on and a card naming a
  base model and datasets), and is recorded there, the one dropped option that
  is: no network is also what happened, and `on` would contradict the user. The
  `WARNING:` says "except in the run record". With a scan it acts. The
  `WARNING:` was false when a library caller's own `PitloomConfig` asked for
  the scan; it is no longer said then.
- **A size option takes at most 2^63-1**, refused (`option-invalid`,
  `config-invalid`) when the `PitloomConfig` is made or the file read: Python
  has no decimal text for a very long integer, so such a cap failed uncoded
  after the work. The record's own check has no bound: one of 20 digits made
  a merge refuse a run's own record.
- **An id of `scope` may hold non-ASCII letters**: `iri_segment` keeps them, so
  Pitloom wrote ids its own check refused (`run/1`'s `[ -~]`, for which no page
  gives a reason or a ruling). Controls, invisible and bidi characters,
  surrogates, private use and white space but U+0020 stay refused, by a fixed
  list the schema shares (`RUN_RECORD_ID_PATTERN`). **Open:** `iri_segment`
  also keeps the non-ASCII spaces (U+00A0, U+1680, U+2000 to U+200A, U+202F,
  U+205F, U+3000; macOS writes U+202F in the names of screenshots), so a name
  holding one still gives a record a merge does not adopt. Percent-encoding
  them there changes ids, so it goes with slice 13. A namespace
  over `RUN_RECORD_TEXT_MAX` (measured: a wheel name of 2100 characters) is not
  adopted either; open too.
- **`use_lockfile` with ready-made `project_metadata`** decides nothing and is
  not recorded: the record has the configuration's.
- **The `[fragment-invalid/provenance]` warning** "reaches none" is said only
  when *no* record of the fragment reaches a hashed element: a merged SBOM's
  own record reaches nothing by design, so merging it again warned each time.

**Left-out list, as code:** `tests/core/test_run_route.py` holds it with a
reason per field and flag; a new `PitloomConfig` field or a new flag of a
command that writes an SBOM fails there until it is on one side.

## Two pull requests

- **4a, the reader first** (Q5 C of step 9, gate RG-S3; needs nothing). Built.
  Measured before it: a fragment whose record has a setting this version does
  not know (`network_access` added by hand) lost the whole record, with
  `[fragment-invalid/provenance]`, and its files lost the hash default. After:
  the unknown setting is skipped with one `INFO:`, the record adopted, the
  setting kept in the merged record as written. A known name with a value of
  the wrong shape is still refused. Without 4a, a `main` between 4b and a
  fragment of an older `main` would drop records; with it first, 4b and every
  later name are additions.
- **4b, the names**: the table below, in one pull request, so that every
  golden SBOM changes once for it.

## The settings to add

F: a CLI flag; K: a `[tool.pitloom]` key (the hook reads it too); L: a
`PitloomConfig` field or a library argument; A: an input of the GitHub
Action (else through its `args`). The flag and the key are spelt alike
unless said. Names are proposed unless marked; question 2.

| Setting today | Surfaces | Name in the record | Values |
| --- | --- | --- | --- |
| `provenance.detail` | K, L | `provenance_detail` | `minimal`, `full` |
| `provenance.format` | K, L | `provenance_format` | `annotation`, `comment`, `both` |
| `offline` | F, K, L, A | `network_access` (ruled, step 5) | `on`, `off` (ruled) |
| `use-lockfile` | F, K, L, A | `lock_file_use` | `on`, `off` |
| `extract-file-header` | F, K, L, A | `file_header_read` | `on`, `off` |
| `content-type.enabled` | F, K, L, A | `content_type_detection` | `on`, `off` |
| `content-type.detector` | F, K, L, A | `content_type_detector` | `auto`, `magika`, `extension` |
| `enrich` | F, K, L, A | `local_enrichment` | `on`, `off` |
| `scan-model-usage` | F, K, L, A | `model_usage_scan` | `on`, `off` (never given is `off`) |
| `describe-relationship` | F, K, L | `relationship_description` | `on`, `off` (never given: what the route then does) |
| `provenance.preserve-source-metadata` | K, L | `source_metadata` | `auto`, `always`, `never` |
| `provenance.max-source-metadata-bytes` | F, K, L, A | `source_metadata_size` (proposed in step 8 Q8) | `unbounded` for the default 0; else `65536 B` |
| `max-download-bytes` | F, K, L | `download_size` (proposed in step 6) | `536870912 B` |
| `id-registry` | F, K, L, A | `id_registry` | `on`, `off`; never the path |
| `--allow-build`, `--no-build-isolation` | F, L, A | `project_build` | `off`, `isolated`, `environment` |
| `--provenance-scan` | F, L | `provenance_scan` | `on`, `off` |
| `--provenance-scan-timeout` | F, L | `provenance_scan_timeout`, only when the scan is on | `600 s` |

Corrected by the review: the default of `max-source-metadata-bytes` is 0,
"unlimited" (read, `docs/configuration-subtables.md:180`), not 65536;
`scan_model_usage` and `describe_relationship` are `bool | None` in the
configuration (`core/_config_types.py:204`, `:225`), so the record takes
the value in force, never a third word; `--trust-model-files` is recorded
already as `model_reader`.

Planned by other steps, in the same map: `hub_access`, `lock_file_size`,
`pypi_answer_size`, `authors_file_size`, `pypi_timeout`,
`authors_file_timeout` (ruled or listed there);
`read_dependency_license_files` (proposed, step 7).

Left out (proposed), with the reason: the `creation` keys, `creator`,
`--creation-tool` and `--no-creation-tool` (already in the creation
information); `pretty`, `sbom-basename`, `--sbom-filename`, `-o` (white
space or a file name); `update-id-registry` (writes another file);
`url-credentials` and accepted fingerprints (the SBOM is the same or not
written); `fragment.files` (their elements and records show);
`content-type.override` (slice 9 names the key on the file's own entry);
`provenance.schema` (one value, the marker says it);
`--provenance-kit-command`, `--config`, `--project-dir`, `--sbom` (a local
path); `--build-timeout`, `--allow-signed-wheel`, `-v`, `--debug`;
`--embed`, `--validate`, `--verify`, `--allow-mismatch`,
`--fail-on-mismatch`, `--no-merge` and `loom id`'s `--namespace` (the SBOM
of the run is the same, or the command writes none); the Action's `extras`,
`install`, `pitloom-version` and `python-version` (the environment, not a
setting: question 2 c).

**After** (drawn by hand; new entries only):

```json
"setting": {"network_access": "off", "provenance_detail": "minimal",
            "provenance_format": "both", "lock_file_use": "on", "...": ""}
```

## What is deterministic about it

- The record is a function of the settings in force and nothing else: no
  path, host name, user name, clock or environment variable; each value a
  closed word, an exact number with its unit (`seconds_text`, `<n> B`) or
  `fixed`; the keys in the order of RFC 8785, as today. So one
  configuration gives a byte-identical record on every OS and surface.
- **The word asked for, not what it resolved to** (proposed; question
  2 b): `content_type_detector: auto` on a machine with and without
  `magika` writes the same record; which detector ran is on each file's
  own claim (`technique`). The record says what the user set, the claims
  what happened.
- **A setting with no effect on the route** (`core/inert_options.py`:
  `--offline` for a local wheel) is written with what was in force, as
  the present rule says; the `WARNING:` for an inert option stays.
- The scan's time limit only with the scan, as the Hub's two (ruled for
  the Hub: "only Hub runs").
- The id of a record a merge moves is `Annotation-run-<16 hex>` of its
  statement (`_run_record_merge.py:225`): it changes with 4b for every
  merged SBOM, and again in slice 13.

## Every route passes its settings

Read: four builders take `run_settings: RunSettings | None = None` and fall
back to the defaults (`document.py:152`, `_document_deployed.py:280` and
`:325`, `_document_model.py:325` with `:484`, `_run_record.py:138` with
`:166`). Harmless for a limit nobody set; with 4b a route that forgets the
argument writes `provenance_detail: minimal` over a `full` SBOM, silently.
So 4b: one constructor from the resolved configuration
(`PitloomConfig.run_settings`, `core/_config_types.py:377`) plus the
per-run arguments that are not in it (`build_options`, the scan); the four
parameters lose their default; one test per target kind of
`core/inert_options.py` (project, sdist, wheel, environment, Git, Git
model, PyPI wheel, PyPI sdist, model file, Hub, enrich, enrich alone) and
for the hook, `loom.Run`, the embed path and the Action (its inputs become
flags: one case that an input reaches the record).

## Merges

- **Two records with different values** (measured with
  `dataset_hash_size` 1 and the default): both stay, each as its own record
  (`Annotation-run-1` and `Annotation-run-<16 hex>`) with its own scope; no line is
  said; none wins. Equal records fold into one, also the merge's own. With
  more settings fewer records fold, so a merged SBOM holds more of them,
  and slice 6b (an element in two scopes that differ leaves both) fires
  more often. Kept so (proposed).
- **The merge's own record** lists its defaults, which it did not use:
  ruled to stay (step 9, P2), for limits. With 4b it would also say
  `provenance_detail` and the like for a run that shaped nothing: question
  2 d.

## Files, tests, risks

- **Files:** `core/run_settings.py` (`setting_reason()` takes every name
  but `model_reader` for a limit: give it an explicit set of limits),
  `core/_config_types.py:377`, the four builders above,
  `_run_record_check.py` (value shapes; 4a), `scripts/claim_schemas/records.py`,
  `messages/fragments.py` (4a's line);
  `docs/metadata-provenance-run-record.md`, `docs/configuration-subtables.md`.
- **Tests that must fail without 4a:** a merge adopts a record with an unknown
  setting, says one `INFO:` for each record adopted (a fragment listed twice
  says it twice, as the `WARNING:` of a malformed one does), keeps the files'
  hash default; a known name with a wrong value is still refused.
- **Tests that must fail without 4b:** one parametrised case per setting:
  two runs that differ only in it have different run records (assert the
  SBOMs differ too, where the route can act on it); the same setting
  through flag, key, library, hook and Action input gives the same word;
  each route of the list above writes a non-default value it was given; a
  drift guard that every `PitloomConfig` field and every flag of the parent
  parser is either recorded or on the left-out list; two machines' worth of
  `auto` (the detector patched present and absent) give one record; a merge
  of two values keeps both; no path or credential in the record (a hostile
  registry path, a kit command with a newline).
- **Risks:** every golden SBOM changes once; `core/run_settings.py` (236
  lines) and `core/_config_types.py` (406) are near the soft limit, so the
  names go to a new module. The rest of 5.2 also plans `network_access`,
  and 8.3b `source_metadata_size`: 4b adds both, the others then only use
  them. Between 4b and 6a a `.pt2` SBOM says the size twice
  (`maxMetadataBytes` and the setting).
