---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: stand-ins, tool-made values, values with no entry

See also: [inventory.md](inventory.md) (the runs),
[questions.md](questions.md) (Q3, Q4, Q5, Q8),
[../method.md](../method.md) ("Stand-ins"),
[../value-strength.md](../value-strength.md) ("Classes", "What silence
means"), [../basis.md](../basis.md) ("Rules", rule 5),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
(the run-record defaults).

Counts are of the 71 main packages of the corpus run, counted by a
script from the SBOMs, unless marked "scratch" (one run of an input
made for this plan) or "read" (read in the code).

## Stand-ins and tool-made values on the main package

| Value | Where written | Seen | Recorded today | The mark the rulings give |
| --- | --- | --- | --- | --- |
| version `unknown` | `_document_main_package.py`, `build_main_package` (`metadata.version or "unknown"`). The same literal in `core/document.py` (line 168) is an input to the document id, not a written value | 18 of 71; scratch: a project with no version, PDM `source = "call"`, a wheel with no `METADATA` | no entry, no comment; no package URL is written for it | technique `stand-in-version`; then the value goes: "a version that no source gives is left absent" ([method.md](../method.md), "Stand-ins", ruled 2026-12-08). The owner's word is given (Q4, A): absent after PR 4.2 for the main package, after step 5 for dependencies |
| name `unknown` | `UNKNOWN_NAME`: `extract/wheel.py`, `extract/project/sdist.py` (two places), `_sdist_pyproject.py` | 0 of 71; scratch: a wheel with no `METADATA` (with `WARNING:` `dist-info-missing`) | no entry | technique `stand-in-name` |
| name `""` | `pyproject.py`, `_read_pyproject_fallback`: `ProjectMetadata(name="")` for a `pyproject.toml` with no `[project]` name | 1 of 71 (`pylock/pip-26.2.1-build-project`); exit 0, nothing on stderr | no entry; the document id is built from the empty name | none: `stand-in-name` is defined for the name `unknown` only. A fault at the reader, not a fifth stand-in: [pull-requests.md](pull-requests.md), "Left out" |
| root of an environment: name `deployed-environment`, version `0.0.0`, description `Deployed Python environment` | `extract/env.py`, `read_environment` | scratch: `loom env` | name and version: `Source: Pitloom generator \| Method: synthetic environment root`; the description: no entry | technique `stand-in-root`, no source (`Pitloom generator` is retired: [source.md](../source.md), "Rules", rule 5); the description is not named by the ruling (covered if the root as a whole is the stand-in; said with Q3) |
| package URL of that root, `pkg:pypi/deployed-environment@0.0.0` | the main-package builder: the name is "known" and the version is not `unknown` | scratch: `loom env` | no entry | none fits: the run-record default says a package URL is composed from the element's name and version, and here both are stand-ins. A fault, not a form: "Left out" |
| copyright `NOASSERTION` | `build_main_package` (`metadata.copyright_text or COPYRIGHT_NOASSERTION`) | 37 of 71 | no entry | none: the format's own word, not a stand-in (ruled, Q5) |
| package URL | `build_main_package`, `build_pypi_purl` | 53 of 71, none with an entry; the other 18 are the `unknown` versions | no entry | run-record default: `sbom-tool`, `synthesized`, `inferred`; technique proposed there `identifier-composition` (not ruled) |
| primary purpose `library` | `build_main_package`, a constant | 71 of 71 | no entry | run-record default; technique proposed there `type-default` (not ruled) |
| hash of the package (a Merkle root over the payload files) | `build_main_package`, `merkle_root` | 10 of 71 (9 in `projects`, 1 lock fixture) | no entry; the hash element's own comment says what it is | neither an entry nor a default in this step: the hash default holds for a file and an AI model only, and "a Merkle root is computed from other hashes, not from the package's bytes"; a package's hash gets its entry in the dependencies step ([flip.md](../wiring-step-2/flip.md), O-13). So these 10 stay without a record until step 5, whose plan has to name the main package's hash beside the dependencies' |
| SPDX id of the package | `generate_spdx_id`, or the id registry | 71 of 71 | no entry | none: an id is not a field of the claim model |
| creation time 1970 | `_fragments_envelope.py` | not on a main package | | `stand-in-created`; not this step |

Dependency packages, for scale only (step 5): version `unknown` on
229 of 774, none with an entry; copyright `NOASSERTION` on 724 of 774,
none with an entry.

No stand-in has a written form yet: the `StandIn` record exists in
`core/claim/_records.py` (field, technique, value, element), a claim
that carries a stand-in technique is refused (`technique-stand-in`,
`_check.py`), and the handover lists "no string or JSON form for the
stand-in" as still open. Ruled (owner, 2026-12-08, Q3): a map of its
own, `stand_ins`, in the `fields/2` statement.

## Fields under a run-record default

By the ruling of 2026-12-08 (measured page, "Ruled for steps 3 to 5: a
value the tool composes"): a
default describes a value that exists and has no entry.

| Field | Default | Main packages it covers here |
| --- | --- | --- |
| package URL | ruled; technique name proposed, not ruled | 53 |
| primary purpose | ruled; technique name proposed, not ruled | 71 |
| hash | none: the default does not hold for a package ([flip.md](../wiring-step-2/flip.md), O-13); an entry in step 5 | 0 of 10 |

Not under a default, by the same ruling: a stand-in, and "a field read
from a source whose entry is not written today (name, description,
home page: an entry in its area's step)". This is that step.

## Values with no entry today

A property of the main package that has a value and no entry for it.

| Property | With value | No entry | Where the value comes from | Covered by |
| --- | --- | --- | --- | --- |
| name | 71 | 1 (the `""` name) | the reader | the fault above |
| version | 71 | 18, all `unknown` | the builder's fallback | left absent after PR 4.2 (ruled, Q4) |
| description | 59 | 0 | the reader's `description` | has its entry |
| originator (`originatedBy`) | 50 | 0 by field: the entry is `authors` | one agent per author (`_main_authors.py`) | the `authors` entry; a fixed mapping in the user page (ruled, Q8) |
| download location | 40 | 40 by name: the entry is `urls`, for the whole table | the label `Source`, else `Homepage` | per-part entries; a fixed mapping in the user page (ruled, Q8) |
| home page | 32 | 32 by name, as above | the label `Homepage` | per-part entries; the same mapping |
| copyright text | 71 | 37, all `NOASSERTION` | the builder's fallback | stays, with no entry and no mark (ruled, Q5) |
| package URL | 53 | 53 | composed | run-record default |
| primary purpose | 71 | 71 | a constant | run-record default |
| hash | 10 | 10 | a Merkle root over the payload files | none in this step; an entry in step 5 (O-13) |
| supplier (`suppliedBy`) | 0 | | the first creator that is not a software agent (read) | none: the value is the SBOM author's own setting, a claim by `sbom-author` with source kind `config` or `caller`; no page says an entry is written for it. Not seen in a run, so listed in "Not checked" and not as a question |
| build time (`builtTime`) | 0 | | `--build-datetime` and the like (read) | none; as the supplier |

On a wheel (scratch, one hand-made wheel): the description, the home
page (`Home-page`) and the download location (`Project-URL: Source`)
have a value in the SBOM and no entry at all (the Python requirement
is read too, and is not in the SBOM); the wheel
reader writes five entries (name, version, licence, dependencies,
authors). "An entry in its area's step" covers them: the wheel reader
gets the missing entries in PR 4.2.

On an environment root (scratch): the description has no entry (above).

The other way round, entries with no property on the element: `readme`
(20 entries), `keywords` (21), `requires_python` (61), `dependencies`
(48), and every URL label but `Source` and `Homepage`. The value each
describes is read and not written to the main package (`dependencies`
goes to the dependency packages). Ruled (Q8, point 2): an entry is
about a value the SBOM holds, so the `readme`, `keywords` and
`requires_python` entries (102) and the entries of unused URL labels
are dropped in PR 4.2. The `dependencies` entry is read here as held
(by the dependency packages); step 5 decides its form.
