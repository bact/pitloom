---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 3 to 6: what was measured, what is ruled

See also: [wiring-step-2/content-facts.md](wiring-step-2/content-facts.md)
(the step plan and how the steps ship),
[wiring-step-2/flip.md](wiring-step-2/flip.md) (the change of output for
content facts).

Not built. This page holds the measurements taken on 2026-12-08 to
prepare the owner's questions for the areas after content facts, and the
rulings made from them. The numbers come from sub-agents that scanned
the syntax tree of the source and ran Pitloom offline on the
repository's fixtures; no number here was checked a second time, and no
route that needs the network was run.

## Step 3: model readers

Measured on 27 model fixtures (10 formats), 297 provenance entries.

| Finding | Number |
|---|---|
| Writing sites not yet converted | 71 (63 plain, 8 with a method word) |
| Entries with no method word (a plain read) | 237 of 297 |
| Method words written | 8 seen, 3 more in code; all have a row in the legacy mapping; none of class `read` needs a technique |
| Locations that are a key or a key path | 212 |
| Round-bracket qualifiers | 10 sites: 8 say how the value was read, 1 a part of the value (`(major version)`), 1 an address (`(bytes 6-7)`) |
| Square-bracket selectors | 2 sites (`layers[InputLayer]`, `layers[0]`) |
| Prose locations | about 9 sites (`keras_version attribute`) |
| Caps on one field that only warn | 11 sites |
| Whole model refused, listed as a stub with no reason | 19 raise sites |
| Fields with no entry at all | digest and package URL on all 27; ONNX type of model on 5 of 5 |

The golden test `tests/extract/ai_model/test_provenance_golden.py` pins
277 of the strings.

Ruled (owner, 2026-12-08): a way of reading that today sits in the
location text in brackets, where a tool read the source without running
it (`entire_model/data.pkl (fickling)`), becomes: the location without
the bracket, the method class `parsed`, and the tool in the `Tool` key
(`Tool: fickling <version>`). No technique of its own. `(header only)`
and `(unparsed)` are dropped: the location says what was read.

Ruled (owner, 2026-12-08): a location written as words becomes an
address in the notation of its format. A root attribute of an HDF5 file
is `/@keras_version`, not `keras_version attribute`; the version bytes
of a NumPy header are `header/version[bytes 6-7]`. A part of the value
(`(major version)`) goes to `Note`. The notation of each format is
listed in the user pages. Four of about nine such sites were read for
this ruling.

Ruled (owner, 2026-12-08): the fixed limits inside the model readers
(30 sites: 11 on one field, 19 on the whole model), which no flag
changes, get two reason words, `over-reader-field-limit` and
`over-reader-model-limit`. The run record lists the two settings
`reader-field-limit` and `reader-model-limit` with the value `fixed`.
The exact limit that was reached is written in the `Note` of that one
claim or source outcome (`Note: safetensors header, limit 16777216 B`),
only when it is reached. Not chosen: a `Limit` key, a setting per
limit, a name per kind of limit.

## Step 4: project metadata

Measured on 33 project packages (34 projects run; two gave no SBOM),
215 provenance entries.

| Finding | Number |
|---|---|
| Entries with a method word | 24 of 215 |
| Method words of class `read` with no technique | `flit_dynamic_metadata` (2 entries), `pdm_dynamic_version` (2; variants `scm` and `file`) |
| Source labels with no kind in the mapping | `LICENSE`, `LICENSE.md`, `LICENSE.txt` (15 entries), a `__about__.py` path (1) |
| Locations naming several keys at once | 6 sites (`tool.poetry.homepage/repository/documentation`) |
| Version written as `unknown` | 1 of 33, with no entry |
| Copyright written as `NOASSERTION`, no entry | 26 of 33 |
| Fields with no entry at all | primary purpose 33 of 33, package URL 32 of 32, hashes 11 of 11 |
| Conflicts recorded | 3 version, 1 `requires_python`, 4 licence |

The environment root writes `Method: synthetic environment root`, which
the legacy lookup does not find (the row is `synthetic`).

