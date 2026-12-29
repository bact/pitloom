---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the pull requests and their proof

See also: [dependencies.md](dependencies.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md) (what
each becomes), [questions.md](questions.md) (what 5.2 waits for),
[../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)
(the same pattern one step earlier, and PR 4.1, being built),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool).

After PR 694 (2026-12-09) the two-argument printer named `claim_entry`
on this page is `legacy_claim_entry(claim, form)`; `claim_entry(claim)`
prints the claim form of an area flipped.

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## In order

| PR | Content | Output | Waits for |
| --- | --- | --- | --- |
| 5.0 | the sweep learns to read dependency packages, relationships and the run record; corpus cases; every dependency case run with `--offline`; a pinned environment | none | nothing |
| 5.1 | typed claims at the sites through `claim_entry`, printed as today's strings; `claim_entry` learns to print `Package` and a note | none | PR 4.1 merged (shared files, below) |
| 5.2 | dependency entries in the claim form; the version `unknown` goes; hash entries; the `declared_constraint` entry goes; source outcomes of lookups and lock files; `network_access` and the new settings; renamed fields; docs, skills, tests, CHANGELOG, format-gap ledger | changes | nothing open in questions.md (all eight ruled 2026-12-09); the proposed names registered; PR 4.2 merged |

No release from `main` in between, as for every step.

The proof of 5.0: it changes no file under `src/`, so the sweep's run of
`main` against `main` (the same tree twice) reports `changes=0
lost_inputs=0` over the new cases, and its new readers report on that
run the numbers this plan counted by its own scripts (774 dependency
packages and 1946 entries on the corpus, 174 and 350 on the pinned
environment, every entry given a site), within what the pinned
environment changes; plus the sweep's own unit tests for each new reader.

## PR 5.1: the conversion that changes no output

