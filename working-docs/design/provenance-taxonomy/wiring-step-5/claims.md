---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the claim each site becomes

See also: [inventory.md](inventory.md) (the sites D1 to D11, R1 to R5,
H1 to H4), [hashes.md](hashes.md) (H1 to H4 in detail),
[versions.md](versions.md) (D5 and the version selections),
[questions.md](questions.md) (the cells marked Q),
[../asserter.md](../asserter.md) (the field table of registry and
environment fields; a lock file's two kinds of statement),
[../source.md](../source.md) (kinds; rule B1, `Package`),
[../method.md](../method.md), [../basis.md](../basis.md).

After PR 694 (2026-12-09) the two-argument printer named `claim_entry`
on this page is `legacy_claim_entry(claim, form)`; `claim_entry(claim)`
prints the claim form of an area flipped.

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change.

Techniques are the constants of `src/pitloom/core/claim/_techniques.py`
by name; "new, proposed" means not registered and not ruled. Every row
was derived by reading the code and the pages; no claim was built and
none was run through `claim_problems`.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## The facets, by site

| Site | Source label, kind | Asserter, basis | Class, technique | Location, `Package` | Rule, note, tool |
| --- | --- | --- | --- | --- | --- |
| D1, lock list on the main package | the lock file's name, `lock-file`; `requirements.txt`, `pin-file` | `originator`, `declared` ([asserter.md](../asserter.md): a lock file's statement of which version the project uses is the project's own) | `read`, none ([method.md](../method.md), "Old values that need no technique": `resolved_lockfile`, `pinned_requirements`) | none (the whole list) | no rule; where a second lock replaced the first, `Note: supersedes <file>` stays until step 8 compares the two lists ([versions.md](versions.md), "Silent selections") |
| D2, `lock file` | none: a default label is a fault ([source.md](../source.md), rule 5); no reader leaves the case, so the default goes (an `InternalError` if it is ever reached) | | | | |
| D3, the edge, declared package | the main package's claim for its declared list (step 4's facets: `pyproject.toml`, `manifest`; `PKG-INFO`, `core-metadata`; ...) | as step 4's row | as step 4's row | as step 4's row | on the dependency package (Q1, ruled A) |
| D3, the edge, lock-only package | as D1 | `originator`, `declared` | `read` | `Package: <name>` (the record read in the lock, [source.md](../source.md), B1) | on the dependency package (Q1, ruled A) |
| D3, `Unknown source` | none: a fault (rule 5); every reader writes a `dependencies` entry (read), so the default goes | | | | |
| D4, `declared_constraint` | no claim: the requirement text is a value no element holds; dropped at PR 5.2 (the rule "an entry is about a value the SBOM holds", [README.md](../README.md#keys)); a format-gap entry for the version range | | | | |
| D5, version from a lock | as D1 | `originator`, `declared` | `read` | `Location: version` with `Package: <name>` | `Rule: explicit-pin` when another candidate was passed over (Q2, ruled A) |
| D5, version from the environment | `installed metadata`, `environment` | `sbom-tool`, `measured` (field table: "which versions are installed", ruled 2026-11-23) | `derived`, ~~new, proposed: `installed-version`~~ `environment-inspection` (ruled 2026-12-09) | `Package: <name>` | no rule unless a candidate in hand was passed over (Q2, ruled A) |
| exact pin, no entry today | as D3 for a declared package | `originator`, `declared` | `parsed` (a value picked out of a requirement string, [method.md](../method.md), "Choosing the class") | the requirement's key (`project.dependencies`) | no rule unless a candidate in hand was passed over (Q2, ruled A) |
| D6, conflict `dependency_version` | its candidates' `source` texts stay as they are written now until step 8 (`conflict/2`) | | | | the standing candidate is the version claim of D5 |
| D7, authors, installed copy | `installed metadata`, `environment` (`deployed package metadata` for `loom env`) | `originator`, `declared` (field table: Core Metadata fields) | `read`; `parsed`, `list-split` when the fields name several | the header (`Author`, `Author-email`, `Maintainer`, ...), `Package: <name>` | none |
| D7, authors, PyPI JSON API | `PyPI JSON API`, `registry` | `originator`, `declared` (field table: `info.*`) | as above | `info.author`, ...; `Package: <name>` | with no version: `Package: <name>==<release>`, `Rule: latest` ([source.md](../source.md), B1) |
| D8, attribution, not fetched (offline, `--content-type-method extension`, a URL with fewer than two path segments, another host, a URL that is not `http(s)`) or a failed fetch | no source: the sentence is Pitloom's | `sbom-tool`, `inferred` | `synthesized`, ~~new, proposed: `reference-sentence`~~ `template-composition` (ruled 2026-12-09; R-c, run-record default) | none | the note "Fetched from AUTHORS" goes: built in part (#739): no entry; the run-record default is OPEN, see [dependencies.md](dependencies.md#the-attribution-text-follow-up) |
| D8, attribution, fetched | the file's name (`AUTHORS`), `repository`, `Container:` the repository URL | `originator`, `declared` | `read` | none | `Rule: default-branch` (read at `HEAD`; [source.md](../source.md), rule C, C8); `Change: cut` when cut at 64 KiB (built, #739); the outcome `partial` is OPEN (no reason fits, see [dependencies.md](dependencies.md#the-attribution-text-follow-up)) |
| D9, a package of an environment, name | `pipdeptree`, `environment` | `originator`, `declared` (the distribution's own metadata, relayed) | `read` | `Package: <name>` | `Tool: pipdeptree <version>` |
| D9, its version | as above | `sbom-tool`, `measured` (field table) | `derived`, ~~`installed-version`~~ `environment-inspection` | `Package: <name>` | as above |
| D9, R2, R3, the tree | as above | `sbom-tool`, `measured` (field table: "the dependency tree") | ~~`derived`, new, proposed: `dependency-tree`~~ `matched`, `installed-requirement-match`, `detected`, `Tool` (R-b, ruled 2026-12-09) | none | on the dependency package (Q1, ruled A) |
| D10, a bundled library, name | the file's path in the wheel, `artifact-name` | `sbom-tool`, `inferred` | `synthesized`, `file-name-stem` | none | the note text goes |
| D10, R4, the edge | the same file | `sbom-tool`, `inferred` | `synthesized`, new, proposed: `bundled-library` | none | on the dependency package (Q1, ruled A) |
| D11, the root's dependencies | `pipdeptree`, `environment` | `sbom-tool`, `measured` | ~~`derived`, `dependency-tree`~~ plain `derived`, no technique (R-b; OPEN for step 9) | none | on the dependency package (Q1, ruled A) |
| H1 to H4 | see [hashes.md](hashes.md) | | | | |
| package URL | none: the run-record default `package_url` (name proposed), `sbom-tool`, `synthesized`, `inferred`, technique proposed `identifier-composition`, `applies_to` proposed `package` | | | | |
| primary purpose | none: the default `primary_purpose` (name proposed), technique proposed `type-default` | | | | |

Notes on the rows:

- **Field names.** By rule 3 of [README.md](../README.md#rules-for-every-vocabulary)
  a field name is snake_case and Pitloom's own. Today's keys
  `originatedBy` and `software_attributionText` are SPDX property names,
  and `package` names no field. The names ruled for them (Q8, owner,
  2026-12-09, in the singular form of the naming ruling): `author`,
  `attribution_text`, and `name` and `version` in place of `package`.
- **D5 against D9.** The asserter table gives one row to "which
  versions are installed" for both `installed metadata` and
  `pipdeptree`: Pitloom's own look at the environment. So the same
  technique serves both; only the label and `Tool` differ.
- **D6.** A conflict record is no claim and keeps `conflict/1` until
  step 8, which writes `conflict/2` for every area. Its candidates name
  their sources by today's strings; after PR 5.2 those strings no longer
  appear in `fields`, so for the time between the two steps a reader
  matches them by label only.
- **D7, `Package`.** Today's entry already has it (`Package: <name>`):
  [source.md](../source.md), B1, keeps the key for "the record read in a
  registry or a lock file".
- **Package URL and primary purpose.** Ruled by the measured page
  ("Ruled for steps 3 to 5"): defaults, no entry; names and the
  `applies_to` word proposed (O-15, O-16). A dependency with no version
  gets a package URL with no version (`pkg:pypi/notinstalledpkgxyz`,
  scratch `s1`): the default's rule still says how it was made. A bundled
  library gets none.

## Proposed techniques

| Name | Class | One-line definition | Status |
| --- | --- | --- | --- |
| ~~`installed-version`~~ | `derived` | the version of a distribution as the environment Pitloom runs in or inspects reports it installed | superseded by `environment-inspection` (superseded 2026-12-09: see [output-change-rulings.md](output-change-rulings.md)) |
| ~~`dependency-tree`~~ | `derived` | the requirements between installed distributions, as a tool reports them for one environment | not registered: superseded by `installed-requirement-match` (superseded 2026-12-09: see [output-change-rulings.md](output-change-rulings.md)) |
| `bundled-library` | `synthesized` | a dependency taken to exist because a shared library that is no extension module is bundled in the artefact | new, proposed |
| ~~`reference-sentence`~~ | `synthesized` | a sentence that names the file holding a value, written where the file was not read | superseded by `template-composition` (superseded 2026-12-09: see [output-change-rulings.md](output-change-rulings.md)) |
| `merkle-root` | `derived` | the root of a hash tree over the hashes of an artefact's files | new; ruled 2026-12-09 (Q5): written only when every leaf was measured |

Each "has a technique" so that `minimal` keeps it, as ruled for every
other way of reading (R-3b, [flip-rulings.md](../wiring-step-2/flip-rulings.md)).

## Settings and defaults of the run record

| Name | Value | Reason that points at it | Status |
| --- | --- | --- | --- |
| `network_access` | `on` or `off` | none on an element (the measured page: "a run-wide `refused` said once") | ruled |
| `pypi_timeout` | `5 s`, fixed | `over-pypi-timeout`, on a `failed` outcome | name proposed (O-17); joins the list of time limits that step 6 makes (Q6, ruled 2026-12-09) |
| `lock_file_size` | `52428800 B` | `over-lock-file-size` (from the ruled pattern `over-<setting>`), a `refused` outcome of the lock file | ruled 2026-12-09 (Q6): one setting each, exact bytes |
| `pypi_answer_size` | `52428800 B` (`fetch_json`'s default) | `over-pypi-answer-size` (from the ruled pattern `over-<setting>`), a `failed` or `refused` lookup | ruled 2026-12-09 (Q6), exact bytes |
| `authors_file_timeout`; `authors_file_size` | `5 s`; `65536 B` | `over-authors-file-timeout`, a `failed` outcome (time limit: named when step 6 makes its list); `over-authors-file-size` (from the ruled pattern `over-<setting>`), a `partial` outcome with `Change: cut` | the time limit joins step 6's list; the size is one setting, exact bytes (Q6, ruled 2026-12-09) |
| defaults `package_url`, `primary_purpose` | records with no source | | ruled; names proposed |

The element that carries a lock file's outcome is the main package (its
`locked_dependencies` claim names the file): a reading, since the lock
feeds the dependency packages too and no page says which element.

A lock entry that cannot be used (a directory or path source, a version
per marker) gives `Outcome: partial` on the lock source with the reason
`entry-unsupported` (`entry-unusable` until 2026-12-16,
[../reason.md](../reason.md)) and the package in `Note`; a package pinned at several
versions is the conflict record of step 8 on the main package's
`locked_dependency` field (Q7, ruled 2026-12-09;
[../reason.md](../reason.md)). H4's root is written only when every
leaf was measured (Q5, ruled 2026-12-09; [hashes.md](hashes.md)).

## The legacy lookup

`legacy_lookup(family, text)` matches the whole text; a method is cut
at `(` first. Run on every distinct method word, label, note and key of
the dependency entries and of the main package's two dependency keys in
all runs (a script, once).

| Text | Family | Row found | Gives |
| --- | --- | --- | --- |
| `resolved_lockfile` (377 in all runs: corpus 326 + 17, scratch 33 + 1) | method | yes | `originator`, `declared`, `read`, `lock-file` |
| `pinned_requirements` (2) | method | yes | the same, `pin-file` |
| `parsed_author_list` (30) | method | yes | `originator`, `declared`, `parsed`, `list-split` |
| `pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt` | label | yes | `lock-file`, `pin-file` |
| `installed metadata`, `deployed package metadata`, `pipdeptree`, `pipdeptree (deployed environment)` | label | yes | `environment` |
| `pyproject.toml`, `setup.cfg`, `setup.py`, `sdist PKG-INFO`, `wheel METADATA` (copied by D3) | label | yes | step 4's kinds |
| `PyPI JSON API` | label | yes (not seen offline) | `registry` |
| `lock file`, `Unknown source` | label | listed as unmapped | a default label |
| `Version resolved: Project lock file` (83) | label | listed as unmapped ("free text with no key: a Rule or a Note") | |
| `Phantom dependency bundled in distribution artifact` (1) | label | listed as unmapped, the same words | |
| `Version resolved: Build-time environment (importlib.metadata)` (140) | label | no row, not listed | |
| `supersedes poetry.lock` (34) | label | no row, not listed | |
| `Fetched from AUTHORS at <url>` (22) | label | no row, not listed | |
| a requirement text, `<name>==<version>` (821) | label | no row, not listed | |
| keys `Source`, `File`, `Package`, `Note`, `Method` | key | yes | `Source` and `Kind`; `Container`; `Package`; `Note`; `Method` and `Technique` |

What follows for PR 5.1. `claim_entry` (`core/legacy_entry.py`) checks a
claim against `claim_problems` and the legacy rows of the form's method
and evidence. Before PR 5.1 it printed `Source`, `File`, `Field`,
`Method`, `Value` and `Evidence` only; PR 5.1 (built) added `Package`
from the claim (after `File`) and `Note` from the form
(`LegacyForm.note`, after `Value`). So:

- D1 fits the `resolved_lockfile` and `pinned_requirements` rows and
  prints its `Note: supersedes ...` from the form; D7 fits its rows and
  prints its `Package` from the claim (built in 5.1,
  [pull-requests.md](pull-requests.md)).
- D4, D5, D8 and D10 have no `Source` in today's string: a claim with a
  source would print one, and `claim_entry` refuses a claim with none
  (D5's lock case has a source in its claim, the table above, but
  today's string does not). They stay strings in 5.1, as step 4 kept
  the strings it could not print.
- D9 and D11 fit the `environment` label rows; D9 writes `package`,
  which no claim field is: printed from a claim with field `package` in
  5.1, renamed in 5.2 (Q8).

## Left to step 7

Writers of a dependency's licence and copyright met in this area; their
strings stay in 5.1 and 5.2:

- `deps_installed.py`, `_enrich_from_installed`: the licence through
  `core_metadata_license_with_source` and `with_dist_license_files`
  (`_deps_license_files.py`, `license_from_dist_files`); the copyright
  through `deps_originator.py`, `_find_license_copyright` (no entry).
- `deps.py`, `_enrich_from_pypi`, and `deps_pypi.py`,
  `_extract_pypi_license` (`classifier_provenance`): a licence from the
  PyPI JSON API.
- `_license_relationship.py`: `build_license_relationship` (an entry on the
  licence relationship, 8 in the corpus, 19 in the environment),
  `build_license_elements` (the licence conflict record, 18 and 12),
  `emit_weak_license`.
- `deps.py`, `_finish_dependency_enrichment`, and `deps_phantom.py`:
  the copyright `NOASSERTION` (no entry; the format's word, ruled Q5 of
  step 4).

Counted in the corpus: 96 licence entries name a dependency by
`Package:`.
