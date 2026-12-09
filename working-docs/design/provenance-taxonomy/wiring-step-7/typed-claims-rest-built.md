---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the rest of the typed claims, as built

See also: [typed-claims-built.md](typed-claims-built.md) (the first
pull request, and the
[questions open for the owner](typed-claims-built.md#open-questions-for-the-owner)),
[licences.md](licences.md) (the plan: PR 7.0 and PR 7.1),
[writers.md](writers.md) (W1 to W21),
[agreement-conflict.md](agreement-conflict.md) (`agrees`, Q7).

Status (2026-12-09): built in one pull request, not merged. It ends
the output-neutral half of step 7 except for what
[Not built](#not-built) lists. No output changes on the surfaces
compared, by run, [below](#the-proof-run).

## What was built

### The writers

Each builds a claim and prints today's string through
`legacy_licence_entry`, as the first pull request's writers do.

| Writer | Where | Claim | Today's entry |
| --- | --- | --- | --- |
| W1 | `pyproject_licence_entry` of `_pyproject_fields.py` | originator, declared, read; `manifest`, location `project.license` | `Source: pyproject.toml \| Field: project.license` |
| W4 | `_licence_origin`, `_stated_origin` of `hatchling.py` | as W1 to W3, the kind `build-backend`, the label `Hatchling build backend`; a `file` table at `project.license.file`, matched | `Source: Hatchling build backend \| Field: project.<key>` |
| W5 | `poetry.py`, through `pyproject_licence_entry` | as W1, location `tool.poetry.license` | `Source: pyproject.toml \| Field: tool.poetry.license` |
| W7, a file | `core_metadata_license_with_source` of the new `extract/_core_metadata_license.py`, from `sdist.py`, `wheel.py`, `installed.py` | originator, declared, read; `core-metadata`; label the file (`PKG-INFO`, `METADATA`), container the archive or the metadata folder, location the header picked (`License-Expression`, `License`, `Classifier`) | `Source: <legacy label> \| File: <legacy container>`, and `\| Field: Classifier` for a classifier |
| W7, a dependency | the same function, from `deps_installed.py` with `dependency_licence_origin` of `deps_originator.py` | originator, declared, read; `Package`; the source of the dependency's authors claim (label `installed metadata` or `deployed package metadata`, kind `environment`), location the header picked | `Source: <label> \| Package: <name>`, and `\| Field: Classifier` |
| W13 | `_emit_file_license_relationship` of `_document_files.py` | originator, declared, read; `package-file`, label the file, location `SPDX-License-Identifier` | `Source: <file> \| Field: SPDX-License-Identifier` |
| W21 | `_sdist_pyproject.py` | as W1 to W3, container the archive | as W1 to W3: the manifest alone |

W6 (setuptools) was typed already when this started: `SetupOption.claim`
of the step 4 pull request, printed by the writer of every setuptools
option. Nothing changed there; a test holds its entry equal to the
licence printer's.

One helper per pattern: `pyproject_licence_origin` and
`pyproject_licence_entry` (W1, W2, W3, W5, W21),
`core_metadata_licence_origin` (the three files of W7),
`dependency_licence_origin` (a dependency), `_licence_origin` (the
hook), `file_origin` (W13, as W8 and W9).

One legacy row was added (`core/claim/_legacy.py`):
`licenseid_detection` with kind `build-backend` (originator, declared,
matched), for the hook's `text` or `file` table.

### `Claim.agrees` (PR 7.0, item 4)

`Claim.agrees` is a tuple of `Agreeing` (`source`, `kind`, `asserter`,
`basis`, `method`, `technique`, `tool`: the key names of Q7). In
`core/claim/_agrees.py`:

- the claim string writes `Agrees: <source>` after `Basis`; several
  sources are joined by `, `;
- the record holds a list `agrees` of objects with the keys that are
  set; `parse_claim_record` reads it and reports a list that is no
  array or empty, an item that is no object or has no `source`, an
  unknown key, a value that is no string or outside its closed list;
- `claim_problems` checks each entry: R1 (closed lists, a kebab-case
  technique) and a source that is not empty;
- the credential scan reads each value of an entry
  (`export/_spdx3_credentials/_find.py`).

No writer sets `agrees` yet: writing it is an output change (PR 7.3).
Two limits, both [questions](typed-claims-built.md#open-questions-for-the-owner):
the string gives back one entry whose label is the whole text of the
key, with no other facet; and the `fields/2` record of a run is made
from the string today, so the other facets of an entry reach a record
only once a writer hands the claim itself to the encoder.

### The sweep (PR 7.0, item 5)

`scripts/licence_sweep`, of the four points of the plan:

1. the stderr lines of each run as records: found built already (the
   `target` record holds every `INFO:`, `WARNING:` and `ERROR:` line,
   compared as `stderr line changed`); nothing changed;
2. a byte comparison of each SBOM: built. The `target` record holds
   `sbom_sha256`, the digest of the document with its machine paths
   masked; a difference is the move `sbom bytes changed`;
3. the corpus: built. Each project folder of `real-world-extras` and
   `real-world-locks` is a target (`extras:<backend>/<name>`,
   `locks:<format>/<name>`), copied out first;
4. the `fields/2` statement and a list of claims under one field: not
   built; the plan places it with PR 7.3.

### One helper for "tool name and version"

`pitloom.core.installed_tool` is the one lookup
(`installed_version`, kept once read) and the one writer
(`installed_tool`, `versioned_tool`): `<name>==<version>`, or the name
alone when the version cannot be read. `extract/_licenseid_tool.py`
keeps what is LicenseID's own (`with_tool`, `names_version`) and calls
it. What "cannot be read" means is the set of the first pull request:
`PackageNotFoundError`, `UnicodeDecodeError`, `KeyError`, `OSError`,
and a lookup that gives no text. For the PyTorch reader (fickling)
that is wider than before: it caught `PackageNotFoundError` alone, so
an `OSError` of the lookup ended the read, and a lookup that gave
`None` wrote `fickling==None`; both now write `Tool: fickling`. Its
version is now kept once read.

The owner ruled the space form `<name> <version>` for the output
change. It is not applied here: both callers write the `==` form, the
same bytes as before.

## Not built

| What | Why |
| --- | --- |
| W18, W19 (a Hub dataset's licence) | another open pull request rewrites the Hub dataset code under `extract/remote/`; left as it is |
| W14 (`attach_main_package_license` of `deps_license.py`) | two default literals with no source of their own: no claim to build without inventing one |
| W12, W15, W16, W17 | steps 6 and 3, not this step's; `classifier_provenance` stays for W12, and a test holds it equal to the claim route |
| a stable order of the candidates passed over; the stated value compared with the members of an expression by canonical id (PR 7.0, item 3) | both are in the conflict part of the typed modules, which nothing wired reads: they go with the reading (PR 7.2), where a test can show them |
| point 4 of the sweep | above |
| a writer that sets `agrees`; the facets printed | PR 7.3 |

## Where the plan and the code differ

1. The hook (W4). [writers.md](writers.md) gives it the facets of W1 to
   W3; its source here is of the kind `build-backend`, as the hook's
   other fields have been since step 4, and its claim carries no
   Hatchling `Tool` (theirs do).
2. A dependency's licence (W7). [writers.md](writers.md) gives W7 the
   kind `core-metadata` with the archive as container; a dependency's
   record is named as its authors claim names it (kind `environment`,
   no container).
3. A header present and blank (`License:`) is the file's claim with no
   location: no header was picked. Only the metadata-folder reader
   records it; the archive readers record nothing, as before.
4. A manifest read from an sdist (W21, and W2 and W3 there): the claim
   names the archive as its container; today's entry names the
   manifest alone, so the form holds the label.
5. `agrees` is checked for its own shape only. Which claim may stand
   and which source may agree ([agreement-conflict.md](agreement-conflict.md))
   is the reading's to decide (PR 7.2).

## The proof, run

`main` at `a4b5c84` (`git archive origin/main`) and the tree,
`PYTHONPATH` naming each (`pitloom.__file__` of each library run named
its own tree), `SOURCE_DATE_EPOCH=1767225600`, offline, the three
configurations of the first pull request (`annotation` with `full`,
`comment` with `full`, `both` with `minimal`), the same copies of the
inputs for both trees, made outside the checkout, none built or
installed. LicenseID 0.10.1, licence list 3.29.0, Python 3.13.18,
Linux. A pair is one input in one configuration on both trees; equal
means the same SBOM bytes, stdout, stderr and exit code.

Inputs: the 21 folders of `tests/fixtures/projects`, the 21 sdists of
`real-world-projects`, the 9 folders of `real-world-extras`, the 22 of
`real-world-locks`; written by hand, 43 scratch projects, 34 scratch
sdists (23 with a `PKG-INFO` alone, 11 with a `pyproject.toml`) and 23
scratch wheels, one per boundary (no licence, an empty one, a
placeholder, a placeholder beside a classifier, a deprecated id,
`WITH`, `AND`, `OR`, a `file` table matched, not matched, missing,
empty, of several texts, not UTF-8; a tagged source file; the
distributions of the environment as dependencies); and the environment
itself (142 distributions).

Pairs: 1,218 (CLI `project` 555, library `generate_project_sbom` 450,
CLI `wheel` 138, library wheel read 69, CLI `env` 3, library
environment 3). Result: all 1,218 equal, on the
code of this pull request; 1,194 wrote an SBOM on both trees and 24
ended in the same error on both; the inputs were unchanged afterwards.

Not compared by a run of both trees: the Hatchling hook (no build was
run; its in-process tests read Hatchling's own metadata of a project,
`test_licence_route_strings.py`), CLI `model`, `merge`, `embed-wheel`,
the GitHub Action, a Git URL, a PyPI URL, a Hub model, `--allow-build`,
a lock file read online.

The extended sweep was run on a copy of the corpus that holds the
named fixture folders only (`projects`, the three `real-world-*`,
`license-texts`, one model file): 121 targets (119 with an
SBOM on both trees), 1,144 records per tree, the two record files
byte-identical, 0 moves.

### The tests

- `tests/extract/project/test_licence_route_strings.py` (99 tests) and
  `tests/assemble/test_licence_entry_strings.py` (44) hold the entries
  as literal strings through public readers only: both pass unchanged
  on the base tree and on this one.
- `test_licence_route_claims.py` and
  `tests/assemble/test_licence_writer_claims.py` read each claim where
  the real writer hands it to the printer, and check it against
  `claim_problems`.
- Drift guards: the licence writer and the writer of the other fields
  name one source (manifest, hook); the licence entry of a
  Core-Metadata file equals the dependencies entry and, for a
  classifier, `classifier_provenance`; a setuptools option's entry
  equals the licence printer's; the string front equals the hook's
  claim route.
- Every literal-string test of `main` passes unchanged, with two
  exceptions, both of the tool helper:
  `test_pytorch_tool.py` (an `OSError` of the lookup is now the name
  alone; a `ValueError` is still raised) and
  `tests/core/test_installed_tool.py` (rewritten for the one helper).

## Found beside the work, not fixed

1. A `file` table whose file is not UTF-8 ends the Hatchling hook with
   a bare `UnicodeDecodeError` (raised by Hatchling's own read of the
   file; `metadata_from_hatchling` catches `OSError` alone). The CLI
   route says `not valid [project] metadata` for the same project.
2. `N/A` in a `text` table is kept as the licence when a classifier
   stands beside it; `UNKNOWN` gives way to the classifier.
3. `{text = ""}` leaves an entry `Field: project.license` with no
   licence on the manifest route and none on the hook (the known bug of
   the empty table).
4. A third writer of "tool name and version": `backend_tool` of
   `core/field_origin.py` writes `<name> <version>` and catches nothing
   of the lookup.
5. `flake8` fails on `main` in
   `scripts/manual_cli_checks/_order_invariants.py` (known).
6. `pylint` reports `E1101` in
   `tests/extract/scanner/test_scanner_project.py`, on `main` as here.
