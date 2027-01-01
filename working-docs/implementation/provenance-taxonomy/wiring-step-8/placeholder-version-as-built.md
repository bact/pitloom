---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: a placeholder version, as built (Q15)

See also: [pull-requests.md](../../../design/provenance-taxonomy/wiring-step-8/pull-requests.md) (the step's pull
requests; this page was its section "Q15 C as built"),
[questions-14-to-16.md](../../../design/provenance-taxonomy/wiring-step-8/questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled)
(the ruling), [value-strength.md](../../../design/provenance-taxonomy/value-strength.md) (the table of
placeholder words).

Built 2026-12-09, output-changing (ruling and scope:
[step 8 Q15](../../../design/provenance-taxonomy/wiring-step-8/questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled)).
A reader of a project's version takes `UNKNOWN` as not stated
(`stated_version`, `core/placeholder_words.py`); neither conflict site
changed: the word no longer reaches them. Hand-made projects, never
built, `loom project --offline --creation-datetime
2026-01-01T00:00:00Z`; the same with `[tool.pitloom.provenance]
detail = "full"`, `format = "both"` (no row differs):

| Project | `main`: version; `conflict/1` | head: version; `conflict/1` | `WARNING:` lines |
| --- | --- | --- | --- |
| `setup.py` `UNKNOWN`, `setup.cfg` `1.0.0` | `UNKNOWN`; `UNKNOWN`, `1.0.0` | `1.0.0`; none | 1 -> 0 |
| `setup.py` `1.0.0`, `setup.cfg` `UNKNOWN` | `1.0.0`; `1.0.0`, `UNKNOWN` | `1.0.0`; none | 1 -> 0 |
| `setup.py` `UNKNOWN` alone | `UNKNOWN` (PURL `@UNKNOWN`); none | none, no PURL, no claim; none | 0 -> 0 |
| both `UNKNOWN` | `UNKNOWN`; none | none; none | 0 -> 0 |
| `setup.cfg` `1.0.0`, `.egg-info` `UNKNOWN` | `1.0.0`; `1.0.0`, `UNKNOWN` | `1.0.0`; none | 1 -> 0 |
| `setup.py` `UNKNOWN`, `setup.cfg` `1.0.0`, `.egg-info` `2.0.0` | `UNKNOWN`; `UNKNOWN`, `1.0.0`, `2.0.0` | `1.0.0`; `1.0.0`, `2.0.0` | 2 -> 1 |
| `setup.py` `0.0.0`, `setup.cfg` `UNKNOWN` | `0.0.0`; `0.0.0`, `UNKNOWN` | `0.0.0`; none | 1 -> 0 |
| `setup.py` `unknown`, `setup.cfg` `1.0.0` | `unknown`; `unknown`, `1.0.0` | unchanged | 1 -> 1 |

A version written or gone also changes the document's id. This table
is of the first build, silent; since the ruling "A" on Q15 a and b the
rows "alone" and "both" also print one `INFO:`
(`project-version-missing`): the table of the wheel round below.

