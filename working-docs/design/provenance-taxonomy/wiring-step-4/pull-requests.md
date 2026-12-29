---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: the pull requests and their proof

See also: [project-metadata.md](project-metadata.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md) (what
each becomes), [questions.md](questions.md) (what 4.2 waits for),
[../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the pattern: a sweep, an output-neutral conversion, then the change),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (the new form),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool of step 2).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## In order

| PR | Content | Output | Waits for |
| --- | --- | --- | --- |
| 4.0 | the sweep learns to read project metadata; corpus cases; a baseline note | none | nothing |
| 4.1 | typed claims at the sites through `claim_entry`, printed as today's strings; each claim fits today's legacy row | none | nothing, on that condition: a claim with `module-attribute` or `vcs-tag` cannot be built before the names are registered (Q1 and Q2 are answered; `claim_problems` refuses an unregistered technique and one in the wrong class) |
| 4.2 | project entries in the claim form; entries for values the SBOM does not hold dropped; per-part URLs; location lists; two claims for two files; stand-in marks; missing entries of the wheel reader; docs, skills, golden values, CHANGELOG, format-gap ledger | changes | the three new techniques registered (all eight questions answered 2026-12-08) |

No release from `main` in between, as for every step.

## PR 4.1: the conversion that changes no output

Status (2026-12-09): merged (#691). Sites converted: P1, P2, P4 to
P16 (P12 by its constant and the `dependencies` helper; P16's root name
and version as `StandIn` records printed by `stand_in_entry`, its
`pipdeptree` entry left to step 5). Left as it was: P3 (unreachable
code, neither removed nor converted). Kept as plain strings, as
planned: every licence entry. Shared helpers: `stated_claim`, `stated_entry` and
`field_provenance(origin, field, kind)` in `core/field_origin.py`;
`pyproject_entry` and `backend_entry` in
`extract/project/_pyproject_fields.py`; `core_metadata_source` and
`core_metadata_entry` in `extract/_core_metadata.py` (the three Core
Metadata readers now take a `SourceRef`, so each field is its own
claim); `version_file_claim` in `_setup_cfg_directives.py`. The version
`unknown` written and read back is one constant
(`core/stand_in_values.py`; ruled, Q4), the document-id inputs apart.
`assignment-scan` is renamed `module-attribute` (Q1). The proof, run:
the offline CLI on the 73 inputs of the corpus, copied out of the
checkout, in both formats with `detail = "full"` and
`SOURCE_DATE_EPOCH=1767225600`, on `main` (`908ca9ea`) and on this
tree: 146 pairs, no difference in SBOM bytes, stderr or exit code; 71
SBOMs each, 428 project entries on their main packages each (the two
PDM `scm` fixtures give no version out of a repository). Then the two
PDM `scm` fixtures with `PDM_BUILD_SCM_VERSION` set (4 pairs) and 6
scratch inputs for P6 (`attr:`, `file:`, `tool.hatch.version.path`,
the eight paths), P9 (two files) and P15 (a wheel) (12 pairs): no
difference. P14 is held by a unit test (hook against CLI reader).

Facets a claim carries in 4.1, where they differ from today's text
(which `LegacyForm(field=...)` or `NO_FIELD` still prints): a `setup.py`
keyword is `parsed` (Q7) at the keyword (`author`); a `setup.cfg` option
at the key read (`metadata.author_email`, `metadata.summary`); a split
author field `parsed`, `list-split`; `attr:` at its attribute, the line
scan at `__version__`; Core Metadata at its header (`Name`, `Version`,
`Summary`, `Requires-Python`, `Keywords`, `Requires-Dist`); the
`dependencies` claim keeps the kind of its source beside the origin
(`build-backend` on the hook route). Deferred to 4.2, each needing an
output change or a model change:

| Site | Planned facet | Why not in 4.1 |
| --- | --- | --- |
| P1, P8, P9, P10, P13, P15 `urls`; P8 `tool.poetry.homepage/...`; P9 `metadata.url/project_urls` both set | per-part entries, location `<table>.<label>` | one entry per label is an output change; the claim has no location meanwhile |
| P9 authors from both keys, P10 and P15 authors, P7 and P8 two dependency keys | a location list | `SourceRef.location` holds one string (model change); the joined text stays as location for P7 and P8 |
| P9 both files | two claims, one per file | `claim_entry` prints one source; one claim of joined labels, no location |
| P10, P15 authors split | `parsed`, `list-split` | the readers do not report a split to the writer (a reader change); P9 does |
| P4, P5 | the module file, `package-file`, `module-attribute`/`module-docstring`, `vcs-tag`, `Tool`; for Flit's version and PDM `file` the location `__version__` (PDM: or `VERSION`, as matched) | fit today's legacy rows (`read`, `build-backend`) by the plan; two techniques unregistered; the location belongs to the module file, which the claim cannot name yet (the source is `pyproject.toml` until the label changes), and pdm-backend does not say which name matched |
| P9 readme by `file:` | the named file, `package-file`, `file-directive`, no location | the source would print the named file instead of `setup.cfg`: an output change; the claim stays `setup.cfg`, `manifest`, `metadata.long_description` |
| P9 `setup.py` | technique `call-keyword` | not registered; the claim is `parsed` with none |
| P10, P13, P15 | rule 7 label and container turned round | changes the printed `Source` and `File` |
| P11, P12 | the archive as container | prints a `File` segment |
| P14 | `Tool: hatchling <version>` | whether the hook has the version was not checked |
| P16 | the `stand_ins` map (Q3) | output change |

Each writer builds a `Claim` and prints it through
`legacy_claim_entry(claim, LegacyForm(method, field, evidence))`
(`src/pitloom/core/legacy_entry.py`), as the content-fact writers did
in PR 2.2. Since PR 2.3b the module has two printers: `claim_entry(claim)`
gives the claim string (`ClaimText`) of an area flipped, and
`legacy_claim_entry`, the printer of PR 2.2 renamed, gives today's string
with the legacy-row check, `LegacyForm` and `NO_FIELD` as they were. 4.1,
built on a branch before 2.3b, calls it `claim_entry(claim, form)`: the
call is renamed at that branch's merge. Below, `claim_entry` in 4.1's
rows means `legacy_claim_entry`. Order, smallest risk first:

| # | Sites | Why here |
| --- | --- | --- |
| 1 | nothing in the legacy mapping: its rows stay, and the Flit and PDM claims are built to fit them (`read`, `build-backend`) | `claim_entry` checks the method and evidence rows only; a label is not looked up ([claims.md](claims.md), "The legacy lookup") |
| 2 | `core/field_origin.py` (`field_provenance`, `FieldOrigin`) and `core/project.py` (`record_dependencies_origin`) | the helper behind P7 (every `dependencies` entry, 31 in the run, and the hook's) and P9 (`SetupOption`, 20). It does not reach P1 or P11: those are literal strings (`FIELD_PROVENANCE` apart from its `dependencies` row, `_PYPROJECT_AUTHORS_SOURCE`, `POETRY_AUTHORS_SOURCE`, `PYPROJECT_NAME_SOURCE`), converted one by one in 3, 4 and 6 |
| 3 | P1, P2 (the `FIELD_PROVENANCE` table and the literals of `build_provenance`; its licence row keeps its string); P3 is removed as dead code or left alone | the largest site: 188 of 430 entries |
| 4 | P8 (Poetry) | a dictionary literal, same shape as 3 |
| 5 | P9 (the two setuptools tables, `_joint_source`) | the joint label stays one string here; the two claims come in 4.2 |
| 6 | P10, P13, P15 (Core Metadata: sdist, installed, wheel); P11, P12 (the three literal constants of the sdist route) | one shape, three readers |
| 7 | P4, P5, P6 (`directive_source`, Flit, PDM) | P6 takes `module-attribute` (the registered `assignment-scan`, renamed in this PR: ruled, Q1; no written entry carries either name) and `file-directive`; P4 and P5 fit today's rows |
| 8 | P14 (the Hatchling hook) | not reached by a CLI run: proved by the hook's own tests and a library call |
| 9 | P16 (the environment root) | a stand-in is no claim: the writer holds a `StandIn` record and prints today's string from it; `claim_entry` cannot print it, so this needs a small sibling function |

What stays a plain string between reader and encoders in 4.1:

- `ProjectMetadata.provenance` stays `dict[str, str]`, one string per
  field. The claim lives only inside the writer, as in PR 2.2. So
  `merge_project_metadata`, `_installed_reconcile.py`,
  `filter_high_signal` and `TRANSPARENT_SOURCES`
  (`_provenance_encoders.py`), and the encoders need no change.
- The `dependencies` string, which `_dep_groups.py` and `deps.py` copy
  onto each direct dependency package, with its default
  `Unknown source`.
- The `source` text inside a conflict record
  (`"Source: pyproject.toml | Field: project.version"`).
- Every licence entry and `locked_dependencies`.

What 4.1 cannot do, because `claim_entry` prints only source, file,
field, method, value and evidence: a claim with two sources (the joint
label is printed from a form that names both, as today), a location
list (printed as today's fixed text), `Tool`.

## PR 4.2: the output change

Status (2026-12-09): merged (#707). The project-metadata sweep
(`scripts/content_sweep --project`,
[project-metadata-sweep.md](../../../implementation/project-metadata-sweep.md)),
base `4b589ae3` against the tree, offline, 89 inputs (the 73 of the
corpus, 12 scratch inputs, `loom env`, 3 hook inputs by a library call)
in both formats and both detail levels, 356 runs a side: 0 unexplained;
433 entries moved to the claim form, 242 dropped by ruling
(`requires_python` 136, `keywords` 46, `readme` 44, unused URL labels 16;
counts over the four settings), 206 added, 203 left the comment line
(R-2s), 88 runs lost the version `unknown`, 20 stand-in marks, 16
conflict sources in the claim form, 42 Annotation ids renumbered by an
Annotation added or dropped by those; every other `spdxId` unchanged in
the corpus. Not in the corpus, and measured by a review: an sdist whose
`PKG-INFO` lacks the version that its archived `pyproject.toml` states
(Q6's reading order) gets that version, so its PURL, its document id and
every `spdxId` change ([output-change-examples.md](output-change-examples.md),
"A version the manifest fills"). Real examples:
[output-change-examples.md](output-change-examples.md). The hand-drawn
"after" forms below are kept as planned; where the build differs it says
so in that page.

Taken in the build, proposed and not ruled: the label `scm` of a PDM
version made from the repository's tags; the comment form of a stand-in
mark, `<field>: Technique: <technique>` on the `Metadata provenance/2:`
line. Q3's example (`Stand-ins: name, version (stand-in-root)`) was
left because that line is parts of `<field>: <claim string>` that a merge
reads part by part (`_fragments_flip.one_comment_form`): a `Stand-ins`
part would be a field of that name with no claim string, while
`<field>: Technique: <technique>` reads as a claim of one key.

Ruled (owner, 2026-12-09): a merged comment line leaves out the fields
Pitloom no longer writes (`readme`, `keywords`, `requires_python`), from
either line of either form; no backward compatibility. Built in the fix
round of this PR (one constant, `RETIRED_FIELDS`).

This plan's note (not ruled): one `author` claim covers both headers
(`Author`, `Author-email`; a list location), so `list-split` is per
record, not per header: the claim is `list-split` when either header was
cut by a warned split into more than one author (`split_into_several`),
and read when not, also for a name field read as one author though it
holds `,`, `;` or `and` (said by its `INFO:` line). A two-address
`Author-email` is an RFC 5322 address list, read as two authors by the
address rule, and is not a split (measured:
`read_core_metadata_authors` gives two authors and no split for
`Ann <a@x.org>, Bob <b@x.org>` in `Author-email`, a split in `Author`).

Ruled (owner, 2026-12-09): the `Container` of a wheel or an sdist is its
canonical name rebuilt from its own metadata (PEP 427, PEP 625), never the
file name as given. Built on the shared helper of PR #705
(`pitloom.core.wheel_canonical_name`, this branch stacked on it):
`pitloom.extract._wheel_container` for a wheel (the metadata reader and
the model scan share it; its line said once per wheel and process), and
the sdist counterpart under the same rules (`canonical_sdist_name`,
`same_sdist_name`, `SDIST_KIND` beside the helper;
`pitloom.extract._sdist_container.sdist_container` reads `PKG-INFO`, then
the archived `pyproject.toml`; the 255-character cap, its `WARNING:` with
the name cut, key `SDIST`), with the `INFO:` codes
`wheel-name-conflict` and `wheel-name-conflict/sdist` (the second taken
here, as a variant of the first). The licence entries of an archive name
it so too (`File:`), so a renamed wheel or sdist gives the same SBOM,
byte for byte. Not ruled in words: the kind words `wheel` and `sdist`, and
the `INFO:` line.

The container rule as planned before the build (owner, 2026-12-09), kept
for the record: a claim read from a wheel's core
metadata names the wheel by the canonical file name its own `METADATA` and
`WHEEL` give, never the file name as given (today `wheel METADATA | File:
<given name>`), with the same helper as PR 2.4's source outcomes:
`pitloom.core.wheel_canonical_name.wheel_canonical_name(zf, members,
archive) -> str | None` (`canonical_wheel_name(name, version, tags, build)`
from values), `None` giving the kind word `wheel`; an sdist takes
`{name}-{version}.tar.gz` (PEP 625), its helper built since
(`canonical_sdist_name`, the paragraph above).

One real "before" for each kind of change, from the runs of
[inventory.md](inventory.md); each "after" is drawn by hand from the
rulings (no builder exists), trimmed to the keys that matter, and
follows the owner's answers of 2026-12-08
([questions.md](questions.md)). The
statement's address after PR 683 is
`https://bact.github.io/pitloom/provenance/fields/2`.

**(a) A manifest key** (`projects/sampleproject-flit`, name):

```text
before  name: Source: pyproject.toml | Field: project.name
after   name: Source: pyproject.toml | Kind: manifest | Location: project.name | Asserter: originator | Basis: declared
```

**(b) A computed field** (`projects/sampleproject-flit`):

```text
before  version: Source: pyproject.toml | Method: flit_dynamic_metadata
after   version: Source: <the module file> | Kind: package-file | Location: __version__ | Asserter: originator | Method: parsed | Technique: module-attribute | Basis: declared | Tool: flit-core 4.2.0
before  description: Source: pyproject.toml | Method: flit_dynamic_metadata
after   description: Source: <the module file> | Kind: package-file | Asserter: originator | Method: parsed | Technique: module-docstring | Basis: declared | Tool: flit-core 4.2.0
```

The module file's name is not in today's output; it is what the
reader has to learn ([computed-fields.md](computed-fields.md)).

**(c) A table, per part** (`real-world-extras/poetry/cachy-0.3.0`):

```text
before  "urls": {"location": "tool.poetry.homepage/repository/documentation", "source": "pyproject.toml"}
after   "urls.Homepage": {"source": "pyproject.toml", "kind": "manifest", "location": "tool.poetry.homepage", "asserter": "originator", "basis": "declared"}
        (no entry for Repository or Documentation: not in the SBOM, see (i))
```

**(d) Several keys of one file** (`projects/sampleproject-setuptools`):

```text
before  "authors": {"location": "metadata.author/author_email", "source": "setup.cfg"}
after   "authors": {"source": "setup.cfg", "kind": "manifest", "location": ["metadata.author", "metadata.author_email"], "asserter": "originator", "basis": "declared"}
comment authors: Source: setup.cfg | Kind: manifest | Location: metadata.author, metadata.author_email | Asserter: originator | Basis: declared
```

**(e) Two files** (scratch project with both files):

```text
before  "authors": {"location": "setup(author=...), metadata.author/author_email", "source": "setup.py, setup.cfg"}
after   "authors": [{"source": "setup.py", "kind": "manifest", "location": "author", ...},
                    {"source": "setup.cfg", "kind": "manifest", "location": "metadata.author_email", ...}]
```

**(f) Core Metadata** (`real-world-projects/flit/flit-4.0.2.tar.gz`):

```text
before  "urls": {"file": "flit-4.0.2.tar.gz", "source": "sdist PKG-INFO"}
after   "urls.Source": {"source": "PKG-INFO", "kind": "core-metadata", "container": "flit-4.0.2.tar.gz", "location": "Project-URL", "asserter": "originator", "basis": "declared"}
```

The label `Source` is an example of the form; which labels that
archive holds was not listed.

**(g) A stand-in** (`loom env`, scratch; and a project with no version):

```text
before  "name": {"method": "synthetic environment root", "source": "Pitloom generator"}
after   no entry under "fields"; the mark, in the form ruled (Q3):  "stand_ins": {"name": "stand-in-root", "version": "stand-in-root"}
before  software_packageVersion "unknown", no entry
after   no software_packageVersion (ruled, Q4)
```

**(h) An entry that did not exist** (a wheel, scratch): the
description and the two URLs the SBOM uses get entries of form (f).

**(i) An entry for a value the SBOM does not hold** is dropped (ruled,
Q8, point 2; `projects/sampleproject-setuptools` and the Poetry
example of (c)):

```text
before  "requires_python": {"location": "options.python_requires", "source": "setup.cfg"}
after   no entry (the SBOM has no property for it); the same for "readme" and "keywords"
before  "urls": {"location": "tool.poetry.homepage/repository/documentation", "source": "pyproject.toml"}
after   "urls.Homepage" only; no "urls.Repository", no "urls.Documentation"
```

In the run this takes away 102 entries on 71 main packages (`readme`
20, `keywords` 21, `requires_python` 61), plus the unused URL labels,
which the SBOMs do not let one count.

**(j) A conflict record for such a field** is no longer written
(ruled, Q8; `projects/installed-metadata-conflict`):

```text
before  {"field": "requires_python", "kind": "conflict", "candidates": [{"source": "Source: pyproject.toml | Field: project.requires-python", "value": ">=3.10"}, {"source": "Source: sampleproject_installed_conflict.egg-info | File: PKG-INFO", "value": ">=3.9"}]}
after   no record; the version conflict of the same project stays
```

1 such record in the corpus run (static against installed metadata:
`_installed_reconcile.py`, `_reconcile_conflict_checked_field`) and 1
in a scratch run (`setup.py` against `setup.cfg`:
`_setuptools_conflicts.py`). Each has a `WARNING:` line today
(`metadata-conflict`); what becomes of the comparison and that line
is decided with the rest of the field, in this PR.

Also changed in 4.2. The plan, superseded: "`minimal` must keep exactly
what it keeps today" ([flip.md](../wiring-step-2/flip.md), R-3); today it
drops an entry by its label (`TRANSPARENT_SOURCES`: `pyproject.toml`,
`setup.cfg`, `setup.py`, `wheel metadata`, `sdist pkg-info`,
`hatchling build backend`). New labels (`PKG-INFO`, `METADATA`, a
module path) need the rule restated by kind.

Ruled (owner, 2026-12-09, the owner's words: "707 - A keep"): a wheel's
and an sdist's Core Metadata claims are kept at `minimal` and on the
comment line, as built. This confirms by the owner's own word R-3 as
amended in [flip-rulings.md](../wiring-step-2/flip-rulings.md) (`minimal`
"may keep more entries than today, never fewer"). The rule restated by
kind keeps every claim that is not `manifest` or `build-backend`
(`TRANSPARENT_KINDS`), so `core-metadata` claims are kept, in the
statement and on the comment line, where `main` drops them by their
labels (`wheel metadata`, `sdist pkg-info`). In the sweep against
`main` e4f1612f (four settings, 89 inputs), 182 of the 206 `entry-added`
differences come from it: 91 statement claims at `annotation-minimal`
and 91 comment claims at `comment-minimal`, all `core-metadata`. The
other 24: 18 at `minimal` from `setup.py` keywords (`parsed`,
`call-keyword`: not transparent, by R-3b) and 6 at `full` (the wheel
route's new fields). One before/after, `sdist-flit-tomli-2.4.1`,
`comment-minimal`, the main package's comment (the licence line, the
same on both sides, left out):

```text
before: (no Metadata provenance/2: line)
after:  Metadata provenance/2: name: Source: PKG-INFO | Kind: core-metadata
        | Location: Name | Container: tomli-2.4.1.tar.gz | Asserter:
        originator | Basis: declared; version: ... Location: Version ...;
        description: ... Location: Summary ...; project_url.Homepage: ...
        Location: Project-URL ...
```

## Left out of step 4

Faults seen and not part of the form; each needs its own issue or PR,
and each changes values, not entries:

- the empty name for a `pyproject.toml` with no `[project]` name;
- the PyPI package URL of an environment root;
- the PDM `scm` version taken from an enclosing repository;
- the line scan that ends a run on a computed version;
- lower-case URL labels not used for the home page;
- the comparisons the ruling on one statement asks for and the code
  lacks: `setup.py` against `setup.cfg` beyond its four options,
  static against installed description, keywords and URLs, an sdist's
  two files;
- `[tool.poetry.urls]` not read.

## The proof

### What the sweep must read

`scripts/content_sweep` compares, per run, the bytes of the SBOM,
stdout, stderr and the exit code, and reads content-fact records only:
`verifiedUsing` digests, sizes, counts, each with its entry
([content-facts-sweep.md](../../../implementation/content-facts-sweep.md),
"What is compared"). For 4.1 the byte comparison is the whole proof
(no difference). For 4.2 it must read, per main package (measured
page, "What a sweep for these steps must read", made specific here):

1. every entry of the `fields` statement, by field, with all its keys,
   and the entries of the comment line;
2. each property of the element with a value (name, version,
   description, originators, download location, home page, package
   URL, primary purpose, copyright text, hash), so that a value with no
   entry, and an entry with no value, are both listed; the package's
   hash is expected to have neither entry nor default until step 5;
3. the conflict records on the element, with every candidate;
4. the stand-in values (`unknown`, `deployed-environment`, `0.0.0`),
   the empty name `""` (a fault, not a stand-in), and a copyright
   text of `NOASSERTION` (the format's own word, not a stand-in:
   ruled, Q5), each so that a change is seen;
5. the `dependencies` entry of each direct dependency package, since
   step 4's string is copied there.

And classify: an entry lost with its value kept is the failure to
catch; an entry lost for `readme`, `keywords`, `requires_python` or an
unused URL label, and a conflict record on `requires_python`, are
expected (Q8, point 2), and the sweep has to list
those apart, by field, so that nothing else hides among them (the rule
in `CLAUDE.md`, "A ruling that reverses a reading
needs a before/after sweep").

### The corpus

| Need | Input |
| --- | --- |
| a project per backend | `tests/fixtures/projects`: `sampleproject-hatchling`, `-setuptools`, `-setuptools-merged`, `-poetry`, `-flit`, `-pdm`; the 9 of `real-world-extras` (Flit, Hatchling, Poetry, setuptools) |
| Flit with computed fields | `projects/sampleproject-flit` (version and description) |
| PDM `file` | `projects/sampleproject-pdm` |
| PDM `scm` | a scratch repository with its own tag, made by the sweep; not `real-world-locks/pdm/*` in place (finding 1) |
| `attr:`, `file:`, `tool.hatch.version.path`, the eight paths | scratch projects, as made for this plan (no fixture reaches P6) |
| `setup.py` with `setup.cfg`, every option differing | a scratch project |
| installed metadata | the nine `projects/installed-metadata-*` folders (gap fill, conflict, tie-break) |
| sdists | the 21 of `real-world-projects` |
| a wheel; a wheel with no `METADATA` | zipped by hand, as the sweep already does for one wheel |
| the environment root | `loom env`, with the environment pinned |
| the Hatchling hook | a library call of `metadata_from_hatchling`; a real build only where the sweep already runs one |
| P12 | an sdist with no `PKG-INFO` (none exists today). P3 needs no input: it is unreachable code |

Both detail levels and both formats, a pinned time, and a pinned
environment ([project-metadata.md](project-metadata.md), "Two runs").
Project inputs are copied out of the checkout, as `content_sweep`
already copies its project cases.

### Tests that pin the strings

By `grep` for the old field texts, method words and labels over the
test folders by name (`tests/assemble`, `cli`, `conformance`, `core`,
`export`, `extract`, `id_registry`, `logging`, `messages`, `scripts`,
and `tests/*.py`; never `tests/fixtures`): 234 lines in 61 files. A
string built in parts is not seen by the pattern.

| Folder | Files |
| --- | --- |
| `tests/extract` | 25 |
| `tests/assemble` | 20 |
| `tests/core` | 9 |
| `tests/*.py` | 6 |
| `tests/messages` | 1 |

Most lines: `tests/extract/project/test_pdm.py` (28),
`tests/assemble/test_annotation_provenance_emit.py` (21),
`tests/extract/project/test_flit.py` (17), `test_setuptools_cfg.py`
(15), `tests/core/test_project_metadata.py` (13),
`test_annotation_provenance_core.py` (9),
`test_setup_cfg_directives.py` (8),
`test_deps_enrichment_pypi_fallback.py` (8),
`test_pyproject_dynamic.py` (7),
`test_provenance_minimal_claims.py` (6; its `_DIVERGING_ROWS` pins
`flit_dynamic_metadata` and `pdm_dynamic_version`, so PR 4.2 changes
that test with the rows).

4.1 must leave all of them green; 4.2 changes them. No
golden file was found for project metadata, as step 3 has one for
models; whether one should be added in 4.0 is a choice for that PR.

### Pages that show the old forms (listed, not edited)

| File | Lines |
| --- | --- |
| `docs/metadata-provenance.md` | 34, 73, 97, 102, 103, 116, 117, 242 |
| `docs/metadata-provenance-licences.md` | 56, 283 to 285 (licence entries of a manifest: step 7) |
| `docs/cli.md` | 241 |
| `docs/metadata-provenance-licences.md` | 352 (says a copyright of `NOASSERTION`: stays true, Q5) |
| `docs/id-registry-keys.md` | 92 (mentions the `unknown` version: to check against Q4; the id input stays) |

`docs/message-codes-authors.md` (103), `docs/message-codes-metadata.md`
(137) and four skill files
(`skills/sbom-generate/references/messages-authors.md`, `...-metadata.md`,
and the same two under `skills/sbom-enrich/`) match only the words
"wheel METADATA" inside a message line: a message, not an entry form.
They change only if a message's wording does. No `SKILL.md` shows an
old project entry (by the same `grep`). Line numbers are of
`00c18018`.