## Step 5: dependencies

Measured on 147 dependency packages, 368 provenance entries. The
measurement rests mostly on `poetry.lock` (43 entries); `uv.lock` gave
1, `Pipfile.lock` and `requirements.txt` none. A second measurement
with one working project per lock format follows the table.

| Finding | Number |
|---|---|
| `resolved_lockfile` (class `read`, no technique) | 44 entries, from 6 lock readers |
| `pinned_requirements` | written for a requirements file; 0 in the corpus |
| Version entries that are a free-text note only | 42 (`Version resolved: Project lock file`, `... Build-time environment`) |
| An exact `==` pin from a requirement | writes no entry |
| Version written as `unknown` | 17 of 147, no entry (measured); the unpinned PyPI lookup runs for exactly these, and nothing marks "latest" (read from the code: the run was offline) |
| Fields with no entry at all | name 147 of 147, package URL 147, copyright 147, hashes 60 of 60, version 105 |
| Silent gaps | lookups skipped by `--offline` (no log line), a lookup that fails or times out, an absent lock file |

Most of this step adds records that do not exist; little is conversion.

### One project per lock format

A second measurement (2026-12-08, one sub-agent, offline, not checked a
second time): one synthetic project per format, each with three direct
and two transitive dependencies, run with the Annotation form at detail
`full`. The source types a reader skips, and what an online run adds,
were read from the code and not run.

| Finding | Result |
|---|---|
| Reader order, first usable wins | `pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt` |
| Shape of the output | the same for the five lock formats; only the source label differs |
| Method words | `resolved_lockfile` (five lock formats), `pinned_requirements` (`requirements.txt`); both have a row in the legacy mapping (kinds `lock-file`, `pin-file`) |
| What a lock gives | name, exact version, one SHA-256 per package |
| What is read from no lock | other hash algorithms, index or source address, markers, extras, groups, the lock's own graph edges |
| Hashes in `verifiedUsing` | 5 of 5 for each lock format, none with an entry; `requirements.txt` gives none (a line with `--hash` makes the whole file refused) |
| Direct and transitive | the same relationship (`dependsOn`, scope runtime, from the project); they differ only in their entries |
| Entry of a direct dependency | source `pyproject.toml` with its location, the range as a free-text note, a note `Version resolved: Project lock file` |
| Entry of a transitive dependency | source the lock file, a note `name==pin`, no `version` entry |
| Locked version outside the declared range | a warning, the lock wins, a conflict Annotation with both candidates |
| In `pyproject.toml`, not in the lock | silent; version `unknown`, no entry, no hash |
| In the lock, not in `pyproject.toml` | silent; listed as a transitive dependency |
| A marker that is false here | not evaluated; the dependency is listed |
| Two lock files in one folder | the first in the order is read; the other is not mentioned, except `poetry.lock` already read through `[tool.poetry]` (`Note: supersedes poetry.lock`) |

The note texts (`Version resolved: ...`, `supersedes ...`) and the key
`declared_constraint` have no row in the legacy mapping.

## Step 6: Hub, Git and PyPI

Read from the code; nothing run over the network.

| Finding | Number |
|---|---|
| Hub writing sites not yet converted | about 19, of which 12 have no test that pins the exact string |
| Git route | writes no provenance in `extract/remote` |
| Rows of class `read` with no technique | `repository_owner`, the Hub's stated tensor count, `hub_dataset_id` (location variant) |
| Entries that name several sources at once | 2 (`hub API / model card / tokenizer_config.json`) |
| Hub request that fails (timeout, 403, 429, bad response) | a warning; the element lacks author, revision, tags and licence, with no trace in the SBOM |
| An id not found, and any Git or PyPI failure | ends the run; no SBOM |

## What a sweep for these steps must read

The content sweep reads digests, sizes and counts only. For these steps
it must read every provenance key of an element (method, location,
source), the fields that have no entry, the conflict Annotations and
the stand-in values, and its corpus needs a project per lock format, a
Flit and a PDM project, an installed-metadata run and an offline run.