Found on `main` (859c922e), not built (step 8 Q15's page): the PURL and the document id
compare a version with Pitloom's own stand-in spelling `unknown`
exactly (`assemble/spdx3/_document_main_package.py:166`,
`core/models.py:74`; the id: `core/document.py:170`, `version or
"unknown"`), not with PEP 440. Measured (`setup.py` alone):

| `version=` | `software_packageVersion` | PURL | document id |
| --- | --- | --- | --- |
| `'0.0.0'` | `0.0.0` | `pkg:pypi/p@0.0.0` | its own |
| `'unknown'` | `unknown` | none | the no-version id |
| `'UNKNOWN'` | `UNKNOWN` | `pkg:pypi/p@UNKNOWN` | its own |
| none | none | none | the no-version id |

So on `main` a source's `unknown` is half read as Pitloom's stand-in,
and `UNKNOWN`, no PEP 440 version, gets a PURL. With Q15 C `UNKNOWN`
now gives the last row; `unknown` is unchanged.

Wheel round (ruling "A" on Q15 a and b, 2026-12-09), hand-made inputs
(never built), `main` 859c922e -> the tree, `--offline`; version, PURL,
stderr codes. `main` wrote `UNKNOWN` and `pkg:pypi/p@UNKNOWN` in every
"UNKNOWN" row, also beside a real version except `setup.cfg` +
`setup.py` and `.dist-info` + `setup.cfg` (`metadata-conflict` there):

| Input | Tree: version, PURL | Tree: stderr |
| --- | --- | --- |
| `setup.py` / `setup.cfg` / `[tool.poetry]` / sdist `PKG-INFO` / wheel `METADATA` / `.dist-info`, each `UNKNOWN` alone | none, none | one `INFO` `project-version-missing` |
| `setup.py` `UNKNOWN` + `setup.cfg` `1.0.0` (and the mirror) | `1.0.0`, `@1.0.0` | none (main: `metadata-conflict`) |
| `[tool.poetry]` `UNKNOWN` + `.dist-info` `1.0.0` | `1.0.0`, `@1.0.0` | none (main: `metadata-conflict`) |
| sdist `PKG-INFO` `UNKNOWN` + `[project]` `1.0.0` | `1.0.0`, `@1.0.0` | `INFO` `wheel-name-conflict/sdist`: the archive's file name, not `p-1.0.0.tar.gz`, now differs from the name its metadata gives |
| `.dist-info` `UNKNOWN` + `setup.cfg` `1.0.0` | `1.0.0`, `@1.0.0` | none (main: `metadata-conflict`) |
| wheel `METADATA` `1.0` (control) | `1.0`, `@1.0` | none, as main |

Proof, `main` at 51f218ee against the tree, offline: `content_sweep`
151 runs, no difference, no input lost a record;
`content_sweep --project` 78 inputs, 312 runs (8 the two allow-listed
failures, on both sides), no difference (status 2 from the
base-coverage check of the classes of PR 4.2, as in 8.1a). No input of
either corpus states `UNKNOWN` as a version: the table above is the
only evidence of the change. Each new regression test fails on `main`.


Proof of the wheel round, `main` at 2cda4bf2 against the tree, offline:
`content_sweep` 155 runs, 0 changes, 0 files different, no input lost a
record; `content_sweep --project` 79 inputs, 316 runs, 0 differences
(status 2 from the same base-coverage check); `--same-tree` control 155
runs, 0 files different. `verify-wheel` on a wheel whose `METADATA`
states `UNKNOWN`: the same code (`wheel-sbom-unusable`), `WARNING`
level, `STATUS=ok` and exit status on `main` and the tree. The text is
the same for an SBOM stating `UNKNOWN` (made by `main`): "the wheel's
METADATA version 'UNKNOWN' is not a PEP 440 version". For an SBOM
stating no version (made by the tree) it differs: `main` says "the
SBOM's subject states none", the tree "the wheel's METADATA version
'UNKNOWN' is not a PEP 440 version" (`compare_name_version` names the
wheel's word first). The new tests fail on the previous head 404c5b37 (the surface file does not
import there; the gap case `sbom_version=None` fails by itself).
Manual checks (offline) `1,2,18,S1,M/project/*`, the wheel and embed
set: 228 pass, 16 skip (need the network).

The `INFO:` line is said once per process (`log_once`): a second
library call in the same process for the same file prints nothing.

The embedded SBOM's default name (step 8 Q15 c, closed: A, as
built; question 10 of
[questions.md](../../../design/provenance-taxonomy/steps-8-and-9-remaining/questions.md)):
`_derive_wheel_sbom_filename` (`src/pitloom/_embed_wheel.py:110`) writes
`<name>-<version>.spdx3.json` when it has a name and a version, else
the `.dist-info` folder's name (`:116`). `loom wheel --embed` and
`embed-wheel` pass it the identity the reader already read
(`wheel_identity`, `src/pitloom/extract/wheel.py:188`: the version only
when a claim was made), so the reader is not run twice and does not
warn twice; a version of `UNKNOWN` is none there, and the folder's name
is used. They differ only when the folder and `METADATA` disagree:
`p-1.0.0.dist-info` with `Version: UNKNOWN` gives `p-1.0.0.spdx3.json`
(`main`: `p-UNKNOWN.spdx3.json`). Pinned by
`test_embed_wheel_names_the_sbom_from_the_folder` (as built).