Status (2026-12-09): built, merged (#693). `LegacyForm` gained `note`;
`claim_entry` prints `Package` (the claim's, after `File`) and `Note`
(the form's, after `Value`). Sites converted, in the order below: D1
(`lock_claim` in `core/lock_origin.py`; `lock_provenance` prints it, so
every D3 copy of D1 follows), D7 (`dependency_author_claim` in
`deps_originator.py`, called by `deps_installed.py` and `deps.py`;
`package_provenance_source` unchanged, still the licence's), D9 and D11
(`package_claim`, `package_entry` and `tree_claim` in `extract/env.py`).
`split_claim` moved to `core/field_origin.py`, shared with
`_setuptools_claims.py`. Left as planned: D2 to D6, D8, D10, every
licence entry; H1 to H4 not built (row 5 left to 5.2). No technique
registered: ~~`installed-version` and `dependency-tree` are still
proposed, so the claims carry none~~ (superseded 2026-12-09: 5.2
writes `environment-inspection` and `installed-requirement-match`;
`dependency-tree` is not registered).
The proof, run: the offline CLI on the 73 inputs, scratch `s1`, `s1b`,
`s2`, the wheel `s4` and `loom env`, both formats, `detail = "full"`,
`SOURCE_DATE_EPOCH=1767225600`, on `main` (`de82e29d`) and this tree:
156 pairs, no difference in SBOM bytes, stderr, stdout (the output
path apart) or exit code; per tree D1 19 (one `pinned_requirements`,
one with the supersedes note), D3 copies of D1 360, D7 343 (173
`installed metadata`, 170 `deployed package metadata`; 30 split), D9
174, D11 1. D7's `PyPI JSON API` label is held by unit tests (offline
runs do not reach it).

Facets deferred to 5.2, each needing an output change or a model change:

| Site | Planned facet | Why not in 5.1 |
| --- | --- | --- |
| D1 | the note on the claim | printed from the form, as row 1 says; the claim holds it when the claim form is printed |
| D7 | the header as location (`Author-email`, ...) | the reader returns pairs, not headers, and one pair can come from two headers (a location list: model change, as step 4's P9) |
| D7, PyPI with no version | `Package: <name>==<release>`, `Rule: latest` | needs `info.version` read (left out of step 5) and prints new text |
| D9 | label `pipdeptree`; `Package: <name>`; `Tool: pipdeptree <version>`; two claims (name; version `sbom-tool`, `measured`, `derived`, ~~`installed-version`~~ `environment-inspection`) | each prints a changed or new segment; pipdeptree's version is not read; one entry today; the technique is not registered. The 5.1 claim has the name's facets |
| D9, R2, R3, the tree | the edge claim on each package, field ~~`dependencies`~~ `dependency` (Q1, ruled A; singular by the naming ruling): `pipdeptree`, `environment`, `sbom-tool`, `Tool: pipdeptree <version>`; R2, a package another requires: ~~`measured`, `derived`, `dependency-tree`~~ `matched`, `installed-requirement-match`, `detected`; R3, a package under the root: plain `derived`, `measured`, no technique (R-b, 2026-12-09; a word OPEN for step 9) ([claims.md](claims.md), the D9 tree row) | built in 5.2 |
| D11 | technique ~~`dependency-tree`~~ none (R-b: plain `derived`, OPEN for step 9); `Tool`; the claim's place | built in 5.2: the root's `dependency` is a claim (`sbom-tool`, `derived`, `measured`, `Tool: pipdeptree <version>`), the same as a package under the root. In 5.1 `tree_claim` was printed on the root in today's form |

`claim_entry` prints `Package` after `File` and before `Field`
(`tests/core/test_legacy_entry.py` pins it); no entry of today has both,
so the order is this PR's choice and 5.2 may revisit it.

Where the pages and the code disagreed, found while building 5.1:

| Point | Pages | Code (run or read) | Right side |
| --- | --- | --- | --- |
| Why D5 stays a string | "`claim_entry` cannot print a claim with no source" (this page before 5.1, now corrected); [claims.md](claims.md) gives D5's lock case a source | today's D5 string has no `Source` segment; a claim with a source would print one | the code: the reason is the missing segment, not a missing source ([claims.md](claims.md) corrected) |
| D9 | two claims, name (`originator`) and version (`sbom-tool`, `measured`) | one `package` entry | both, for different times: one entry until 5.2 splits it (Q8); the 5.1 claim carries the name's facets |
| `Package` on D9 | [claims.md](claims.md) gives the name claim `Package: <name>` | today's string has no `Package` | the page, for 5.2; in 5.1 the claim has none, else the output changes |
| D1's note | row 1: from the form; examples (b) and (h): on the claim | built from the form | both: the form in 5.1, the claim at 5.2 |
| D7 installed count | [inventory.md](inventory.md): 167 corpus + 7 scratch (macOS, Python 3.10.19, run at `5b267982`) | 167 corpus + 6 scratch (macOS, Python 3.10.19, the repository's `.venv`, at `de82e29d`) | neither: the corpus agrees; the scratch inputs were rebuilt from their description and the count depends on the installed versions (inventory.md, note under the site table) |

Each writer builds a `Claim` and prints it through
`claim_entry(claim, LegacyForm(method, field, evidence, note))`
(`src/pitloom/core/legacy_entry.py`; `note` added by 5.1, and
`PLAIN_FORM` for an entry with none of the four). Order, smallest risk
first:

| # | Sites | Why here |
| --- | --- | --- |
| 1 | `core/legacy_entry.py`: print `Package` from the claim, and a `Note` from the form (a new `LegacyForm` member) | D1 (`Note: supersedes ...`) and D7 (`Package`) cannot be printed today ([claims.md](claims.md), "The legacy lookup"); the shared helper that PR 4.1 also extends |
| 2 | D1, `core/lock_origin.py`, `lock_provenance`, from `LockOrigin` | one function, 17 + 2 entries and every lock-only package's D3 copy (326 + 34); `lock_seed_text` stays as it is: an id input, frozen (until slice 13) |
| 3 | D7, `deps_originator.py`, `_emit_originator_provenance` (built: a new `dependency_author_claim`, called by `deps_installed.py` and `deps.py` in place of `package_provenance_source`) | 167 + 170 + 7 entries; three labels from two callers. `package_provenance_source` is left unchanged for the licence code (`_enrich_from_installed`, `deps.py` `_enrich_from_pypi`), which step 7 owns |
| 4 | D9 and D11, `_document_deployed.py` and `extract/env.py` | `loom env` only; D11 is a line of step 4's P16, which PR 4.1 also touches (merge point) |
| 5 | the hash sites H1 to H4 | no entry today and none in 5.1: the claims are built and not printed, so that 5.2 only switches the printing (or left to 5.2, to keep 5.1 smaller) |

Left as strings in 5.1, since today's string has no `Source` (and
`claim_entry` refuses a claim with no source): D4, D5, D8, D10. D2 and D3's `Unknown source` default stay as
they are until 5.2 removes them. D3 is a copy, converted where its
string is made (D1 here; step 4's P7, P9, P10, P14, P15 in PR 4.1).

What stays a plain string between reader and encoders in 5.1, as in
4.1: `ProjectMetadata.provenance` (`locked_dependencies`), the
`dep_provenance` string copied onto each dependency, the `source` text
of a conflict candidate, every licence entry.

## PR 5.2: the output change

Status (2026-12-09): the first part merged (#721); the rest waits
(below). Built: the claim form of the main package's dependency list,
key `dependency` (every project reader; a file's keys one location, another file or
another way of reading a claim of its own) and of its lock, under the
singular key `locked_dependency` (Q7 names it), `Note: supersedes` kept;
each dependency's `dependency` claim (Q1, A: a lock-only package's with
`Package`); its `version` claim from an exact pin (`parsed`), the lock
(`Location: version`; a pin file names no key), the environment
(`environment-inspection`), and `Rule: explicit-pin` where the string
that gave the version passed over a candidate it disagreed with (Q2, A);
the packages of `loom env` as `name` and `version` claims; a bundled
library in a vendoring tool's directory as `name` and `dependency`
claims; `author` (Q8) in the
claim form; `software_attributionText` renamed `attribution_text`, today's
note kept; no `declared_constraint` (ruled 2026-12-08, FG-31); no version
`unknown` on a dependency, a bundled library or a package of an
environment; a lock entry that cannot be used as `Outcome: partial`,
`Reason: entry-unusable` on the main package (Q7, A; `partial` and the
reason added to the vocabulary; the reason's class taken as `not-able`,
the code's spelling of `unable`, the class the owner ruled). Rulings and
the site-by-site measurement of the technique words:
[output-change-rulings.md](output-change-rulings.md). The proof:
[../../../implementation/dependencies-sweep.md](../../../implementation/dependencies-sweep.md)
(0 unexplained over 81 inputs, every `spdxId` unchanged); real examples:
[output-change-examples.md](output-change-examples.md).

Waits for a later row, each with its reason and, checked in the code on
2026-12-23, its state:

| Part | Why not here | State (2026-12-23) |
| --- | --- | --- |
| the tree (D11, R2, R3), a library found by its suffix alone (D10's fallback), the attribution sentence (D8) | measured not to fit a ruled word, or no source to print ([output-change-rulings.md](output-change-rulings.md)): today's form kept, owner questions | built: the tree in #721 as a kept inference and a note; a library found by its suffix alone is `contains` with no edge claim, and the authors fetch refuses a page that is not the file (rulings of 2026-12-23) |
| the hash entries H1 to H4 | the location of the file entry used (Q3) needs each of the five hash readers to pass it on; `merkle-root` needs the leaves' basis | built 2026-12-23 ([hashes.md](hashes.md)) |
| `network_access`, `lock_file_size`, `pypi_answer_size`, `authors_file_size` | settings go with the outcomes whose reasons point at them (RR-2); none of those outcomes is written yet | left |
| `failed` lookups, `Package: <name>==<release>`, `Rule: latest` | online only; a 404 is not told apart (finding 2) | left for the PyPI lookup; the authors fetch tells a 404 apart |
| the several-versions conflict record on `locked_dependency` | step 8's form | typed in 8.1b (#731); held, not written |
| the run-record defaults `package_url`, `primary_purpose` | names proposed; no second default-lookup source is added here, so step 9's P5 to P8 do not bite yet | left: needs a second default per run record ([../default-lookup.md](../default-lookup.md)) |

One real "before" for each kind of change, from the runs of
[inventory.md](inventory.md); each "after" is drawn by hand from the
rulings and the proposals of [claims.md](claims.md) (no builder exists),
trimmed to the keys that matter, JSON keys snake_case. All eight questions
are ruled (2026-12-09): the ruled option is drawn.

**(a) The lock list on the main package** (`real-world-locks/uv/flask-3.1.3`):

```text
before  "locked_dependencies": {"method": "resolved_lockfile", "source": "uv.lock"}
after   "locked_dependencies": {"source": "uv.lock", "kind": "lock-file", "asserter": "originator", "basis": "declared"}
```

**(b) A second lock that replaced the first** (scratch `s2`):

```text
before  {"method": "resolved_lockfile", "note": "supersedes poetry.lock", "source": "pylock.toml"}
after   {"source": "pylock.toml", "kind": "lock-file", "asserter": "originator", "basis": "declared", "note": "supersedes poetry.lock"}
```

No `rule`: [conflict.md](../conflict.md), item 3, writes nothing for a
`source-order` cascade whose later sources agree or are absent, and the
two lists were not compared; if they differ, that is a conflict for
step 8's record. The note stays until then (this plan's reading,
[versions.md](versions.md), "Silent selections").

**(c) A version from the lock** (`flask-3.1.3`, `jinja2`, declared
`jinja2>=3.1.2`):

```text
before  "version": {"note": "Version resolved: Project lock file"}
after   "version": {"source": "uv.lock", "kind": "lock-file", "package": "jinja2", "location": "version", "asserter": "originator", "basis": "declared"}
```

No `rule`: nothing else was read (Q2, ruled A).

**(d) A version from the environment** (scratch `s1b`, `idna`; superseded 2026-12-09: the technique is `environment-inspection`, [output-change-examples.md](output-change-examples.md)):

```text
before  "version": {"note": "Version resolved: Build-time environment (importlib.metadata)"}
after   "version": {"source": "installed metadata", "kind": "environment", "package": "idna", "asserter": "sbom-tool", "method": "derived", "technique": "installed-version", "basis": "measured"}
```

**(e) An exact pin against the lock** (scratch `s1`, `six==1.0.0`, lock
`1.16.0`):

```text
before  no version entry; a conflict record dependency_version (kept)
after   "version": {"source": "pyproject.toml", "kind": "manifest", "location": "project.dependencies", "asserter": "originator", "method": "parsed", "basis": "declared", "rule": "explicit-pin"}
```

**(f) No version** (scratch `s1`, `notinstalledpkgxyz>=1`):

```text
before  "software_packageVersion": "unknown", no entry
after   no software_packageVersion; package URL pkg:pypi/notinstalledpkgxyz as before
```

**(g) The requirement text** (`flask-3.1.3`, `python-dotenv`):

```text
before  "declared_constraint": {"note": "python-dotenv; extra == \"dotenv\""}
after   no entry (no element holds the value); the edge keeps hasOptionalDependency with its comment
```

**(h) A lock-only package** (scratch `s2`, `colorama`):

```text
before  "dependencies": {"method": "resolved_lockfile", "note": "supersedes poetry.lock", "source": "pylock.toml"}
        "declared_constraint": {"note": "colorama==0.4.6"}
after   "dependencies": {"source": "pylock.toml", "kind": "lock-file", "package": "colorama", "asserter": "originator", "basis": "declared", "note": "supersedes poetry.lock"}   (Q1, ruled A)
        "version": {"source": "pylock.toml", "kind": "lock-file", "package": "colorama", "location": "version", "asserter": "originator", "basis": "declared"}
        "verified_using": {"source": "pylock.toml", "kind": "lock-file", "package": "colorama", "location": "packages[<i>].wheels[<j>].hashes.sha256", "asserter": "other-party", "basis": "declared"}   (Q3, ruled A: no rule, no record; the location names the file entry used)
```

**(i) The authors of a dependency** (`loom env`, `pipdeptree`):

```text
before  "originatedBy": {"method": "parsed_author_list", "package": "pipdeptree", "source": "deployed package metadata"}
after   "author": {"source": "deployed package metadata", "kind": "environment", "package": "pipdeptree", "location": "Author-email", "asserter": "originator", "method": "parsed", "technique": "list-split", "basis": "declared"}   (Q8, ruled: the field is `author`)
```

The header that gave the authors is not in today's output; the reader
knows it (`dependency_originator_pairs`) and has to pass it on.

**(j) The attribution sentence, offline** (`real-world-extras/flit/etils-1.14.0`, `numpy`; superseded 2026-12-09: R-c ruled C, a run-record default with `template-composition`, follow-up PR; today's form kept in 5.2):

```text
before  "software_attributionText": {"note": "Fetched from AUTHORS at https://github.com/numpy/numpy"}
after   "attribution_text": {"asserter": "sbom-tool", "method": "synthesized", "technique": "reference-sentence", "basis": "inferred"}   (Q8, ruled)
```

**(k) A package of an environment** (`loom env`, `pipdeptree`; superseded 2026-12-09: the technique is `environment-inspection`, plus a `dependency` claim (R-b), [output-change-examples.md](output-change-examples.md)):

```text
before  "package": {"source": "pipdeptree (deployed environment)"}
after   "version": {"source": "pipdeptree", "kind": "environment", "package": "pipdeptree", "asserter": "sbom-tool", "method": "derived", "technique": "installed-version", "basis": "measured", "tool": "pipdeptree 4.2.5"}
```

**(l) A bundled library** (scratch `s4`):

```text
before  "package": {"note": "Phantom dependency bundled in distribution artifact"}; version "unknown"
after   "name": {"source": "s4demo.libs/libfoo-1a2b3c.so", "kind": "artifact-name", "asserter": "sbom-tool", "method": "synthesized", "technique": "file-name-stem", "basis": "inferred"}
        "verified_using": {"source": "s4demo.libs/libfoo-1a2b3c.so", "kind": "artifact-content", "asserter": "sbom-tool", "method": "derived", "technique": "content-hash", "basis": "measured"}
        no version
```

**(m) The main package's hash** (`projects/sampleproject-setuptools`
and the like, 10 in the corpus): a new entry; Q5 ruled B: written only
when every leaf was measured, and none when a leaf is a Git LFS
pointer's stated `oid`.

**(n) The run record**: `"network_access": "off"` in `settings`;
`package_url` and `primary_purpose` in `defaults`; the settings
`lock_file_size`, `pypi_answer_size` and `authors_file_size` (Q6, ruled
B; the two time limits join step 6's list).

**(o) A failed lookup, online** (none in an offline run): the package's
`sources` gains `Source: PyPI JSON API | Kind: registry | Package: <name> | Outcome: failed | Reason: over-pypi-timeout`.

**(p) A lock entry that cannot be used** (a directory or path source, a
version per marker): the lock source gains `Source: pylock.toml | Kind:
lock-file | Outcome: partial | Reason: entry-unusable | Note: <package>`
(Q7, ruled A). A package pinned at several versions is not this record:
it is step 8's conflict record on the main package's `locked_dependency`
field.

Also changed in 5.2, with no example: `minimal` must keep what it keeps
today ([../wiring-step-2/flip.md](../wiring-step-2/flip.md), R-3). Lock
labels are not transparent sources (`TRANSPARENT_SOURCES`, read), so a
lock claim with no technique is still kept; a `dependencies` copy of a
manifest string is dropped today and must stay dropped. The sweep
checks the kept set on the corpus.

## Left out of step 5

Faults seen and not part of the form; each needs its own issue or PR:

- telling an HTTP 404 from a failed lookup (finding 2 of the step page;
  needed before (o) can be written as ruled);
- reading `info.version` of the latest release for `Package:
  <name>==<release>`;
- a lock's own graph edges (finding 6);
- comparing a lock hash with the index's (Q4, ruled 2026-12-09: planned work in `roadmap.md`);
- the AUTHORS fetch at `HEAD` with a 64 KiB cut (finding 5), beyond
  recording it.

## The proof

### What the sweep must read

`scripts/content_sweep` compares bytes, stdout, stderr and exit code,
and reads content facts only: `verifiedUsing` digests, sizes, counts,
each with its entry
([content-facts-sweep.md](../../../implementation/content-facts-sweep.md),
"What is compared"). For 5.1 the byte comparison is the proof (no
difference). For 5.2 it must read, per dependency package, keyed by run
and `spdxId`:

1. every entry of the `fields` statement, by field, with all its keys;
2. each property with a value (name, version, package URL, primary
   purpose, hash with its algorithm, description, home page, download
   location, originators, attribution text, copyright text), so that a
   value with no entry and an entry with no value are both listed;
3. the conflict records on the package (`dependency_version`, licence);
4. the relationships from the main package (type, scope, comment,
   `completeness`) and between packages (an environment);
5. the `sources` list of the package and of the main package;
6. the run record's `settings` and `defaults`;
7. the stand-in values (`unknown`) and `NOASSERTION`, so that a change is
   seen.

And classify: an entry lost with its value kept is the failure to
catch; expected, listed apart by field: the 774 `declared_constraint`
entries, the `unknown` versions (153 here), the renamed fields
(`originatedBy`, `software_attributionText`, `package`), and every new
entry (versions, hashes, descriptions).

Two settings of the sweep change with this step. It blocks the network
and passes no `--offline` (finding 7 of the step page), so every PyPI
lookup of its runs fails today, silently; after 5.2 each would be a
`failed` outcome. The dependency cases run with `--offline`; one network
case (behind `--network`, as W9) runs a project with a pinned
dependency, an unpinned one and a name PyPI does not know. And an
offline run fills dependency fields from the environment Pitloom runs
in: the sweep pins it (step 4 found 9 SBOMs that differed by it,
[../wiring-step-4/project-metadata.md](../wiring-step-4/project-metadata.md),
"Two runs").

### The corpus

| Need | Input |
| --- | --- |
| one project per lock format | `real-world-locks`: `uv/flask-3.1.3`, `poetry/pastel-0.2.1`, `pdm/unearth-0.18.3`, `pipfile/responder-2.0.0`, `pylock/pdfly-1612f426`; a scratch project with a usable `requirements.txt` (the fixture is refused whole) |
| a range outside the lock; an exact pin against it | scratch `s1` |
| no lock, environment and `unknown` | scratch `s1b` |
| two lock files | scratch `s2` |
| a lock file over its cap | scratch `s3` (53 MB, made by the sweep) |
| entries a lock skips | `real-world-locks/poetry/cleo-2.1.0` (5 `lock-entry-conflict`), `projects/sampleproject-poetry` (2), `uv/flask-3.1.3` (a per-marker entry), `pylock/pdfly-1612f426` (a directory source), `pipfile/responder-2.0.0` (a path source), scratch `s2` |
| sdists, wheels, installed metadata | the 21 sdists, the hand-made wheel `s4` (a bundled library), the nine `projects/installed-metadata-*` |
| an environment | `loom env`, with the environment pinned |
| the PyPI lookup | one `--network` case, as above |

Both detail levels and both formats, a pinned time and a pinned
environment. A PDM project with `source = "scm"` is copied out first
(step 4, finding 1).

### Tests that pin the strings

By `grep` for the old texts over the test folders by name
(`tests/assemble`, `cli`, `conformance`, `core`, `export`, `extract`,
`id_registry`, `logging`, `messages`, `scripts`, and `tests/*.py`; never
`tests/fixtures`), by a helper agent, once: about 590 lines in 94 files.
Most lines: `tests/extract/lock/test_cascade.py` (61),
`tests/assemble/test_deps_locked_dependencies.py` (53),
`tests/extract/lock/test_requirements.py` (39),
`tests/core/test_lock_origin.py` (34),
`tests/extract/lock/test_extra_pins.py` (33),
`tests/extract/project/test_project.py` (28),
`tests/extract/lock/test_poetry_integration.py` (26),
`test_pdm_integration.py` and `tests/assemble/test_deps_version_conflict.py`
(20 each). Also `tests/assemble/test_provenance_minimal_claims.py`
(`_DIVERGING_ROWS` names `pinned_requirements` and `resolved_lockfile`)
and `tests/export/test_spdx3_credentials_references.py` (a credential
in a direct reference is found under `declared_constraint`, which 5.2
drops). 5.1 must leave all of them green; 5.2 changes them.

### Pages that show the old forms (listed, not edited)

| File | Lines | What |
| --- | --- | --- |
| `docs/dependency-sources.md` | 36, 53, 162, 164, 232, 311, 332, 334, 342, 360, 369 | `declared_constraint`, the two method words, `dependency_version`, `installed metadata`, `Version resolved`, `supersedes`; the credential lines quote `/statement/fields/declared_constraint` |
| `docs/metadata-provenance.md` | 105, 118, 119, 241, 247, 249, 260 | `parsed_author_list`, the two method words, the `dependency_version` record, `declared_constraint` (204, 205, 213: the PyPI address route, step 6) |
| `docs/metadata-provenance-licences.md` | 85, 195, 248, 253, 286, 294, 320, 321, 333 | `installed metadata` and `PyPI JSON API` in licence entries: step 7 |
| `docs/configuration.md` | 124 | `--offline` and the PyPI JSON API: to say `network_access` |
| `skills/sbom-generate/references/known-limitations.md` | 22, 40 | prose on the PyPI JSON API and installed metadata: true still; no entry form |

The generated message references (`docs/message-codes-*.md`,
`skills/*/references/messages-*.md`) match only in prose (`supersedes`,
`PyPI JSON API` in message lines): they change only if a message does.
No `SKILL.md` shows a dependency entry. `.claude-plugin/`, `README.md`,
`scripts/` and `examples/`: no match.

## Merge points with other work

PR 4.1 (step 4, being built) touches the same files; 5.1 goes after it:

| File | 4.1 | 5.1 and 5.2 |
| --- | --- | --- |
| `src/pitloom/core/stand_in_values.py` (new in 4.1) | the literal `unknown` in one place | 5.1 uses it at the dependency sites; 5.2 removes its use for dependencies ([stand-ins-and-silent-fields.md](stand-ins-and-silent-fields.md)) |
| `assemble/spdx3/deps.py`, `deps_installed.py`, `deps_pypi.py`, `deps_phantom.py` | the `unknown` sites | D3 to D7, H1, H2 |
| `assemble/spdx3/_document_deployed.py` | the environment's `unknown` | D9, R2, R3 |
| `core/legacy_entry.py` | a sibling for a `StandIn` | `Package` and a note in `claim_entry` |
| `extract/env.py` | P16 (name and version) | D11 (its third line) |
| `core/project.py`, `core/field_origin.py` | `record_dependencies_origin` (P7) | the `dependencies` string D3 copies |

And PR 4.2: it changes the main package's `dependencies` entry to the
claim form, and D3 copies that string onto every declared dependency.
So 4.2 changes 448 dependency entries of the corpus unless the copy
keeps the old string until 5.2; to decide when 4.2 is built.

`extract/lock/cascade.py`, `_previous_lock_source`, reads the `source`
of a `locked_dependencies` string a caller set (`parse_provenance_value`)
and raises `InternalError` for a source not in the cascade: a string in
the claim form must still parse there. `lock_seed_text` (an input of
the document id) must not change (gone since slice 13). The ID registry's package key reads
`None`, blank and `unknown` alike (`id_registry/_types.py`,
`package_version_key`, read), so dropping `unknown` moves no registry
key; the grouping of declared strings (`_dep_groups.py`,
`is_same_version` on version strings) and the prefetch key have to take
an absent version where they take `unknown` today.

Step 7's plan (being written elsewhere) owns the licence writers listed
in [claims.md](claims.md), "Left to step 7"; they live in the same
files (`deps_installed.py`, `deps.py`, `deps_pypi.py`), and share one
helper with D7: `package_provenance_source` (`deps_installed.py`),
which makes the `Source: <label> | Package: <name>` of both a
dependency's authors and its licence.
